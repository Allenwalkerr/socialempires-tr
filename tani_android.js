const { _android } = require("playwright-core");
(async () => {
  const [c] = await _android.devices({ omitDriverInstall: true }); const A = "http://127.0.0.1:5050"; let s;
  for (let i = 0; i < 60; i++) { s = await (await c.webView({ pkg: process.argv[2] }, { timeout: 60000 })).page(); if (!s.isClosed() && s.url().startsWith(A)) break; await new Promise(r => setTimeout(r, 1000)); }
  console.log("TANI WebView", await s.evaluate(() => navigator.userAgent));
  const fs = require("fs");
  const olc = () => s.evaluate(() => new Promise((c) => { const o=document.querySelector('ruffle-player'), t=o&&o.shadowRoot.querySelector('canvas'); if(!t) return c('tuval yok'); let n=0,en=0;(function d(){requestAnimationFrame(()=>{const u=document.createElement('canvas');u.width=190;u.height=150;const g=u.getContext('2d');g.drawImage(t,0,0,190,150);const p=g.getImageData(0,0,190,150).data,m=new Set();for(let i=0;i<p.length;i+=4)m.add((p[i]>>4)<<8|(p[i+1]>>4)<<4|p[i+2]>>4);en=Math.max(en,m.size);++n<20?d():c(en)})})()}));
  const ac = async (bos) => { await s.goto(A + (bos ? "/play.html" : "/new.html")); await s.waitForSelector("#kralliga-gir");
    if (bos) await s.evaluate(() => { window.OYUN_AYARI.swf = "/yok.swf"; });
    await s.locator("#kralliga-gir").dispatchEvent("click"); };
  await ac(false); await s.waitForSelector("#yukleme[hidden]", { state: "attached", timeout: 200000 }); await s.waitForTimeout(30000);
  console.log("TANI gercek oyun, tuval rengi", await olc());
  await ac(true); await s.waitForTimeout(12000); console.log("TANI bos oyun, tuval rengi", await olc());
  await ac(false); await s.waitForTimeout(45000);
  fs.writeFileSync("oyun-ekran.png", await c.shell("screencap -p")); console.log("TANI gercek ekran alindi", fs.statSync("oyun-ekran.png").size);
  process.exit(0);
})().catch(h => { console.log("TANI HATA", h.message); process.exit(1); });
