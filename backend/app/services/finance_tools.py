"""Read-only analytics over the authenticated user's transactions."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transaction import Transaction as Tx


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date | None = Field(None, description="First local day, YYYY-MM-DD. Omit for all time.")
    end: date | None = Field(None, description="Last local day inclusive, YYYY-MM-DD.")
    merchant_name: str | None = Field(None, min_length=1, max_length=255)
    category: str | None = Field(None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def check_dates(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("Reversed dates")
        if self.end == date.max:
            raise ValueError("Invalid end")
        return self

    @property
    def scope(self):
        if self.start and self.end:
            label = f"{self.start} to {self.end}"
        elif self.start:
            label = f"Since {self.start}"
        elif self.end:
            label = f"Through {self.end}"
        else:
            label = "All time"
        return " · ".join(filter(None, [label, self.merchant_name, self.category]))


class Ranked(Filters):
    limit: int = Field(1, ge=1, le=20)


class History(Filters):
    merchant_name: str = Field(min_length=1, max_length=255)
    limit: int = Field(10, ge=1, le=20)


class Comparison(Filters):
    start: date
    end: date
    previous_start: date
    previous_end: date

    @model_validator(mode="after")
    def check_previous(self):
        if not self.previous_start <= self.previous_end < self.start:
            raise ValueError("Expected two non-overlapping periods in chronological order")
        return self


def dollars(amount: Decimal) -> str:
    rounded = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{'-' if rounded < 0 else ''}${abs(rounded):,.2f}"


class FinanceAnalyticsTools:
    def __init__(self, db: AsyncSession, user_id: int, zone: ZoneInfo):
        self.db = db
        self.user_id = user_id
        self.zone = zone

    def query(self, filters, *columns, expenses=True):
        stmt = select(*columns).where(Tx.user_id == self.user_id)
        if expenses:
            stmt = stmt.where(Tx.amount > 0)
        if filters.start:
            stmt = stmt.where(Tx.timestamp >= datetime.combine(filters.start, time.min, self.zone))
        if filters.end:
            until = datetime.combine(filters.end + timedelta(days=1), time.min, self.zone)
            stmt = stmt.where(Tx.timestamp < until)
        if filters.merchant_name:
            stmt = stmt.where(Tx.merchant.icontains(filters.merchant_name, autoescape=True))
        if filters.category:
            stmt = stmt.where(func.lower(Tx.category) == filters.category.lower())
        return stmt

    async def transactions(self, filters, order, expenses=True):
        stmt = self.query(filters, Tx.timestamp, Tx.merchant, Tx.category, Tx.amount, expenses=expenses)
        rows = await self.db.execute(stmt.order_by(order, Tx.id.desc()).limit(filters.limit))
        return "\n".join(
            f"{dollars(amount)} at {merchant} · {category} · {stamp.astimezone(self.zone).date()}"
            for stamp, merchant, category, amount in rows
        )

    async def largest(self, filters):
        return await self.transactions(filters, Tx.amount.desc())

    async def smallest(self, filters):
        return await self.transactions(filters, Tx.amount.asc())

    async def history(self, filters):
        return await self.transactions(filters, Tx.timestamp.desc(), expenses=False)

    async def total(self, filters):
        value = await self.db.scalar(self.query(filters, func.sum(Tx.amount)))
        return dollars(value) if value is not None else ""

    async def average(self, filters):
        value = await self.db.scalar(self.query(filters, func.avg(Tx.amount)))
        return dollars(value) if value is not None else ""

    async def count(self, filters):
        value = await self.db.scalar(self.query(filters, func.count(Tx.id), expenses=False))
        return f"{value:,} transaction{'s' if value != 1 else ''}"

    async def grouped(self, filters, column, limit):
        total = func.sum(Tx.amount)
        stmt = self.query(filters, column, total).group_by(column).order_by(total.desc(), column)
        rows = await self.db.execute(stmt.limit(limit + 1))
        records = rows.all()
        lines = [f"{name} · {dollars(value)}" for name, value in records[:limit]]
        if len(records) > limit:
            lines.append(f"Showing the top {limit}.")
        return "\n".join(lines)

    async def categories(self, filters):
        return await self.grouped(filters, Tx.category, 50)

    async def merchants(self, filters):
        return await self.grouped(filters, Tx.merchant, filters.limit)

    async def compare(self, filters):
        prior = Filters(start=filters.previous_start, end=filters.previous_end,
                        merchant_name=filters.merchant_name, category=filters.category)
        current = await self.db.scalar(self.query(filters, func.sum(Tx.amount)))
        previous = await self.db.scalar(self.query(prior, func.sum(Tx.amount)))
        if current is None or previous is None:
            missing = filters if current is None else prior
            return f"No expenses found for {missing.scope}. I need spending in both periods to compare."
        change = (current - previous) / previous
        return (f"{dollars(current)} vs {dollars(previous)} "
                f"({prior.start} to {prior.end}) · {change:+.1%}")

    async def trends(self, filters):
        month = func.to_char(func.timezone(self.zone.key, Tx.timestamp), "YYYY-MM")
        stmt = self.query(filters, month, func.sum(Tx.amount)).group_by(month).order_by(month.desc())
        rows = (await self.db.execute(stmt.limit(37))).all()
        lines = [f"{key} · {dollars(value)}" for key, value in reversed(rows[:36])]
        if len(rows) > 36:
            lines.append("Showing the latest 36 months with spending.")
        return "\n".join(lines)

    async def recurring(self, filters):
        # Check the last three distinct charge dates per merchant and amount.
        day = cast(func.timezone(self.zone.key, Tx.timestamp), Date)
        dates = self.query(filters, Tx.merchant, Tx.amount, day.label("day")).distinct().subquery()
        c = dates.c
        rank = func.row_number().over(partition_by=(c.merchant, c.amount), order_by=c.day.desc())
        ranked = select(dates, rank.label("rank")).subquery()
        r = ranked.c
        stmt = (select(r.merchant, r.amount, func.array_agg(r.day))
                .where(r.rank <= 3).group_by(r.merchant, r.amount)
                .having(func.count() == 3).order_by(r.amount.desc(), r.merchant))
        matches = []
        for merchant, amount, days in await self.db.execute(stmt):
            a, b, c = sorted(days)
            for label, low, high in [("weekly", 6, 8), ("monthly", 26, 33), ("yearly", 360, 370)]:
                if low <= (b - a).days <= high and low <= (c - b).days <= high:
                    matches.append(f"{merchant} · {dollars(amount)} · possibly {label} · latest {c}")
                    break
            if len(matches) == 10:
                break
        return "\n".join(matches) or "No pattern found. I look for three equal charges at regular intervals."
