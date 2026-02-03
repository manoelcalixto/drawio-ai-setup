import express from 'express';

const app = express();
app.disable('x-powered-by');
app.use(express.json({ limit: '20mb' }));

function getOpenAiBaseUrl() {
  const baseUrl = process.env.OPENAI_BASE_URL?.trim();
  if (baseUrl) return baseUrl.replace(/\/+$/, '');
  return 'https://api.openai.com';
}

function requireOpenAiKey() {
  const apiKey = process.env.OPENAI_API_KEY?.trim();
  if (!apiKey) {
    const err = new Error('OPENAI_API_KEY is not set');
    err.statusCode = 500;
    throw err;
  }
  return apiKey;
}

app.get('/healthz', (_req, res) => {
  res.status(200).json({ ok: true });
});

// Minimal proxy for draw.io: it expects OpenAI Chat Completions API shape.
app.post('/v1/chat/completions', async (req, res) => {
  try {
    const apiKey = requireOpenAiKey();
    const upstreamUrl = `${getOpenAiBaseUrl()}/v1/chat/completions`;

    // draw.io uses non-stream responses (mxXmlRequest reads full body).
    const body = {
      ...req.body,
      stream: false,
    };

    const upstreamRes = await fetch(upstreamUrl, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${apiKey}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
    });

    const text = await upstreamRes.text();
    res.status(upstreamRes.status);

    // Try to forward JSON; fallback to raw text.
    try {
      res.json(JSON.parse(text));
    } catch {
      res.type('text/plain').send(text);
    }
  } catch (err) {
    const status = err?.statusCode || 500;
    res.status(status).json({
      error: {
        message: err?.message || 'Proxy error',
      },
    });
  }
});

app.use((err, _req, res, _next) => {
  res.status(400).json({ error: { message: err?.message || 'Bad request' } });
});

const port = process.env.PORT ? Number(process.env.PORT) : 3000;
app.listen(port, '0.0.0.0', () => {
  // eslint-disable-next-line no-console
  console.log(`drawio-ai-proxy listening on :${port}`);
});

