import {createRequire} from 'node:module'
import {createServer} from 'node:http'
import {handlerFor} from './index.mjs'
import assert from 'node:assert/strict'
import {setTimeout as wait} from 'node:timers/promises'
import {mkdirSync} from 'node:fs'
mkdirSync('.runtime',{recursive:true})
const {chromium}=createRequire(import.meta.url)('playwright')
const tracks=Array.from({length:566},(_,i)=>({key:'qqmusic:'+i,title:'样本 '+i,artist:'合成歌手',source:'qqmusic',duration:176}))
let active=0,switchTime=Infinity,requested=0,polls=0,post=false,fail=false
const calls=[]
const api={async call(a){
  const ok=data=>({ok:true,data})
  calls.push(a.op)
  if(a.op==='play'){
    if(fail){await wait(80);return {ok:false,error:'模拟点播失败'}}
    requested=a.index;switchTime=performance.now()+680;await wait(130)
    return ok({queued:a.keys.length})
  }
  if(a.op==='status'||a.op==='home'){
    if(a.op==='status')polls++
    if(performance.now()>=switchTime)active=requested
    return ok({version:1,providers:{qqmusic:{connected:true}},lists:[{key:'qqmusic:fav',kind:'likes',source:'qqmusic',name:'我喜欢',complete:true,count:1}],player:{...tracks[active],mode:'loop',state:'playing',position:4,volume:65}})
  }
  if(a.op==='mix'||a.op==='list')return ok(tracks)
  if(a.op==='lyrics'||a.op==='comments'){
    assert.equal(a.key,tracks[active].key)
    return ok(a.op==='lyrics'?{lines:[[0,'测试行','']]}:[])
  }
  if(a.op==='edit')return ok({token:'fixture',changes:[{track:tracks[1],op:'add'}]})
  if(a.op==='commit'){post=true;await wait(180);return ok({uncertain:true,message:'模拟未确认'})}
  throw Error(a.op)
}}
const app=createServer(handlerFor(api))
// Chromium blocks some ephemeral ports on Windows, including 6665–6669.
for(let attempt=0;attempt<20;attempt++){
 await new Promise(resolve=>app.listen(0,'127.0.0.1',resolve))
 const port=app.address().port
 if(port>1024&&![2049,3659,4045,5060,5061,6000,6566,6665,6666,6667,6668,6669,6697,10080].includes(port))break
 await new Promise(r=>app.close(r))
}
const browser=await chromium.launch({channel:'chrome',headless:true})
try{
  const page=await browser.newPage({viewport:{width:1180,height:800}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.name))
  page.setDefaultTimeout(5200)
  await page.goto('http://127.0.0.1:'+app.address().port+'/music/')
  await page.locator('.song .meta').nth(1).waitFor()
  const elapsed=await page.evaluate(async()=>{
    const now=performance.now()
    document.querySelectorAll('.song .meta')[1].click()
    const click=performance.now()-now
    const instant=!document.getElementById('stage').hidden&&document.getElementById('stageTitle').textContent==='样本 1'
    while(document.getElementById('stage').hidden)await new Promise(requestAnimationFrame)
    await new Promise(requestAnimationFrame)
    return {frame:Math.round(performance.now()-now),click:Math.round(click),instant}
  })
  await page.locator('.verse').first().waitFor()
  const detected=Math.round(performance.now()-switchTime)
  console.log('fixture: 130ms RPC, 680ms ready; first frame (ms)',elapsed,'ready to lyrics (ms)',detected,'status polls',polls)
  assert.equal(await page.locator('#stageTitle').textContent(),'样本 1')
  if(!process.env.BASELINE){
    assert(elapsed.instant&&elapsed.click<120&&elapsed.frame<500&&detected<600)
    await page.click('#minimize')
    await page.locator('.song .meta').nth(2).click()
    await page.click('#minimize')
    await page.locator('.song .meta').nth(3).click()
    await page.locator('.verse').first().waitFor()
    assert.equal(await page.locator('#stageTitle').textContent(),'样本 3')
    await page.click('#minimize')
    fail=true
    await page.locator('.song .meta').nth(4).click()
    await page.locator('#toast').filter({hasText:'模拟点播失败'}).waitFor()
    assert(await page.locator('#stage').isHidden())
    await page.evaluate(()=>{const b=document.querySelectorAll('.heart')[1]; b.click();b.click()})
    await page.locator('#toast').filter({hasText:'模拟未确认'}).waitFor()
    assert.equal(await page.locator('.heart.liked').count(),0)
    assert.equal(calls.filter(n=>n==='commit').length,1)
    assert(post)
    assert.deepEqual(errors,[])
    console.log('rapid switch, failure recovery, double-click and unverified heart OK')
  }
}finally{await browser.close();app.close()}
