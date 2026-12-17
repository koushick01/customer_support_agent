# Deploy guide

This app has four parts. The guide hosts them like this:

| Part | Folder | What it does | Host |
|---|---|---|---|
| Database | `shared/` | Postgres with orders, items, refunds | **Neon** |
| Token server | `server/` | FastAPI; issues LiveKit room tokens | **Railway** |
| Voice agent | `agent/` | LiveKit worker: STT → LLM → TTS, with order tools | **Railway** |
| Web app | `web/` | Next.js page with the call button | **Vercel** |

A call goes like this: the browser asks the web app for a token, the web app asks the token server, the browser joins a LiveKit room, and LiveKit sends the agent into that room.

Budget about 2 hours for the first deploy.

---

## 1. Get the API keys (about 20–30 min)

Keep a text file open and paste each value in as you go. You'll need all of them in step 4.

### LiveKit Cloud: real-time audio rooms
1. Sign up at https://cloud.livekit.io and create a project.
2. Go to **Settings → API Keys** and create a key.
3. Copy three values:
   - `LIVEKIT_URL` (looks like `wss://your-project-xxxx.livekit.cloud`)
   - `LIVEKIT_API_KEY`
   - `LIVEKIT_API_SECRET` (shown only once)

### Deepgram: speech-to-text
1. Sign up at https://console.deepgram.com.
2. Go to **API Keys → Create a New API Key** with the "Member" role.
3. Copy it as `DEEPGRAM_API_KEY`.

### Groq: the language model
1. Sign up at https://console.groq.com.
2. Go to **API Keys → Create API Key**.
3. Copy it as `GROQ_API_KEY`.

### Cartesia: text-to-speech
1. Sign up at https://play.cartesia.ai.
2. Go to **API Keys** and create a key.
3. Copy it as `CARTESIA_API_KEY`.

> Check each provider's pricing page. LiveKit, Deepgram and Groq have free tiers or credits that are enough for a demo. Cartesia's free tier is small. Every minute of a call uses Deepgram, Groq and Cartesia.

---

## 2. Database on Neon (about 15 min)

1. Sign up at https://neon.tech and create a project. Pick the region closest to your Railway region.
2. On the project dashboard, click **Connect** and copy the connection string. It looks like:
   `postgresql://user:pass@ep-xxx.region.aws.neon.tech/neondb?sslmode=require&channel_binding=require`
   Use it as-is: the app converts it for the async driver.
3. Copy the **direct** (unpooled) connection string too: in the **Connect** dialog, turn off **Connection pooling**. It's the same URL without `-pooler` in the host name.

You don't need to create the tables yourself. The agent does it every time it starts on Railway: it runs the migrations, then loads the demo orders QB1001–QB1005 if they aren't there yet. Both steps are safe to repeat.

To do it by hand from your computer instead (needs [uv](https://docs.astral.sh/uv/)), run these from the repo root:
```bash
uv sync
```
```bash
cd shared/src/shared && DATABASE_URL='<direct Neon URL>' uv run alembic upgrade head
```
```bash
DATABASE_URL='<direct Neon URL>' uv run python -m shared.db.seed
```

---

## 3. Token server and agent on Railway (about 30–40 min)

Railway needs a card on file. Both services build from this GitHub repo with the Dockerfiles that are already in it.

1. Sign up at https://railway.com with GitHub and create an **Empty Project**.

### Token server
2. Click **+ New → GitHub Repo**, pick this repo and the branch you deploy from.
3. Open the service's **Variables** tab and add:
   ```
   RAILWAY_DOCKERFILE_PATH=server/Dockerfile
   LIVEKIT_URL=...
   LIVEKIT_API_KEY=...
   LIVEKIT_API_SECRET=...
   ```
   Leave the Root Directory empty, because the Dockerfile builds from the repo root.
4. Go to **Settings → Networking → Generate Domain**. Copy the URL, for example `https://server-production-xxxx.up.railway.app`.
5. Check it: opening `<that URL>/health` should show `{"status":"ok"}`.

### Voice agent
6. Click **+ New → GitHub Repo** again with the same repo, and rename this service to `agent`.
7. Add these variables:
   ```
   RAILWAY_DOCKERFILE_PATH=agent/Dockerfile
   LIVEKIT_URL=...
   LIVEKIT_API_KEY=...
   LIVEKIT_API_SECRET=...
   DEEPGRAM_API_KEY=...
   GROQ_API_KEY=...
   CARTESIA_API_KEY=...
   DATABASE_URL=<pooled Neon URL>
   DATABASE_URL_UNPOOLED=<direct Neon URL>
   ```
   The agent uses the direct URL for migrations and the pooled one for calls. To stop it loading demo orders, for example once you have real data, add `SEED_DEMO_DATA=false`.
8. Don't generate a domain. The agent connects out to LiveKit and needs no public URL.
9. The agent loads speech models, so give it at least **2 GB of memory** under **Settings → Resources** if your plan allows it.
10. Check the **Deploy Logs**. You should see the worker register with LiveKit. In the LiveKit Cloud dashboard, **Agents** should list `customer-support-assistant`.

---

## 4. Web app on Vercel (about 15 min)

1. Sign up at https://vercel.com with GitHub. Click **Add New → Project** and import this repo.
2. Set **Root Directory** to `web`. Vercel detects Next.js and pnpm.
3. Add one environment variable:
   ```
   BACKEND_URL=<token server URL from step 3.4, no trailing slash>
   ```
4. Click **Deploy**. You get a URL like `https://your-app.vercel.app`.

`CORS_ORIGINS` can stay empty. The browser calls only the Vercel app, and the Vercel app calls the token server from its own server, so CORS never applies.

---

## 5. Test it (about 15–30 min)

1. Open your Vercel URL, tap the call button and allow the microphone. Vercel serves HTTPS, which the microphone needs.
2. Try these demo orders:
   - **QB1001**: late delivery. Ask where it is, or ask for a person.
   - **QB1002**: missing garlic bread and cola. Ask for a refund; it should offer $14.98.
   - **QB1003**: wrong food delivered.
   - **QB1004**: cancelled by the restaurant.
   - **QB1005**: charged twice.
3. To reset the demo data, delete the rows in Neon's SQL editor and run the seed command again.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| The call connects but nobody answers | The agent service is down or registered to another LiveKit project. Check that its `LIVEKIT_*` values match the server's, and check the agent's logs. |
| "Failed to generate token" or 500 on call | `BACKEND_URL` on Vercel is wrong, or the server's LiveKit variables are missing. |
| The agent answers but says it can't find orders | `DATABASE_URL` on the agent is wrong, or `SEED_DEMO_DATA` is `false`. Check the start of the agent's logs for migration or seed errors. |
| The agent keeps restarting right after deploy | The migration failed. Check `DATABASE_URL_UNPOOLED` and the first lines of the logs. |
| The agent crashes or restarts | Out of memory. Raise it to 2 GB or more. |
| The agent speaks but can't hear you | Microphone permission was denied in the browser. |

## Before sharing the link publicly

The token endpoint has no login or rate limit. Anyone with the URL can start calls that use up your Deepgram, Groq and Cartesia credits. Add a passcode or rate limit before sharing widely, and set spending limits in each provider's dashboard.

## Alternative: one server with Docker Compose

On any VPS with Docker installed, fill in `.env` from `.env.example` and run:
```bash
docker compose -f docker-compose.prod.yml --env-file .env up -d --build
```
This runs Postgres, migrations, the server, the agent and the web app on port 3000. Put a reverse proxy with HTTPS (for example Caddy) in front of port 3000, because browsers allow the microphone only over HTTPS. Then run the seed once:
```bash
docker compose -f docker-compose.prod.yml run --rm migrate python -m shared.db.seed
```
