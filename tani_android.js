const { _android } = require("playwright-core");
(async () => {
  const [c] = await _android.devices({ omitDriverInstall: true }); const A = "http://127.0.0.1:5050"; let s;
  for (let i = 0; i < 60; i++) { s = await (await c.webView({ pkg: process.argv[2] }, { timeout: 60000 })).page(); if (!s.isClosed() && s.url().startsWith(A)) break; await new Promise(r => setTimeout(r, 1000)); }
  console.log("TANI WebView", await s.evaluate(() => navigator.userAgent));
  await require("./tani.js")(s, A, (m) => console.log("TANI", m), 30000); process.exit(0);
})().catch(h => { console.log("TANI HATA", h.message); process.exit(1); });
