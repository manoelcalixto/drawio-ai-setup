# diagrams.net (Docker) + AI Generate (OpenAI) — local setup

This setup runs the **diagrams.net / draw.io** web editor locally (container image `jgraph/drawio`) and enables the built-in **Generate / Chat** UI using a **local same-origin proxy** to the OpenAI API.

Why:

- diagrams.net makes HTTP calls from the browser. Putting `OPENAI_API_KEY` in the browser (URL/config) exposes the key.
- Here the key lives **only** inside the proxy container, and the browser calls **same-origin** (`/ai/openai/...`), which also avoids CSP issues.

## Requirements

- Docker + Docker Compose
- `OPENAI_API_KEY`

## Run

1) Create `.env`:

```bash
cp .env.example .env
```

Edit `drawio-ai-docker/.env`:

```bash
OPENAI_API_KEY=...
```

2) Start:

```bash
cd drawio-ai-docker
docker compose up -d --build
```

3) Open:

```text
http://localhost:17808/
```

To change the port, set `DRAWIO_HTTP_PORT` in `drawio-ai-docker/.env`.

Important:

- Do **not** use `?offline=1`. Offline mode disables “external comms” and **Generate** won’t show/work.

## Using Generate in the editor

- The menu location varies by theme/version. Look for **Generate** in the menus.
- Typical flows:
  - **Create**: generate a new diagram from a prompt
  - **Update**: ask it to update the current diagram (or selection)

## Common tweaks

### Models

diagrams.net will send whichever `model` you select in the dropdown. If you don’t have access to a model, OpenAI will return an error and the UI will show it.

If you want to pin/limit models, edit `DRAWIO_CONFIG` in `docker-compose.yml`.

### Logs

```bash
cd drawio-ai-docker
docker compose logs -f --tail=200 ai-proxy
```

## Security (summary)

- The key stays in the `ai-proxy` container (`OPENAI_API_KEY`).
- The browser calls `POST /ai/openai/v1/chat/completions` (same-origin).
- The `gateway` (nginx) routes `/ai/openai/*` to the proxy and everything else to diagrams.net.
