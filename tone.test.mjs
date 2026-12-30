import test from 'node:test'
import assert from 'node:assert/strict'
import {palette,artworkColor} from './tone.js'
function light(v){
 assert.match(v,/^#[a-f0-9]{6}$/)
 return [1,3,5].map(i=>parseInt(v.slice(i,i+2),16)/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4)
 .reduce((a,x,i)=>a+x*[.2126,.7152,.0722][i],.05)
}
test('custom themes meet text contrast',()=>{
 for(const dark of [true,false])for(const color of ['#ffffff','#101010','#808080','#ff00ff','#ff0000','#00ff00','#0000ff','#ffad19','#087657','#6e62bd','invalid']){
  const p=palette(color,dark)
  for(const bg of [p.bg,p.soft,p.pale,p.pop])for(const text of [p.ink,p.spot,p.dim]){
   const r=light(text)/light(bg);assert.ok(Math.max(r,1/r)>=4.5)
  }
 }
})

test('artworkColor picks dominant chromatic tone', () => {
  const px = (w,h,f) => {
    const a = new Uint8ClampedArray(w*h*4);
    for (let i=0;i<w*h;i++) a.set(f(i), i*4);
    return a;
  };
  const rgb = h => h.match(/[0-9a-f]{2}/gi).map(x=>parseInt(x,16));
  const teal = px(16,16,i => i===0 ? [255,0,0,255] : i<5 ? [255,200,0,255] : [0,160,160,255]);
  const ct = artworkColor(teal,16,16);
  assert.match(ct,/^#[0-9a-f]{6}$/i);
  let [r,g,b] = rgb(ct);
  assert.ok(r < g && r < b, `teal should dominate, got ${ct}`);
  const clear = new Uint8ClampedArray(16*16*4);
  assert.equal(artworkColor(clear,16,16), '');
  const gray = px(16,16,i => { const v=(i*37)%256; return [v,v,v,255]; });
  assert.equal(artworkColor(gray,16,16), '');
  const red = px(16,16,i => i%5===0 ? [0,0,255,255] : i%2 ? [255,0,16,255] : [255,16,0,255]);
  const cr = artworkColor(red,16,16);
  assert.match(cr,/^#[0-9a-f]{6}$/i);
  [r,g,b] = rgb(cr);
  assert.ok(r > g && r > b, `red should dominate, got ${cr}`);
});
