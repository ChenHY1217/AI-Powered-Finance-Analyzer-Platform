# FinanceAI — AI-Powered Finance Analyzer

Import a bank statement, see where your money went, and explore a 30-day spending forecast. FinanceAI runs locally with Docker Compose. You can try the dashboard, merchant classifier, forecasting, and a largest-expense lookup without an OpenAI key.

[Quick start](#quick-start) · [Try the demo](#try-the-demo) · [CSV format](#csv-format) · [AI assistant](#ai-assistant) · [Development](#development)

![FinanceAI dashboard showing spending by category and a comparison with the previous 30 days](images/dashboard.png)

## Quick start

Install Git and Docker Desktop with Linux containers or Docker Engine with Compose. Start Docker and make sure port 80 is available. Run the following commands from a terminal.

### 1. Clone the repository

```sh
git clone https://github.com/ChenHY1217/AI-Powered-Finance-Analyzer-Platform.git
cd AI-Powered-Finance-Analyzer-Platform
```

### 2. Configure the environment

Copy [.env.example](.env.example) to `.env` in the repository root. Use `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` in Bash.

Generate two independent random values with the following command. It runs Python inside Docker.

```sh
docker run --rm python:3.11-slim python -c "import secrets; print(secrets.token_hex(24)); print(secrets.token_hex(32))"
```

In `.env`, set `POSTGRES_PASSWORD` to the first line and `JWT_SECRET_KEY` to the second. Keep the other defaults for the demo, including the nonempty `OPENAI_API_KEY` placeholder. Keep `.env` private and out of Git.

### 3. Build and start

```sh
docker compose config --quiet
docker compose build backend frontend
docker compose up -d --wait
```

Open **[http://localhost](http://localhost)**, select **Sign up**, then sign in. The [health endpoint](http://localhost/api/health) reports whether PostgreSQL and Redis are connected.

The default configuration publishes HTTP on port 80 on all host interfaces. Run it on a trusted local network. To restrict access to this computer, change the Nginx port mapping in [docker-compose.yml](docker-compose.yml) from `"80:80"` to `"127.0.0.1:80:80"` before starting.

## Try the demo

1. In a fresh account, open **Transactions → Upload CSV** and select [forecast-demo-90-days.csv](forecast-demo-90-days.csv) from the repository root. Upload it once. Each upload adds new rows, including duplicates.
2. Select **All time** on both Transactions and Dashboard. Each page remembers its own date range and defaults to the last 30 days. The demo has fixed dates from September 21 through December 19, 2026.
3. Check the dashboard for **301 transactions** totaling **$6,468.39** across seven categories. Try a custom range or combine merchant search with a category on Transactions.
4. Open **Forecasting** to compare recorded daily spending with the next 30 days of estimates. The model needs expenses on at least five distinct dates. It fills missing days through today with zero, so results change as the sample ages.
5. In **AI Assistant**, ask “What is the most expensive expense so far?” The demo’s largest purchase is **$81.31 at Fresh Market** on December 13, 2026.

![Transactions page with CSV import, date range, merchant search, and category filter](images/upload.png)

## CSV format

Use a UTF-8 `.csv` file with lowercase headers. Include an ISO 8601 date or timestamp, merchant name, and numeric amount without a currency symbol. Include a time zone offset to preserve local transaction dates. Amounts display in US dollars.

```csv
date,merchant,amount,category
2026-12-12T08:30:00-05:00,Morning Bakery,6.50,Dining
2026-12-13T15:44:00-05:00,Fresh Market,81.31,Groceries
2026-12-14T09:00:00-05:00,Metro Transit,5.80,
```

The `category` column is optional. If you omit it, leave a value blank, or use `Uncategorized`, the local classifier predicts a category from the merchant name.

**Use positive amounts for expenses and negative amounts for income.** The dashboard, forecast, and assistant count only positive amounts toward spending. Income and zero-value entries still appear in transaction counts, the Transactions page, and merchant history.

## AI assistant

The example largest-expense question runs locally. For conversational queries, set `OPENAI_API_KEY` in `.env` and run `docker compose up -d --no-deps backend`. Try asking “Which five merchants did I spend the most with in November 2026?” followed by “How about October?”

For model-assisted queries, FinanceAI sends your question and up to six previous messages to OpenAI for tool selection. Earlier answers can contain financial details. Leaving the chat page clears its in-memory conversation. The backend validates tool arguments, queries only the signed-in account, and formats results locally.

The assistant supports purchase rankings, spending totals and averages, transaction counts, merchant history, category breakdowns, monthly trends, and period comparisons. Recurring charges are estimates based on three equal payments to the same merchant at roughly weekly, monthly, or yearly intervals.

## How it works

```mermaid
flowchart LR
    Browser --> Nginx
    Nginx -->|pages| UI[Next.js]
    Nginx -->|/api/| API[FastAPI]
    API --> DB[(PostgreSQL)]
    API --> Redis
    API --> ML[scikit-learn]
    API -->|optional tool selection| OpenAI
    Alembic --> DB
```

- **Frontend** — Next.js, React, TypeScript, Tailwind CSS, and Recharts provide responsive charts, filters, and account navigation.
- **Backend** — FastAPI authenticates requests with JWTs. SQLAlchemy reads and writes user-scoped PostgreSQL records. Alembic applies migrations before the backend starts.
- **Models** — A TF-IDF and logistic regression pipeline classifies merchants. Ridge regression estimates daily spending from historical totals. Forecasts use the account’s full history regardless of the dashboard filter.

## Development

### Common commands

Run these from the repository root.

| Task | Command |
|---|---|
| Inspect service health and migration status | `docker compose ps -a` |
| Read backend logs | `docker compose logs --tail=100 backend` |
| Rebuild after frontend changes | `docker compose up -d --build --no-deps frontend` |
| Stop while keeping saved data | `docker compose down` |
| Start again | `docker compose up -d --wait` |

A migration container that exits with code 0 completed successfully. PostgreSQL keeps its original credentials in its existing volume. Changing the password in `.env` alone will not update that database. Avoid `docker compose down -v` unless you intend to delete the saved data.

### Tests

- **Integration** — With the stack running, use `python tests/smoke_test.py --base-url http://localhost` with Python 3. This creates synthetic accounts and transactions and writes `smoke-test-results.json`.
- **Frontend** — From `frontend/`, run `npm ci`, `npm run lint`, and `npm run build`. With Node.js 24 or newer, run `node --test tests/dashboard.test.mjs` to check date boundaries, comparisons, and combined filters.
- **AI tools** — With PostgreSQL running and the backend image built, run the following from the repository root in PowerShell or Bash. The tests use a temporary PostgreSQL table and mock OpenAI responses.

```sh
docker compose run --rm -T --no-deps -v "${PWD}/tests:/checks:ro" backend python -m unittest discover -s /checks -p test_finance_agent.py -v
```

### API reference

| Method | Path | Access |
|---|---|---|
| GET | `/api/health`, `/api/health/live` | Public |
| POST | `/api/v1/auth/register`, `/api/v1/auth/login` | Email and password |
| POST | `/api/v1/transactions/upload` | Bearer JWT, multipart `file` |
| GET | `/api/v1/transactions/` | Bearer JWT |
| GET | `/api/v1/analytics/forecast` | Bearer JWT |
| POST | `/api/v1/chat/` | Bearer JWT, JSON `message` with optional `timezone` and `history` |

### Retrain the merchant classifier

The backend build trains a bundled classifier from [training_dataset.csv](backend/data/training_dataset.csv). To replace it with a model trained from updated data, run the following commands.

```sh
docker compose build backend
docker compose --profile training run --rm --no-deps trainer
docker compose restart backend
```

The trainer writes the replacement to the `model_data` volume. The backend loads it on startup in preference to the bundled classifier. Only use trusted model artifacts.

## License

[MIT](LICENSE).
