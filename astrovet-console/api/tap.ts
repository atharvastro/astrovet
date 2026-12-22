// astrovet-console/api/tap.ts
const GAIA_TAP = 'https://esa.int';
const VIZIER_TAP = 'https://unistra.fr';

const ALLOWED_TARGETS: Record<string, string> = {
  gaia: GAIA_TAP,
  vizier: VIZIER_TAP,
};

export default async function handler(req: any, res: any) {
  if (req.method !== 'POST') {
    res.status(405).send('Method Not Allowed');
    return;
  }

  try {
    const body = typeof req.body === 'string' ? JSON.parse(req.body) : req.body;
    const service = body?.service;
    const query = body?.query;

    const targetUrl = ALLOWED_TARGETS[service];
    if (!targetUrl || typeof query !== 'string' || !query.trim()) {
      res.status(400).send('Invalid TAP service or ADQL query');
      return;
    }

    const upstream = await fetch(targetUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Accept': 'text/csv, text/plain, */*',
      },
      body: new URLSearchParams({
        REQUEST: 'doQuery',
        LANG: 'ADQL',
        FORMAT: 'csv',
        QUERY: query,
      }),
    });

    const text = await upstream.text();
    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.status(upstream.status).send(text);
  } catch (err: any) {
    res.status(502).send(`TAP Proxy Error: ${err?.message || 'Upstream fetch failed'}`);
  }
}
