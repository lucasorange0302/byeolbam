/* 임시 진단용 — 배포 후 바로 삭제합니다. */
'use strict';
module.exports = async function handler(req, res) {
  const out = {};
  const probe = async (name, url, init) => {
    try {
      const r = await fetch(url, init || {});
      const t = await r.text();
      out[name] = { status: r.status, ct: r.headers.get('content-type'), body: t.slice(0, 150) };
    } catch (e) {
      out[name] = { err: String(e).slice(0, 150) };
    }
  };
  await probe('models_noauth', 'https://models.github.ai/inference/chat/completions', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model: 'openai/gpt-4o-mini', messages: [{ role: 'user', content: 'hi' }], max_tokens: 5 })
  });
  await probe('models_models', 'https://models.github.ai/inference/models');
  await probe('github_zen', 'https://api.github.com/zen');
  await probe('httpbin', 'https://httpbin.org/get');
  await probe('models_with_token', 'https://models.github.ai/inference/chat/completions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + (process.env.GITHUB_MODELS_TOKEN || '') },
    body: JSON.stringify({ model: 'openai/gpt-4o-mini', messages: [{ role: 'user', content: 'say ok' }], max_tokens: 5 })
  });
  out.tokenLen = (process.env.GITHUB_MODELS_TOKEN || '').length;
  out.tokenPrefix = (process.env.GITHUB_MODELS_TOKEN || '').slice(0, 4);
  res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(out));
};
