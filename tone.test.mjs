import test from 'node:test'
import assert from 'node:assert/strict'
import {palette} from './tone.js'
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
