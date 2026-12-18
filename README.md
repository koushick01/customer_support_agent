# QuickBite Customer Support Voice Agent

A real-time voice agent that handles customer support calls for QuickBite, a food delivery service. You talk to it in the browser, and it can look up orders, issue refunds and escalate complaints from a Postgres database.

**Live demo:** https://customer-support-agent-coral-six.vercel.app

## Stack

| Part | Folder | Tech |
|---|---|---|
| Web app | `web/` | Next.js, LiveKit client |
| Token server | `server/` | FastAPI, issues LiveKit room tokens |
| Voice agent | `agent/` | LiveKit Agents: Deepgram STT, Groq LLM, Cartesia TTS, Silero VAD |
| Database | `shared/` | Postgres, SQLAlchemy (async), Alembic |

A call works like this: the browser gets a token from the web app, which gets it from the token server. The browser then joins a LiveKit room, and LiveKit sends the agent into it.

## Agent tools

- `lookup_order` gets an order's status, items, total and delivery timing.
- `request_refund` creates a refund for missing items or the whole order, capped at the order total.
- `escalate_to_human` marks the order as a complaint for a human to follow up.

Demo orders are `QB1001` to `QB1005`.

## Run locally

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/), Node.js with pnpm, and Docker.

1. Copy `.env.example` to `.env` and fill in the LiveKit, Deepgram, Groq and Cartesia keys.
2. Start Postgres, then create the tables and load the demo data:
   ```bash
   docker compose up -d db
   uv sync
   uv run alembic -c shared/src/shared/alembic.ini upgrade head
   uv run python -m shared.db.seed
   ```
3. Start each part in its own terminal:
   ```bash
   cd server && uv run uvicorn main:app --reload --port 8000
   ```
   ```bash
   cd agent && uv run python main.py download-files && uv run python main.py dev
   ```
   ```bash
   cd web && pnpm install && pnpm dev
   ```
4. Open http://localhost:3000 and start a call.

To run everything in Docker instead, use `docker compose -f docker-compose.prod.yml up --build`.

## Configuration

| Variable | Used by | Purpose |
|---|---|---|
| `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | server, agent | LiveKit project |
| `DEEPGRAM_API_KEY`, `GROQ_API_KEY`, `CARTESIA_API_KEY` | agent | Speech-to-text, LLM, text-to-speech |
| `DATABASE_URL` | agent | Postgres connection string |
| `CORS_ORIGINS` | server | Comma-separated allowed origins |
| `BACKEND_URL` | web | Token server URL (default `http://localhost:8000`) |
| `TURN_DETECTION` | agent | `model` (default) or `vad` for lower memory use |
| `SEED_DEMO_DATA` | agent | Load demo orders on startup (default `true`) |

## Deployment

The live app runs on Vercel (web), Railway (token server and agent) and Neon (Postgres). The agent runs database migrations on startup. See [DEPLOY.md](DEPLOY.md) for the full guide.

## License

[MIT](LICENSE)
