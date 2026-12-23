# Expense Tracker: personal expenses over MCP

A year of fictional household expenses (laptop, phone, utilities, car insurance, school fees and
more) in SQLite, exposed through a JWT-protected MCP server. Ask about them in the web chat, where
Hazel the squirrel answers, or connect your own AI client.

```
Browser ──> FastAPI /api/chat ──> Groq / Anthropic / OpenAI
                  │  (MCP over HTTP, with the user's JWT)
                  ▼
AI client ──> FastMCP /mcp ──> SQLite (read-only)
   (directly, or through the Gradio tunnel)
```



![The Expense Tracker home screen: Hazel the squirrel greets Alex, with suggested questions and a list of spending by category](docs/images/home.png)


## Setup

```bash
cp .env.example .env       # then set JWT_SECRET, DEMO_PASSWORD and GROQ_API_KEY
```

Sign in with `DEMO_USERNAME` and `DEMO_PASSWORD` from `.env`. They are applied when the database is
first created, so run `uv run seed` after changing them.

## Run

**With uv** (needs Node.js the first time, to build the frontend):

```bash
uv run start               # http://localhost:8000
```

**With Docker:**

```bash
docker compose up --build  # http://localhost:8080
```

SQLite is a file rather than a server, so the `sqlite` service creates and seeds the database on a
shared volume and exits. `Exited (0)` is its normal state. Both methods use port 8000, so run one at
a time. They keep separate databases.

**Frontend development:** `uv run start`, then `cd frontend && npm install && npm run dev`.
`uv run start` only builds the frontend when `frontend/dist` is missing; run `npm run build` to refresh it.

| Command | What it does |
| --- | --- |
| `uv run start` | API, MCP server and web UI |
| `uv run tunnel` | Public link to the MCP server |
| `uv run token` | Print an MCP access token for the demo user |
| `uv run seed` | **Delete** the database and recreate it with data up to today |
| `uv run pytest` | Tests (no API keys or network needed) |

## Connect an AI client

1. Pick the server URL. On the same machine it is `http://localhost:8000/mcp`. For access from
   elsewhere, click **Create Tunnel with Gradio** under **Connect via MCP** in the web UI (the link
   closes when the server stops), or run `uv run tunnel` (or `docker compose --profile tunnel up`) and use the
   `https://….gradio.live/mcp` address it prints.
2. Get a token from **Connect via MCP** in the web UI, or with `uv run token`.
3. Add the server to your client.

Claude Code:

```bash
claude mcp add --transport http expense-tracker <URL> --header "Authorization: Bearer $(uv run token)"
```

Clients with a JSON config (key names vary slightly between clients):

```json
{
  "mcpServers": {
    "expense-tracker": {
      "type": "http",
      "url": "<URL>",
      "headers": { "Authorization": "Bearer <TOKEN>" }
    }
  }
}
```

The client must let you set a bearer token. Clients that only support OAuth sign-in cannot connect.

### Tools

| Tool | Purpose |
| --- | --- |
| `describe_expenses` | Categories, date range and number of expenses |
| `query_expenses` | Individual expenses, filtered by category, text, dates or amount |
| `summarize_expenses` | Totals, averages and extremes by category, month, merchant or payment method |

## Security

- The tunnel serves only `/mcp`. Login and chat are not reachable through it.
- Tokens are signed with HS256 and checked for signature, expiry, issuer, audience and scope. MCP
  tokens can read expenses but cannot use the chat, so a leaked one cannot spend your LLM credit.
- Tools only see the token owner's rows, and open the database read-only.
- MCP tokens last 30 days and cannot be revoked one by one. Changing `JWT_SECRET` revokes them all.
- Login has no rate limiting. Add it before putting the web app itself on the internet.
- Gradio links are temporary and change each time the tunnel starts. The traffic passes through
  Gradio's servers, so this suits demos rather than real financial data.

## Choosing the LLM

Groq is the default. Set `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` to enable the others in the model
menu, `LLM_PROVIDER` to change the default, and `*_MODEL` to change a model.
