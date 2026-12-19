"""Run in the backend container. All records live in a temporary PostgreSQL table."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import text

from app.api.v1.ai_chat import ChatRequest, router
from app.core.database import AsyncSessionLocal, engine, get_db
from app.core.deps import get_current_user
from app.services.ai_agent import HELP, INVALID, TOOLS, ai_agent_service
from app.services.finance_tools import FinanceAnalyticsTools
from app.services.forecasting import ForecastingService


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = AsyncSessionLocal()
        self.addAsyncCleanup(engine.dispose)
        self.addAsyncCleanup(self.db.close)
        await self.db.execute(text("SET LOCAL search_path TO pg_temp"))
        await self.db.execute(text("""
            CREATE TEMP TABLE transactions (
                id serial PRIMARY KEY, user_id integer, merchant text, category text,
                amount numeric(10,2), timestamp timestamptz
            ) ON COMMIT DROP
        """))
        await self.db.execute(text("""
            INSERT INTO pg_temp.transactions (user_id, merchant, category, amount, timestamp) VALUES
            (1, 'Market', 'Food', 150.25, '2024-01-01 12:00Z'),
            (1, 'Plan', 'Media', 10, '2024-01-10 12:00Z'),
            (1, 'Plan', 'Media', 10, '2024-02-10 12:00Z'),
            (1, 'Plan', 'Media', 10, '2024-03-10 12:00Z'),
            (1, '100% Cafe', 'Food', 2.50, '2024-03-11 03:59Z'),
            (1, 'Other', 'Food', 5, '2024-03-11 04:00Z'),
            (1, 'Pay', 'Income', -500, '2024-01-02 12:00Z'),
            (2, 'Private', 'Other', 9000, '2024-03-10 12:00Z')
        """))
        self.analytics = FinanceAnalyticsTools(self.db, 1, ZoneInfo("America/New_York"))
        self.provider = AsyncMock()
        mock = patch.object(ai_agent_service.client.chat.completions, "create", self.provider)
        mock.start()
        self.addCleanup(mock.stop)

    async def run_query(self, name, args="{}"):
        return await ai_agent_service.run_tool(self.analytics, name, args)

    async def test_forecast_ignores_income_and_zero_amounts(self):
        async def forecast():
            return await ForecastingService.generate_spending_forecast(self.db, 3)

        await self.db.execute(text("""
            INSERT INTO pg_temp.transactions (user_id, amount, timestamp)
            SELECT 3, 10, CURRENT_DATE - n FROM generate_series(1, 4) AS n
        """))
        await self.db.execute(text("""
            INSERT INTO pg_temp.transactions (user_id, amount, timestamp)
            VALUES (3, -500, CURRENT_DATE - 5), (3, 0, CURRENT_DATE - 6)
        """))
        self.assertIn("error", await forecast())
        await self.db.execute(text("""
            INSERT INTO pg_temp.transactions (user_id, amount, timestamp)
            VALUES (3, 10, CURRENT_DATE - 5), (3, -25, CURRENT_DATE - 2)
        """))
        mixed = await forecast()
        self.assertEqual(mixed["metrics"]["historical_average_daily"], 10)
        self.assertEqual(sum(point["amount"] for point in mixed["historical"]), 50)
        await self.db.execute(text("DELETE FROM pg_temp.transactions WHERE user_id = 3 AND amount <= 0"))
        self.assertEqual(mixed, await forecast())

    async def test_original_question_uses_scoped_all_time_lookup(self):
        answer = await ai_agent_service.chat_with_agent(
            1, "What is the most expensive expense so far?", self.db
        )
        self.provider.assert_not_called()
        self.assertIn("$150.25 at Market", answer)
        self.assertIn("2024-01-01", answer)
        self.assertNotIn("Private", answer)

    async def test_http_chat_uses_authenticated_identity(self):
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_db] = lambda: self.db
        payload = {"message": "What is the most expensive expense so far?"}
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            path = "/api/v1/chat/"
            self.assertEqual((await client.post(path, json=payload)).status_code, 401)
            app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=1)
            response = await client.post(path, json=payload)
            self.assertEqual(response.status_code, 200)
            self.assertIn("$150.25", response.json()["response"])
            response = await client.post(path, json={**payload, "user_id": 2, "timezone": "America/New_York"})
            self.assertIn("Market", response.json()["response"])
            self.assertNotIn("Private", response.json()["response"])
        self.provider.assert_not_called()

    async def test_every_tool(self):
        comparison = ('{"start":"2024-03-01","end":"2024-03-31",'
                      '"previous_start":"2024-02-01","previous_end":"2024-02-29"}')
        cases = {
            "get_largest_transactions": ("{}", "$150.25"),
            "get_smallest_transactions": ("{}", "$2.50"),
            "get_merchant_history": ('{"merchant_name":"%"}', "$2.50 at 100% Cafe"),
            "get_total_spending": ("{}", "$187.75"),
            "get_average_spending": ("{}", "$31.29"),
            "get_transaction_count": ("{}", "7 transactions"),
            "get_spending_by_category": ("{}", "Food · $157.75"),
            "get_top_merchants": ('{"limit":2}', "Plan · $30.00"),
            "get_recurring_expenses": ("{}", "possibly monthly"),
            "get_spending_trends": ("{}", "2024-03 · $17.50"),
            "compare_spending_periods": (comparison, "+75.0%"),
        }
        self.assertEqual(set(cases), set(TOOLS))
        for name, (args, expected) in cases.items():
            with self.subTest(name=name):
                result = await self.run_query(name, args)
                self.assertIn(expected, result)
                self.assertNotIn("Private", result)

    async def test_boundaries_and_literal_filters(self):
        result = await self.run_query("get_total_spending",
                                      '{"start":"2024-03-10","end":"2024-03-10","category":"food"}')
        self.assertIn("$2.50", result)
        self.assertNotIn("Market", await self.run_query("get_merchant_history", '{"merchant_name":"%"}'))
        self.assertIn("No matching", await self.run_query("get_total_spending", '{"start":"2030-01-01"}'))
        self.assertIn("No matching", await self.run_query("get_merchant_history", '{"merchant_name":"Private"}'))

    async def test_invalid_requests(self):
        for args in ['{"user_id":2}', '{"start":"2025-01-01","end":"2024-01-01"}',
                     '{"limit":500}', '{"start":"oops"}', 'not json']:
            self.assertEqual(await self.run_query("get_largest_transactions", args), INVALID)
        self.assertEqual(await self.run_query("unknown"), HELP)
        for bad in [{"timezone": "not/a/zone"}, {"history": [{"role": "system", "content": "x"}]}]:
            with self.assertRaises(ValidationError):
                ChatRequest(message="hello", **bad)

    async def test_follow_up_and_missing_tool_call(self):
        request = ChatRequest(message="And last month?", history=[
            {"role": "user", "content": "What was my largest expense?"}
        ])
        function = SimpleNamespace(name="get_largest_transactions",
                                   arguments='{"start":"2024-02-01","end":"2024-02-29"}')
        message = SimpleNamespace(tool_calls=[SimpleNamespace(function=function)])
        self.provider.return_value = SimpleNamespace(choices=[SimpleNamespace(message=message)])
        result = await ai_agent_service.chat_with_agent(1, request.message, self.db, request.history)
        self.assertIn("$10.00 at Plan", result)
        params = self.provider.call_args.kwargs
        self.assertEqual(params["tool_choice"], "required")
        self.assertEqual(params["messages"][1]["content"], request.history[0].content)
        message.tool_calls = []
        self.assertEqual(await ai_agent_service.chat_with_agent(1, "test", self.db), INVALID)


if __name__ == "__main__":
    unittest.main(verbosity=2)
