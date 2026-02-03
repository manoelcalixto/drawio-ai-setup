# Local diagrams.net (no Docker) + AI Generate (OpenAI via same-origin proxy)

This setup runs the **diagrams.net / draw.io web editor** locally **without Docker** and enables the built-in **Generate / Chat** UI by exposing a **same-origin** OpenAI-compatible endpoint. Your API key stays **server-side** (never sent to the browser).

## Requirements

- Python 3.10+ (recommended), 3.8+ should also work
- The diagrams.net “webroot” (the `src/main/webapp` folder from `jgraph/drawio`)
- `OPENAI_API_KEY`

## Run

1) Export your key:

```bash
export OPENAI_API_KEY="..."
```

2) Clone upstream draw.io (if you don’t have it yet):

```bash
git clone https://github.com/jgraph/drawio.git
```

3) Start the server (default port: `17808`):

```bash
python3 drawio-ai-local/server.py --webroot ./drawio/src/main/webapp
```

4) Open:

```text
http://127.0.0.1:17808/
```

## Useful flags

- Change port:

```bash
python3 drawio-ai-local/server.py --port 19090 --webroot ./drawio/src/main/webapp
```

- Bind to another host (default is `127.0.0.1`):

```bash
python3 drawio-ai-local/server.py --host 0.0.0.0 --webroot ./drawio/src/main/webapp
```

## Important notes

- Do **not** use `?offline=1` in the URL: it disables “external comms” and the **Generate** menu won’t show/work.
- The editor calls:
  - `POST /ai/openai/v1/chat/completions`
  - served by this same `server.py`, which proxies to `${OPENAI_BASE_URL:-https://api.openai.com}/v1/chat/completions`.
