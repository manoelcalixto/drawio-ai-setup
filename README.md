# diagrams.net (draw.io) + AI Generate (OpenAI) — local setups

This repository contains **two ways** to run the **diagrams.net / draw.io web editor locally** while keeping your `OPENAI_API_KEY` **server-side** (not exposed to the browser):

- **`drawio-ai-local/`**: a single-file **Python** server (no Docker).
- **`drawio-ai-docker/`**: a **Docker Compose** stack (draw.io + same-origin AI proxy).

Both approaches enable the built-in **Generate / Chat** UI in diagrams.net by providing:

- `enableAi: true` in `DRAWIO_CONFIG`
- a same-origin `gptUrl` endpoint (for example `/ai/openai/v1/chat/completions`)

## Quick start

### Option A: No Docker (Python)

1) Get the web editor files:

- Clone the upstream repo (recommended):

```bash
git clone https://github.com/jgraph/drawio.git
```

2) Export your key:

```bash
export OPENAI_API_KEY="..."
```

3) Run the server (defaults to `http://127.0.0.1:17808/`):

```bash
python3 drawio-ai-local/server.py --webroot ./drawio/src/main/webapp
```

### Option B: Docker (Compose)

```bash
cd drawio-ai-docker
cp .env.example .env
# edit .env and set OPENAI_API_KEY
docker compose up -d --build
```

Open `http://localhost:17808/` (change with `DRAWIO_HTTP_PORT`).

## Notes / gotchas

- Do **not** use `?offline=1` in the URL — it disables external comms and the **Generate** menu won’t show/work.
- The Generate UI location may vary by theme/version. Look for **Generate** in the menus, or use the search/command palette.
- If you’re behind a corporate gateway, you can point the proxy at another OpenAI-compatible base URL via `OPENAI_BASE_URL`.

## How this works (high level)

- diagrams.net loads `/js/PreConfig.js` early (before `app.min.js`) on non-official domains like `localhost`.
- In the **no-Docker** setup, we serve a dynamic `PreConfig.js` that injects `window.DRAWIO_CONFIG`.
- In the **Docker** setup, we set `DRAWIO_CONFIG` via container env and route `/ai/openai/*` through an nginx gateway to a small proxy.

## Related idea: MCP server

diagrams.net ultimately stores diagrams as **XML** (mxGraph model). A practical MCP approach is:

- Let the model produce or edit diagram XML (or patches),
- Validate / sanitize on the server,
- Return updated XML and let the editor import/merge it.

This repo doesn’t implement an MCP server yet — it focuses on enabling the editor’s built-in AI UI with a secure proxy.
