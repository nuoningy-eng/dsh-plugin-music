import http from 'node:http'
import {createRequire} from 'node:module'
import assert from 'node:assert/strict'
import {Bridge} from './bridge.mjs'
import {handlerFor} from './index.mjs'
import {mkdirSync} from 'node:fs'
mkdirSync('.runtime',{recursive:true})
const {chromium}=createRequire(import.meta.url)('playwright')
const bridge=new Bridge()
let mock=true,coverImage
let playmode='loop',position=24,fixtureKey='qqmusic:3'
const hearts=new Set(['qqmusic:1','qqmusic:3','qqmusic:5','qqmusic:7'])
let pending,commits=0,selection
const votes=new Set()
let playCalls=0,queueActive=false,queueEdition=null,todayEdition=499,calendarDay='2026-12-26'
const editions=Array.from({length:5},(_,i)=>({created:500-i,title:'私选示例 '+(i+1),planned:'2026-12-'+(25+i),count:8}))
const synthetic=({op,key,value,sort,full,action,keys,index,edition,liked})=>{
 if(op==='lyrics')return {lines:['雨后的街角','一把蓝色的伞','水面映着招牌','慢慢变成一片海','远处还有人在等车','夜风从窗边经过','我们沿着河岸走','路灯一盏一盏亮起','小船停在桥下','今天不必匆忙','听一听雨后的声音','顺着水光回家','晚安，明天再见'].map((v,i)=>[4000*i,v,''])}
 if(op==='portrait'){
   const group=(name,count)=>({name,count,keys:['qqmusic:1'],examples:[{title:'夜空里',artist:'汀洲'},{title:'等一阵风',artist:'远山'}]})
   return {total:90,labeled:60,both:15,excluded:1,events:{finish:3,skip:1,positive:2},axes:{style:[group('独立与摇滚',24),group('民谣与唱作',22),group('华语流行',14)],language:[group('器乐',20)],sound:[group('木吉他',9)],theme:[],mood:[],version:[],year:[]}}
 }
 if(op==='play'){playCalls++;fixtureKey=keys[index];return {queued:keys.length}}
 if(op==='control'&&action==='seek')position=value
 if(op==='artRead'&&edition===499)return {image:coverImage}
 if(op==='artRead'||op==='artStatus')return {}
 if(op==='voteEdition'){
   if(liked)votes.add(edition);else votes.delete(edition)
   return {created:edition,upvoted:liked}
 }
 if(full)return {upvoted:votes.has(edition),...(editions.find(ep=>ep.created===edition)||editions[0]),summary:'个人歌单',insights:['示例画像'],tracks:synthetic({op:'mix'})}
 if(op==='control'&&action==='mode')playmode=value
 const l={key:fixtureKey,title:'岛屿的黄昏',artist:'清禾',album:'穿过蓝色港口',codec:'flac',hz:48000,source:'qqmusic',mode:playmode,state:'paused',position,duration:180,volume:70}
 const providers={qqmusic:{connected:true}}
 if(op==='control')return l
 if(op==='comments')return [{name:'示例',text:sort+' <a>文本</a>',likes:4,time:1798609200}]
 if(op==='list'&&key==='netease:7')return [{key:'netease:8',title:'历史',source:'netease',duration:60}]
 if(op==='addToPlaylist')selection=keys
 if(op==='addToPlaylist')return {batch:true,year:'2026',changes:[{index:0,op:'add',track:{title:'示例',artist:'甲'},source:'qqmusic',target:'2026'}],issues:[]}
 if(op==='edit'){pending={key,action};return {token:'test',changes:[{index:0,op:action,track:{key}}],issues:[]}}
 if(op==='commit'){
  commits++
  const liked=pending.action==='add'
  if(liked)hearts.add(pending.key);else hearts.delete(pending.key)
  return {done:1,uncertain:false,liked,message:'测试已确认'}
 }
 if(op==='home'||op==='status')return {version:99,player:l,providers,queueActive,queueEdition,todayEdition,calendarDay,series:editions,edition:{...editions[0],summary:'个人歌单',insights:['示例画像']},lists:['我喜欢','自驾出行','2025','2024','2023','2022','2021','2020','2019'].map((name,i)=>({name,year:i?name:'',kind:i?'own':'likes',key:'qqmusic:'+i,source:'qqmusic',complete:true,count:40+i})).concat({name:'以前喜欢',source:'netease',kind:'likes',key:'netease:7',complete:true,count:1})}
 return ['夜空里','等一阵风','漫步','岛屿的黄昏','北方来信','海岸线','序曲','落日之后'].map((title,i)=>({key:'qqmusic:'+i,liked:hearts.has('qqmusic:'+i),bucket:i%2?'heart':'fresh',title,artist:['汀洲','远山','白鸟','清禾'][i%4],source:'qqmusic',duration:198+12*i,reason:['我喜欢','2025 年歌单','收藏歌单'][i%3]}))
}
const server=http.createServer(handlerFor({call(a){
 if(!(mock&&['artRead','artStatus','voteEdition','portrait','lyrics','play','selection','commit'].includes(a.op))&&!['addToPlaylist','control','comments','queue','home','status','mix','list','local','edit','summary'].includes(a.op))throw Error('unexpected request')
 return mock?{ok:true,data:synthetic(a)}:bridge.call(a)
}}))
// Chromium blocks some ephemeral ports on Windows, including 6665–6669.
for(let attempt=0;attempt<20;attempt++){
 await new Promise(r=>server.listen(0,'127.0.0.1',r))
 const port=server.address().port
 if(port>1024&&![2049,3659,4045,5060,5061,6000,6566,6665,6666,6667,6668,6669,6697,10080].includes(port))break
 await new Promise(r=>server.close(r))
}
let browser
try{
 browser=await chromium.launch({channel:'chrome',headless:true})
 const page=await browser.newPage({viewport:{width:1160,height:760}})
 page.setDefaultTimeout(6500)
 const errors=[]
 page.on('pageerror',e=>errors.push(e.name))
 const url='http://127.0.0.1:'+server.address().port+'/music/'
 coverImage=await page.evaluate(()=>{
   const c=document.createElement('canvas')
   c.width=c.height=1
   const ctx=c.getContext('2d')
   ctx.fillStyle='#32887e'
   ctx.fillRect(0,0,1,1)
   return c.toDataURL().split(',')[1]
 })
 await page.goto(url)
 await page.locator('.song').first().waitFor({timeout:40000})
 const counts=await page.locator('#lists > .nav').count()
 assert(counts>=1)
 await page.locator('#lists > .nav').first().click()
 await page.waitForFunction(()=>document.getElementById('desc').innerText.includes('首'))
 await page.locator('.song .meta').first().waitFor()
 await page.locator('.song').first().getByTitle('维护歌单和推荐偏好').click()
 const chosen=await page.locator('#detail select').evaluate(e=>e.options[e.selectedIndex]?.textContent)
 assert.equal(chosen,'请选择已有歌单')
 await page.locator('#close').click()
 assert.equal(await page.locator('#actions #pair,#actions #annual').count(),0)
 assert.equal(await page.getByText('年度整理',{exact:true}).count(),0)
 await page.locator('#forYou').click()
 assert.equal(await page.locator('#modes button').first().innerText(),'私选')
 await page.getByRole('button',{name:'专注',exact:true}).click()
 await page.waitForFunction(()=>document.getElementById('title').innerText.includes('专注'))
 await page.locator('#accounts').click()
 assert.equal(await page.locator('#detail .line').count(),2)
 await page.locator('#close').click()
 mock=true
 await page.reload()
 await page.locator('#modes button.active').waitFor()
 assert.equal(await page.locator('#modes button.active').innerText(),'私选')
 await page.locator('#episodeSwitch select').waitFor()
 assert.equal(await page.locator('#episodeSwitch option').count(),5)
 const checkEdition=async n=>page.waitForFunction(n=>document.querySelector('#episodeSwitch select')?.value===String(501-n)&&document.querySelector('#title').innerText==='私选示例 '+n,n)
 await checkEdition(2)
 const art=page.locator('main>.editionArt')
 await art.waitFor({state:'visible',timeout:5000})
 assert.equal(await art.evaluate(el=>el.width),1)
 const colors=()=>page.evaluate(()=>{
   const bg=selector=>getComputedStyle(document.querySelector(selector)).backgroundColor
   const fg=selector=>getComputedStyle(document.querySelector(selector)).color
   return [bg('#playAll'),bg('#toggle'),fg('#voteEdition'),fg('#modes .active')]
 })
 const teal=await colors()
 assert.equal(new Set(teal).size,1)
 const [r,g,b]=teal[0].match(/\d+/g).map(Number)
 assert.ok(g>b&&b>r)
 assert.ok(await art.evaluate(el=>el.clientHeight>=document.querySelector('section').clientHeight&&el.getContext('2d').getImageData(0,0,1,1).data[3]>0))
 await page.locator('#settings').click()
 await page.getByText('显示私选背景图和唱片',{exact:true}).click()
 await art.waitFor({state:'hidden'})
 await page.getByText('显示私选背景图和唱片',{exact:true}).click()
 await art.waitFor({state:'visible'})
 await page.getByRole('button',{name:'深色',exact:true}).click()
 await page.getByRole('button',{name:'海蓝',exact:true}).click()
 const follow=page.getByLabel('主题色跟随私选封面')
 assert.equal(await follow.isChecked(),false)
 const manual=await colors()
 assert.notEqual(manual[0],teal[0])
 await page.getByText('紧凑歌曲列表',{exact:true}).click()
 await page.reload()
 await checkEdition(2)
 assert.equal(await page.locator('html').evaluate(e=>e.style.colorScheme),'dark')
 assert.equal(await page.locator('html.dense').count(),1)
 await page.locator('#settings').click()
 await art.waitFor({state:'visible'})
 assert.deepEqual(await colors(),manual)
 await follow.check()
 assert.notEqual((await colors())[0],manual[0])
 await page.getByRole('button',{name:'恢复默认外观'}).click()
 await page.locator('#close').click()
 await page.locator('#voteEdition').click()
 await page.locator('#voteEdition[aria-pressed=true]').waitFor()
 await page.reload()
 await checkEdition(2)
 assert.equal(await page.locator('#voteEdition').innerText(),'已赞')
 await page.locator('#voteEdition').click()
 await page.locator('#voteEdition[aria-pressed=false]').waitFor()
 assert.equal(votes.size,0)
 assert.match(await page.locator('#kicker').innerText(),/今日私选/)
 queueActive=true;queueEdition=497
 await page.reload()
 await checkEdition(4)
 assert.equal(await art.count(),0)
 calendarDay='2026-12-27';todayEdition=498
 await page.waitForFunction(()=>document.querySelector('#episodeSwitch option[value="498"]')?.textContent.includes('今日'))
 await checkEdition(4)
 await page.getByRole('button',{name:'私选',exact:true}).click()
 await checkEdition(4)
 queueEdition=null
 await page.reload()
 await page.waitForFunction(()=>document.getElementById('title').innerText==='播放队列')
 queueActive=false
 await page.reload()
 await checkEdition(3)
 calendarDay='2026-12-28';todayEdition=497
 await checkEdition(4)
 await page.selectOption('#episodeSwitch select','498')
 await checkEdition(3)
 await page.getByLabel('下一张私选').click()
 await checkEdition(4)
 await page.locator('.seriesNav .nav').first().click()
 await checkEdition(1)
 assert.equal(playCalls,0)
 await page.locator('#accounts').click()
 await page.getByRole('button',{name:'退出账号',exact:true}).click()
 await page.getByRole('button',{name:'确认退出'}).waitFor()
 await page.getByRole('button',{name:'取消',exact:true}).click()
 await page.locator('#close').click()
 await page.waitForFunction(()=>document.querySelectorAll('.song').length===8)
 await page.getByRole('button',{name:'私选',exact:true}).click()
 await page.locator('.curated .why').first().waitFor()
 await page.getByText('我的听歌画像').click()
 await page.getByText('独立与摇滚',{exact:true}).waitFor()
 await page.screenshot({path:'.runtime/portrait-1160.png'})
 await page.locator('.groupRow summary').first().click()
 await page.getByRole('button',{name:'查看 QQ 曲目 · 1 首'}).waitFor()
 await page.getByRole('button',{name:'编曲'}).click()
 await page.getByText('木吉他',{exact:true}).waitFor()
 await page.getByText('本期选歌依据与反馈').click()
 await page.getByText('示例画像').waitFor()
 await page.locator('#close').click()
 await page.locator('.song .addList').nth(2).click()
 await page.getByText('批量选择').waitFor()
 await page.selectOption('#detail select','qqmusic:1')
 assert.equal(await page.locator('#detail input').count(),0)
 await page.getByText('预览加入').click()
 await page.getByText('确认写回').waitFor()
 assert.deepEqual(selection,['qqmusic:2'])
 assert(await page.locator('#detail input').first().isChecked())
 await page.locator('#close').click()
 assert.equal(await page.locator('.heart.liked').count(),4)
 await page.locator('.song .addList').first().click()
 await page.selectOption('#detail select','qqmusic:2')
 await page.getByText('批量选择').click()
 assert.equal(await page.locator('#detail select').inputValue(),'qqmusic:2')
 assert.equal(await page.locator('#detail input:checked').count(),1)
 await page.locator('#close').click()
 await page.locator('.heart.liked').first().click()
 await page.getByText('确认取消喜欢',{exact:true}).waitFor()
 assert.equal(await page.locator('#detail input').count(),0)
 await page.locator('#close').click()
 assert.equal(commits,0)
 await page.locator('.heart').first().click()
 assert.equal(await page.locator('#dialog[open]').count(),0)
 await page.waitForFunction(()=>document.querySelectorAll('.heart.liked:not(:disabled)').length===5)
 assert.equal(commits,1)
 await page.reload()
 await page.waitForFunction(()=>document.querySelectorAll('.heart.liked').length===5)
 await page.locator('.heart').first().click()
 await page.getByText('确认取消喜欢',{exact:true}).click()
 await page.waitForFunction(()=>document.querySelectorAll('.heart.liked').length===4)
 assert.equal(commits,2)
 for(const m of ['one_loop','random','sequential','loop']){
  await page.selectOption('#playMode',m)
  await page.waitForFunction(v=>document.querySelector('#playMode').value===v,m)
 }
 assert.equal(await page.locator('footer button').filter({hasText:'评论'}).count(),0)
 await page.selectOption('#platform','netease')
 await page.locator('.song .net').waitFor()
 assert.equal(await page.locator('.song button,#pair:visible,#playAll:visible,#sync:visible').count(),0)
 await page.click('#forYou')
 await page.waitForFunction(()=>document.querySelectorAll('.song').length===8)
 for(const [w,h] of [[1160,760],[390,760]]){
  await page.setViewportSize({width:w,height:h})
  assert(await page.evaluate(()=>document.body.scrollWidth===innerWidth))
  assert(await page.evaluate(()=>document.querySelector('.song .addList').getBoundingClientRect().right<innerWidth))
  assert(await page.evaluate(()=>document.querySelector('#queue').getBoundingClientRect().right<=innerWidth))
  await page.screenshot({path:'.runtime/test-'+w+'.png'})
  await page.getByRole('button',{name:'私选',exact:true}).click()
  await page.locator('.curated .why').first().waitFor()
  assert(await page.evaluate(()=>document.body.scrollWidth===innerWidth))
  await page.locator('#episodeSwitch select').waitFor()
  await page.screenshot({path:'.runtime/curated-'+w+'.png'})
  await page.locator('#now').click()
  await page.locator('#verses .verse.on').waitFor({timeout:4500})
  await page.locator('#notes .comment').waitFor({state:'attached'})
  await page.waitForFunction(()=>Math.abs(document.querySelector('.verse.on').getBoundingClientRect().top-document.getElementById('verses').getBoundingClientRect().top-document.getElementById('verses').clientHeight/2)<50)
  assert(await page.evaluate(()=>document.body.scrollWidth===innerWidth))
  await page.screenshot({path:'.runtime/stage-'+w+'.png'})
  if(w===390)await page.click('#showNotes')
  await page.selectOption('#sortNotes','latest')
  await page.locator('#notes').getByText('latest <a>文本</a>').waitFor()
  assert.equal(await page.locator('.comment a').count(),0)
  assert.equal(await page.locator('footer #comments').count(),0)
  if(w===390)await page.click('#showText')
  await page.locator('.verse').nth(7).click()
  await page.waitForFunction(()=>document.querySelector('.verse.on')?.textContent==='路灯一盏一盏亮起')
  await page.keyboard.press('Escape')
  assert(await page.locator('#stage').isHidden())
  await page.locator('.song .meta').first().click()
  await page.locator('#stage').waitFor()
  await page.click('#minimize')
  await page.click('#forYou')
 }
 assert.deepEqual(errors,[])
 console.log('ui smoke passed: desktop, mobile, fixture screenshots. no playback or writes')
}finally{
 if(browser)await browser.close()
 server.close()
 bridge.close()
}
