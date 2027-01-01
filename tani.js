// Ortak tanı: düz WebGL tuvali + Ruffle'ın her çizicisi; hem ekran görüntüsü hem tuvalin kendi pikselleri
const say = async (s, png, kutu) => s.evaluate(async ([b, k]) => { const h=Uint8Array.from(atob(b),c=>c.charCodeAt(0)); const r=await createImageBitmap(new Blob([h]));
  const o=r.width/innerWidth,t=document.createElement('canvas');t.width=k[2]*o;t.height=k[3]*o;const c=t.getContext('2d');c.drawImage(r,-k[0]*o,-k[1]*o);
  const p=c.getImageData(0,0,t.width,t.height).data,m=new Map();for(let i=0;i<p.length;i+=4){const v=(p[i]>>4)<<8|(p[i+1]>>4)<<4|p[i+2]>>4;m.set(v,(m.get(v)||0)+1)}
  const e=[...m].sort((a,b)=>b[1]-a[1]);return e.length+' renk, en yaygın #'+e[0][0].toString(16)+' %'+Math.round(e[0][1]*400/p.length)}, [png.toString('base64'), kutu]);
module.exports = async (s, ADRES, yaz, on) => {
  await s.goto(ADRES + '/new.html'); await s.waitForSelector('#kralliga-gir');
  for (const aa of [false, true]) {
    const ic = await s.evaluate((aa) => { const t=document.createElement('canvas');t.id='dz';t.width=t.height=300;t.style.cssText='position:fixed;left:0;top:0;width:300px;height:300px;z-index:99999';document.body.append(t);
      const g=t.getContext('webgl2',{antialias:aa,preserveDrawingBuffer:true});if(!g)return'webgl2 yok';g.clearColor(0,0,1,1);g.clear(g.COLOR_BUFFER_BIT);
      const p=g.createProgram();for(const[y,k]of[[g.VERTEX_SHADER,'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}'],[g.FRAGMENT_SHADER,'void main(){gl_FragColor=vec4(1.,0.,0.,1.);}']]){const q=g.createShader(y);g.shaderSource(q,k);g.compileShader(q);g.attachShader(p,q)}
      g.linkProgram(p);g.useProgram(p);g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1]),g.STATIC_DRAW);g.enableVertexAttribArray(0);g.vertexAttribPointer(0,2,g.FLOAT,false,0,0);g.drawArrays(g.TRIANGLES,0,3);
      const b=new Uint8Array(8);g.readPixels(60,60,1,1,g.RGBA,g.UNSIGNED_BYTE,b);g.readPixels(290,290,1,1,g.RGBA,g.UNSIGNED_BYTE,b,4);return'iç piksel '+[...b].join(',')+' hata '+g.getError()}, aa);
    await s.waitForTimeout(1500);
    yaz(`DUZ aa=${aa}: ${ic}; görüntü ${await say(s, await s.screenshot(), [0,0,300,300])}`);
    await s.evaluate(() => document.getElementById('dz').remove());
  }
  for (const cizici of ['canvas', 'webgl', 'wgpu-webgl']) { try {
    await s.goto(ADRES + '/play.html'); await s.waitForSelector('#kralliga-gir');
    await s.addScriptTag({ url: await s.evaluate(() => window.OYUN_AYARI.ruffle) });
    await s.evaluate((c) => { let v=window.RufflePlayer.config||{};Object.defineProperty(window.RufflePlayer,'config',{configurable:true,get:()=>v,set(y){v=Object.assign({},y,{preferredRenderer:c,quality:'low'})}});window.RufflePlayer.config={} }, cizici);
    await s.locator('#kralliga-gir').dispatchEvent('click');
    await s.waitForSelector('#yukleme[hidden]', { state: 'attached', timeout: 120000 }); await s.waitForTimeout(on);
    const k = await s.evaluate(() => { const r=document.getElementById('oyun-kutusu').getBoundingClientRect();return[r.left,r.top,r.width,r.height] });
    const ic = await s.evaluate(() => new Promise((c) => { const t=document.querySelector('ruffle-player').shadowRoot.querySelector('canvas');let n=0,en=0;(function d(){requestAnimationFrame(()=>{const u=document.createElement('canvas');u.width=190;u.height=150;const g=u.getContext('2d');g.drawImage(t,0,0,190,150);const p=g.getImageData(0,0,190,150).data,m=new Set();for(let i=0;i<p.length;i+=4)m.add(p[i]<<16|p[i+1]<<8|p[i+2]);en=Math.max(en,m.size);++n<20?d():c(`tuval ${t.width}x${t.height}, içinde en çok ${en} renk`)})})()}));
    yaz(`RUFFLE ${cizici}: ${ic}; görüntü ${await say(s, await s.screenshot({ path: `oyun-${cizici}.png` }), k)}`);
  } catch (h) { yaz(`RUFFLE ${cizici}: HATA ${h.message.slice(0,150)}`); } }
};
