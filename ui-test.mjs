import http from 'node:http'
import {createRequire} from 'node:module'
import assert from 'node:assert/strict'
import {Bridge} from './bridge.mjs'
import {handlerFor} from './index.mjs'
import {mkdirSync} from 'node:fs'
mkdirSync('.runtime',{recursive:true})
const {chromium}=createRequire(import.meta.url)('playwright')
const bridge=new Bridge()
let mock=true,coverImage,simPlaying=false,notesCalls=0,missingInQueue=false
const libraryCalls=[]
let testingLibrary=false
let longLists=false,playmode='loop',position=24,fixtureKey='qqmusic:3'
const hearts=new Set(['qqmusic:1','qqmusic:3','qqmusic:5','qqmusic:7'])
let pending,commits=0,selection
const votes=new Set()
let playCalls=0,queueActive=false,queueEdition=null,todayEdition=499,calendarDay='2026-12-26'
const editions=Array.from({length:5},(_,i)=>({created:500-i,title:'私选示例 '+(i+1),planned:'2026-12-'+(25+i),count:8}))
const synthetic=args=>{
 const {op,key,value,sort,full,action,keys,index,edition,liked,source,historyKey,recent}=args
 if(testingLibrary){
   libraryCalls.push(args)
   const row=(id,liked=false)=>({key:'qqmusic:'+id,source:'qqmusic',title:'曲目'+id,artist:'样例',liked,duration:195})
   if(op==='local'&&recent)return [{...row(3),listenedAt:1750000000,plays:3}]
   if(op==='list'||op==='local'){
     if(key==='netease:7'||source==='netease')return [
       {...row(1,true),historyKey:'netease:1'},
       {title:'曲目2 Live',artist:'演唱者',source:'netease',key:'netease:2',duration:200},
       {...row(3),historyKey:'netease:3'}
     ]
     return [row(1,true)]
   }
   if(op==='search'&&historyKey==='netease:2')return {...row(2),historyKey}
 }
 if(op==='lyrics')return {lines:['雨后的街角','一把蓝色的伞','水面映着招牌','慢慢变成一片海','远处还有人在等车','夜风从窗边经过','我们沿着河岸走','路灯一盏一盏亮起','小船停在桥下','今天不必匆忙','听一听雨后的声音','顺着水光回家','晚安，明天再见'].map((v,i)=>[4000*i,v,''])}
 if(op==='portrait'){
   const group=(name,count)=>({name,count,keys:['qqmusic:1'],examples:[{title:'夜空里',artist:'汀洲'},{title:'等一阵风',artist:'远山'}]})
   return {total:90,labeled:60,both:15,excluded:1,events:{finish:3,skip:1,positive:2},axes:{style:[group('独立与摇滚',24),group('民谣与唱作',22),group('华语流行',14)],language:[group('器乐',20)],sound:[group('木吉他',9)],theme:[],mood:[],version:[],year:[]}}
 }
 if(op==='queue')return Array.from({length:88},(_,i)=>({key:i===46&&!missingInQueue?fixtureKey:'qqmusic:'+(100+i),title:'模拟歌曲 '+(i+1),artist:'示例歌手',source:'qqmusic',duration:190}))
 if(op==='play'){
   playCalls++;fixtureKey=keys[index];queueEdition=edition;queueActive=true
   return {queued:keys.length}
 }
 if(op==='list'&&longLists)return Array.from({length:100},(_,i)=>({
   key:'qqmusic:'+i,title:'模拟曲目 '+i,artist:'示例',source:'qqmusic',duration:120
 }))
 if(op==='control'&&action==='seek')position=value
 if(op==='artRead'&&edition===499)return {image:coverImage}
 if(op==='artRead'||op==='artStatus')return {}
 if(op==='voteEdition'){
   if(liked)votes.add(edition);else votes.delete(edition)
   return {created:edition,upvoted:liked}
 }
 if(full)return {upvoted:votes.has(edition),...(editions.find(ep=>ep.created===edition)||editions[0]),summary:'QQ 红心与网易云历史',insights:['QQ 音乐与网易云本机历史'],tracks:synthetic({op:'mix'})}
 if(op==='control'&&action==='mode')playmode=value
 const l={key:fixtureKey,title:'岛屿的黄昏',artist:'清禾',album:'穿过蓝色港口',codec:'flac',hz:48000,source:'qqmusic',mode:playmode,state:simPlaying?'playing':'paused',position,duration:180,volume:70}
 const providers={qqmusic:{connected:true}}
 if(op==='control')return l
 if(op==='comments')notesCalls++
 if(op==='comments')return [
   {name:'示例',text:sort+' <a>文本</a>',likes:4,time:1798609200},
   {name:'听海的人',text:'傍晚出发，每一站都停一小会。'.repeat(25),likes:3,time:1798509200},
   ...Array.from({length:10},(_,i)=>({name:'听众'+i,text:'第'+i+'条留言',likes:0,time:1798309200-i*86400}))
 ]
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
 return ['夜空里','等一阵风','漫步','岛屿的黄昏','北方来信','海岸线','序曲','落日之后'].map((title,i)=>({key:'qqmusic:'+i,liked:hearts.has('qqmusic:'+i),bucket:i%2?'heart':'fresh',title,artist:['汀洲','远山','白鸟','清禾'][i%4],source:'qqmusic',duration:198+12*i,reason:['QQ 我喜欢','2025 年歌单','网易云历史'][i%3]}))
}
const server=http.createServer(handlerFor({call(a){
 if(!(mock&&['search','artRead','artStatus','voteEdition','portrait','lyrics','play','selection','commit'].includes(a.op))&&!['addToPlaylist','control','comments','queue','home','status','mix','list','local','edit','summary'].includes(a.op))throw Error('unexpected request')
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
 const assertUnified=async()=>{
   assert.equal(await page.locator('#platform,select[aria-label="筛选音乐平台"]').count(),0)
   const copy=await page.evaluate(()=>{
     const fields=document.querySelectorAll('section [title],section [aria-label],#dialog[open] [title],#dialog[open] [aria-label]')
     return [document.body.innerText,...Array.from(fields,e=>[e.title,e.ariaLabel].join(' '))].join('\\n')
   })
   assert.doesNotMatch(copy,/QQ|网易云|筛选音乐平台/)
 }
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
 await assertUnified()
 const chosen=await page.locator('#detail select').evaluate(e=>e.options[e.selectedIndex]?.textContent)
 assert.equal(chosen,'请选择已有歌单')
 await page.locator('#close').click()
 assert.equal(await page.locator('#actions #pair,#actions #annual').count(),0)
 assert.equal(await page.getByText('年度整理',{exact:true}).count(),0)
 await page.locator('#forYou').click()
 assert.equal(await page.locator('#modes button').first().innerText(),'私选')
 await page.getByRole('button',{name:'专注',exact:true}).click()
 await page.waitForFunction(()=>document.getElementById('title').innerText.includes('专注'))
 await assertUnified()
 await page.locator('#accounts').click()
 assert.equal(await page.locator('#detail .line').count(),2)
 assert.match(await page.locator('#detail').innerText(),/QQ 音乐/)
 assert.match(await page.locator('#detail').innerText(),/网易云历史/)
 await page.locator('#close').click()
 mock=true
 await page.reload()
 await page.locator('#modes button.active').waitFor()
 assert.equal(await page.locator('#modes button.active').innerText(),'私选')
 await page.locator('#episodeSwitch select').waitFor()
 assert.equal(await page.locator('#episodeSwitch option').count(),5)
 const checkEdition=async n=>page.waitForFunction(n=>document.querySelector('#episodeSwitch select')?.value===String(501-n)&&document.querySelector('#title').innerText==='私选示例 '+n,n)
 await checkEdition(2)
 {
  await assertUnified()
  const selected=page.locator('#rows .song[aria-current=true]')
  await selected.waitFor()
  assert.equal(await selected.getAttribute('data-key'),fixtureKey)
  const meter=selected.locator('.trackMeter')
  assert.equal(await meter.locator('i:visible').count(),2)
  assert.ok(await selected.evaluate(el=>getComputedStyle(el).backgroundImage.includes('linear-gradient')))
  const rowHeight=await selected.evaluate(el=>el.offsetHeight)
  simPlaying=true
  fixtureKey='qqmusic:2'
  await page.waitForFunction(()=>document.querySelector('#rows .current')?.dataset.key==='qqmusic:2')
  assert.equal(await page.locator('#rows .song').nth(3).locator('.num').textContent(),'04')
  assert.equal(await meter.locator('i:visible').count(),3)
  assert.equal(await selected.evaluate(el=>el.offsetHeight),rowHeight)
  await page.emulateMedia({reducedMotion:'reduce'})
  assert.equal(await meter.locator('i').first().evaluate(el=>getComputedStyle(el).animationName),'none')
  await page.emulateMedia({reducedMotion:'no-preference'})
  simPlaying=false
  fixtureKey='qqmusic:3'
  await page.waitForFunction(()=>document.querySelector('#rows .current')?.dataset.key==='qqmusic:3')
  assert.equal(await selected.count(),1)
 }
 const art=page.locator('.coverPrint')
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
  const orig = page.viewportSize(), sizes = [[320,640],[390,844],[680,440],[681,710],[851,740],[1024,660],[1440,900],[2560,1440]];
  const near = (a,b) => Math.abs(a-b) <= 0.02;
  const overlap = (a,b) => a.x < b.x+b.width && b.x < a.x+a.width && a.y < b.y+b.height && b.y < a.y+a.height;
  try {
    for (const [width,height] of sizes) {
      await page.setViewportSize({width,height});
      await page.locator('#title').evaluate(el=>{el.textContent='夜行列车与海港的灯火 · 像一场久违的告别'})
      await page.locator('#desc').evaluate(el=>{el.prepend('沿海岸一直走到打烊的咖啡馆，听听一把木吉他和傍晚的潮声。')})
      await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
      const m = await page.evaluate(() => {
        const c = document.querySelector('button.coverZoom canvas.coverPrint'), r = c.getBoundingClientRect();
        const t = document.querySelector('#title').getBoundingClientRect();
        return { c:{...r.toJSON(), iw:c.width, ih:c.height}, t:t.toJSON(), zoom:c.parentElement.getBoundingClientRect().toJSON(),
          overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1 ||
            [...document.querySelectorAll('section')].some(s => s.scrollWidth > s.clientWidth + 1) };
      });
      assert(m.c.width > 0 && m.c.height > 0 && m.c.iw > 0 && m.c.ih > 0 && near(m.c.width/m.c.height, m.c.iw/m.c.ih), 'cover ratio/no crop');
      assert(!overlap(m.zoom, m.t), 'zoom control clear of title');
      assert(!m.overflow, 'horizontal overflow at '+width);
      const zoomBtn=page.locator('button.coverZoom')
      await zoomBtn.hover()
      const z=await zoomBtn.evaluate(btn=>{
        const sec=btn.closest('section'),sr=sec.getBoundingClientRect()
        const cvs=btn.querySelector('.coverPrint'),cr=cvs.getBoundingClientRect()
        const bs=getComputedStyle(btn),bar=document.querySelector('#toolbar').getBoundingClientRect()
        return {x:cr.right-sr.left-sec.clientWidth+sec.scrollLeft,y:cr.top-sr.top+sec.scrollTop,
          mask:getComputedStyle(cvs).maskImage,bg:bs.backgroundColor,shadow:bs.boxShadow,hit:btn.getBoundingClientRect().bottom>bar.top+1,passive:getComputedStyle(cvs).pointerEvents}
      })
      assert(Math.abs(z.x)<2&&Math.abs(z.y)<2,'cover edges at '+width+JSON.stringify(z))
      assert.match(z.mask,/gradient/)
      assert.equal(z.bg,'rgba(0, 0, 0, 0)')
      assert.equal(z.shadow,'none')
      assert(!z.hit)
      assert.equal(z.passive,'none')
      await zoomBtn.click()
      const dlg = page.locator('#dialog');
      await dlg.waitFor({state:'visible'});
      const b = await dlg.locator('canvas.coverLarge').boundingBox();
      assert(b && b.x >= -1 && b.y >= -1 && b.x+b.width <= width+1 && b.y+b.height <= height+1, 'dialog fits');
      await page.keyboard.press('Escape');
      await dlg.waitFor({state:'hidden'});
      await page.locator('#desc').evaluate(el=>el.firstChild.remove())
    }
  } finally {
    await page.setViewportSize(orig);
    await page.locator('#title').evaluate(el=>{el.textContent='私选示例 2'})
  }
 await page.locator('section').evaluate(el=>el.scrollTop=0)
 const layered=await art.evaluate(canvas=>{
   const r=canvas.getBoundingClientRect(),heart=document.querySelector('.song .heart')
   const h=heart.getBoundingClientRect(),x=h.left+h.width/2,y=h.top+h.height/2
   return r.top<y&&r.bottom>y&&r.left<x&&r.right>x&&heart.contains(document.elementFromPoint(x,y))
 })
 assert.ok(layered,'first song heart remains clickable over cover')
 assert.equal(playCalls,0)
 assert.ok(await art.evaluate(el=>getComputedStyle(el).objectFit==='contain'&&el.getContext('2d').getImageData(0,0,1,1).data[3]>0))
 await page.locator('#now').click()
 await page.locator('#stage').waitFor()
 assert.equal(await page.locator('#stageScene').isVisible(),true)
 assert.equal(await page.locator('#verses').evaluate(e=>getComputedStyle(e).getPropertyValue('--spot')),await page.locator('#playAll').evaluate(e=>getComputedStyle(e).getPropertyValue('--spot')))
 {
  await page.setViewportSize({ width: 1160, height: 760 });
  const snap = () => page.evaluate(() => {
    const r = s => { const b = document.querySelector(s)?.getBoundingClientRect(); return b && { x: b.x, y: b.y, w: b.width, h: b.height }; };
    return { url: location.href, stage: r('#stage'), fold: r('#foldNotes'), queue: r('#queue') };
  });
  const before = await snap();
  assert(before.stage && before.fold && before.queue && before.fold.x + before.fold.w <= before.queue.x + 1, 'comments and queue side by side');
  await page.click('#queue'); const panel = page.locator('#queuePanel'); await panel.waitFor({ state: 'visible' });
  await panel.evaluate(el=>Promise.all(el.getAnimations().map(a=>a.finished)))
  const pb = await panel.boundingBox(), fb = await page.locator('footer').boundingBox();
  assert(pb && pb.x >= 1160 / 2 - 80 && pb.x + pb.width <= 1161 && pb.width >= 1160 * 0.4 && pb.y >= 0 && pb.y + pb.height <= 761, 'panel in right half');
  assert(fb && fb.y >= 0 && fb.y + fb.height <= 761 && fb.height > 0, 'footer visible');
  assert(Math.abs(pb.y+pb.height-fb.y)<2,'queue ends above player')
  await page.locator('#queueList [aria-current=true]').waitFor({state:'attached'})
  await page.locator('#queueList').evaluate(el=>el.scrollTop=0)
  await page.click('#locateQueue');
  const cur = page.locator('#queueList [aria-current="true"]').first();
  assert(await cur.isVisible(), 'current queue item located and visible');
  const bounds=await cur.boundingBox()
  assert(bounds.y>=pb.y&&bounds.y+bounds.height<fb.y,'current item scrolled into view')
  await page.keyboard.press('Escape'); await panel.waitFor({ state: 'hidden' });
  const after = await snap();
  assert(after.url === before.url && JSON.stringify([after.stage, after.fold, after.queue]) === JSON.stringify([before.stage, before.fold, before.queue]), 'page preserved');
 }
 const setPlayback=async active=>{
   simPlaying=active
   await page.waitForFunction(value=>document.querySelector('#stage').classList.contains('isPlaying')===value,active)
 }
 {
  const ang = () => page.evaluate(() => { const t = getComputedStyle(document.querySelector('#stage .rotor')).transform; const m = new DOMMatrixReadOnly(t === 'none' ? undefined : t); return Math.atan2(m.b, m.a) * 180 / Math.PI; });
  const dAng = (a, b) => Math.abs(((a - b + 540) % 360) - 180);
  const frames = () => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  const spin = (a) => page.waitForFunction(a0 => { const t = getComputedStyle(document.querySelector('#stage .rotor')).transform; const m = new DOMMatrixReadOnly(t === 'none' ? undefined : t); const x = Math.atan2(m.b, m.a) * 180 / Math.PI; return Math.abs(((x - a0 + 540) % 360) - 180) > 1e-3; }, a, { timeout: 2000 });
  await setPlayback(false);
  assert.ok(!(await page.$eval('#stage', el => el.classList.contains('isPlaying'))), 'default paused');
  assert.equal(await page.getAttribute('#recordView', 'aria-pressed'), 'true', 'default vinyl');
  const a0 = await ang();
  await frames();
  assert.ok(dAng(a0, await ang()) < 1e-3, 'paused holds angle');
  await setPlayback(true);
  await spin(a0);
  await setPlayback(false);
  await frames();const a2 = await ang();
  await frames();
  assert.ok(dAng(a2, await ang()) < 1e-3, 'pause holds angle');
  await setPlayback(true);
  await spin(a2);
  await page.click('#stillView');
  assert.equal(await page.getAttribute('#recordView', 'aria-pressed'), 'false', 'static cover');
  const a3 = await ang();
  await frames();
  assert.ok(dAng(a3, await ang()) < 1e-3, 'static does not rotate');
  await page.click('#recordView');
  assert.equal(await page.getAttribute('#recordView', 'aria-pressed'), 'true', 'vinyl restored');
  await spin(a3);
  await page.emulateMedia({ reducedMotion: 'reduce' }); await setPlayback(true); await frames();const a4 = await ang(); await frames(); assert.ok(dAng(a4, await ang()) < 1e-3, 'reduced motion stops');
  await page.emulateMedia({ reducedMotion: 'no-preference' });
 }
 await page.click('#sleeveView')
 assert.equal(await page.locator('#jacket #artwork').count(),1)
 const bubble=page.getByRole('button',{name:'展开评论'})
 assert.ok(await bubble.locator('svg').isVisible())
 assert.equal((await bubble.textContent()).trim(),'')
 assert.equal(notesCalls,0)
 assert.ok(await page.locator('#commentPane').isHidden())
 await bubble.press('Enter')
 await page.locator('#notes .comment').first().waitFor()
 assert.equal(notesCalls,1)
 await page.locator('#minimize').click()
 await page.locator('#now').click()
 await bubble.waitFor()
 assert.ok(await page.locator('#commentPane').isHidden())
 await page.evaluate(()=>localStorage.setItem('dsh.music.foldNotes.v1','0'))
 const beforeFold=notesCalls
 await page.reload()
 await checkEdition(2)
 await page.locator('#now').click()
 await page.locator('#stage[data-view=sleeve].folded').waitFor()
 await page.locator('.verse.on').waitFor()
 assert.equal(notesCalls,beforeFold)
 await page.getByRole('button',{name:'展开评论'}).click()
 await page.locator('#notes .comment').first().waitFor()
 {
   const vp = page.viewportSize();
   const measure = () => page.evaluate(() => {
     const b = [...document.querySelectorAll('#notes .comment')].map(n => n.getBoundingClientRect());
     return {
       cols: new Set(b.map(x => Math.round(x.left))).size,
       gap: innerWidth - Math.max(...b.map(x => x.right)),
       ovf: Math.max(...['html','#notes','.comment'].map(s=>{const e=document.querySelector(s);return e.scrollWidth-e.clientWidth})),
     };
   });
   try {
     for (const [w, h, cols] of [[3440, 1440, 3], [2560, 1440, 2], [1920, 1080, 2], [1440, 900, 1], [390, 844, 1]]) {
       await page.setViewportSize({ width: w, height: h });
       const m = await measure();
       assert.equal(await page.locator('#notes .comment').count(),12)
       assert(m.cols === cols, `${w}: 应${cols}栏`);
       assert(m.gap >= 0 && m.gap <= 100, `${w}: 右缘空白过大`);
       assert(m.ovf <= 1, `${w}: 横向溢出`);
     }
   } finally { await page.setViewportSize(vp); }
   const more=page.locator('#notes .comment').nth(1).locator('.readMore')
   await more.waitFor()
   assert.ok(await page.locator('#notes .comment').first().locator('.readMore').isHidden())
   await more.click()
   assert.equal(await more.getAttribute('aria-expanded'),'true')
   assert.ok(await more.evaluate(e=>e.previousElementSibling.scrollHeight<=e.previousElementSibling.clientHeight+1))
   await more.click()
   assert.equal(await more.getAttribute('aria-expanded'),'false')
 }
 assert.equal(notesCalls,beforeFold+1)
 await page.click('#foldNotes')
 await page.click('#foldNotes')
 assert.equal(notesCalls,beforeFold+1)
 await page.locator('#editionLabel').waitFor()
 for(const [width,height] of [[320,620],[390,844],[800,460],[1160,760]]){
   await page.setViewportSize({width,height})
   for(const id of ['stillView','sleeveView','recordView']){
     await page.click('#'+id)
     const fits=await page.evaluate(()=>{
       const a=document.querySelector('.cover').getBoundingClientRect()
       const b=document.querySelector('.artModes').getBoundingClientRect()
       const f=document.querySelector('footer').getBoundingClientRect()
       return a.top>=0&&b.bottom<=f.top&&b.right<=innerWidth&&document.body.scrollWidth<=innerWidth
     })
     assert.ok(fits,'stage '+width+' '+id)
   }
 }
 await setPlayback(false)
 await page.locator('#minimize').click()
 assert.equal(playCalls,0)
 await page.locator('#settings').click()
 await page.getByText('显示私选背景图和唱片',{exact:true}).click()
 await art.waitFor({state:'hidden'})
 assert.equal(await page.locator('main>.editionArt:visible,.illustrated').count(),0)
 assert.equal(await page.locator('section>#actions #playAll').count(),1)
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
 assert.equal(await page.locator('main>.editionArt,.illustrated').count(),0)
 assert.equal(await page.locator('section>#actions #playAll').count(),1)
 calendarDay='2026-12-27';todayEdition=498
 await page.waitForFunction(()=>document.querySelector('#episodeSwitch option[value="498"]')?.textContent.includes('今日'))
 await checkEdition(4)
 await page.getByRole('button',{name:'私选',exact:true}).click()
 await checkEdition(4)
 queueEdition=null
 await page.reload()
 await checkEdition(3)
 assert.ok(await page.locator('#queuePanel').isHidden())
 await page.locator('section').evaluate(e=>e.scrollTop=130)
 const oldTop=await page.locator('section').evaluate(e=>e.scrollTop)
 await page.click('#queue')
 await page.locator('.qTrack').first().waitFor()
 await page.click('#queueClose')
 assert.equal(await page.locator('section').evaluate(e=>e.scrollTop),oldTop)
 missingInQueue=true
 await page.click('#queue')
 await page.locator('.qTrack').first().waitFor()
 assert.ok(await page.locator('#locateQueue').isDisabled())
 missingInQueue=false
 await page.locator('#queueLayer').click({position:{x:8,y:80}})
 assert.ok(await page.locator('#queuePanel').isHidden())
 await page.click('#foldNotes')
 await page.locator('#notes .comment').first().waitFor()
 await page.click('#foldNotes')
 assert.ok(await page.locator('#stage').isHidden())
 await checkEdition(3)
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
 await page.getByRole('button',{name:'查看曲目 · 1 首'}).waitFor()
 await assertUnified()
 await page.getByRole('button',{name:'编曲'}).click()
 await page.getByText('木吉他',{exact:true}).waitFor()
 await page.getByText('本期选歌依据与反馈').click()
 await page.getByText('个人曲库与历史收藏',{exact:true}).waitFor()
 await assertUnified()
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
 await assertUnified()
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
 {
  const original = page.viewportSize();
  try {
    await page.setViewportSize({ width: 320, height: 640 });
    await page.locator('#playMode').click();
    const menu = page.locator('#modeMenu'), radios = menu.getByRole('menuitemradio');
    assert.equal(await radios.count(), 4);
    const checked = menu.locator('[role="menuitemradio"][aria-checked="true"]');
    assert.equal(await checked.count(), 1);
    const beforeMode=await checked.getAttribute('value')
    assert.ok(await checked.evaluate(el => el === document.activeElement));
    const [icon, box] = await Promise.all([page.locator('#playMode').boundingBox(), menu.boundingBox()]);
    assert.ok(icon && box && box.y + box.height <= icon.y);
    assert.ok(box.x >= 0 && box.y >= 0 && box.x + box.width <= 320 && box.y + box.height <= 640);
    await page.keyboard.press('ArrowDown');
    assert.ok(await checked.evaluate(el => el !== document.activeElement));
    await page.keyboard.press('Escape');
    assert.ok(await menu.isHidden() && await page.locator('#playMode').evaluate(el => el === document.activeElement));
    assert.equal(await checked.getAttribute('value'),beforeMode)
  } finally { if (original) await page.setViewportSize(original); }
 }
 for(const m of ['one_loop','random','sequential','loop']){
  await page.click('#playMode')
  const menu=page.locator('#modeMenu')
  if(m==='one_loop'){
   await page.keyboard.press('End')
   await page.keyboard.press('Enter')
  }else await menu.locator('button[value="'+m+'"]').click()
  await menu.waitFor({state:'hidden'})
  await page.waitForFunction(v=>document.querySelector('#playMode').value===v&&!document.querySelector('#playMode').hasAttribute('aria-busy'),m)
  assert.equal(playmode,m)
  assert.ok(await page.locator('#playMode:focus').count())
  assert.equal(await menu.locator('[aria-checked=true]').getAttribute('value'),m)
 }
 await page.click('#playMode')
 await page.locator('footer .time span').first().click()
 assert.ok(await page.locator('#modeMenu').isHidden())
 assert.equal(await page.locator('footer button').filter({hasText:'评论'}).count(),0)
 {
  testingLibrary=true
  assert.equal(await page.locator('#platform').count(),0)
  const nav=page.locator('#lists>.nav').filter({hasText:'我喜欢'})
  assert.equal(await nav.count(),1)
  await nav.click()
  await page.locator('.song .net').waitFor()
  await assertUnified()
  const songs=page.locator('#rows .song')
  const ids=()=>songs.evaluateAll(es=>es.map(e=>e.dataset.key))
  assert.deepEqual(await ids(),['qqmusic:1','netease:2','qqmusic:3'])
  assert.match(await songs.nth(1).innerText(),/Live/)
  assert.equal(await songs.nth(1).locator('.heart,.addList').count(),0)
  assert.equal(await songs.nth(0).locator('.heart').getAttribute('aria-pressed'),'true')
  assert.equal(await songs.nth(2).locator('.heart').getAttribute('aria-pressed'),'false')
  const playAndCheck=async(selector,keys,index)=>{
    const pending=page.waitForResponse(r=>r.url().endsWith('/rpc')&&r.request().postDataJSON()?.op==='play')
    await page.click(selector)
    await pending
    const call=libraryCalls.filter(x=>x.op==='play').at(-1)
    assert.deepEqual(call.keys,keys)
    assert.equal(call.index,index)
    await page.waitForFunction(()=>document.querySelector('#now strong').textContent==='岛屿的黄昏')
  }
  const keys=['qqmusic:1','qqmusic:3']
  await playAndCheck('#playAll',keys,0)
  await playAndCheck('.song[data-key="qqmusic:3"] .meta',keys,1)
  await page.click('.song[data-key="qqmusic:3"] .addList')
  assert.equal(await page.locator('#detail option[value^="netease:"]').count(),0)
  await page.click('#close')
  await playAndCheck('.findQQ',['qqmusic:1','qqmusic:2','qqmusic:3'],1)
  await page.fill('#q','曲目')
  await page.press('#q','Enter')
  await page.locator('.song .net').waitFor()
  await assertUnified()
  assert.deepEqual(await ids(),['qqmusic:1','netease:2','qqmusic:3'])
  await page.click('#recent')
  await page.locator('.song .why').filter({hasText:'播放 3 次'}).waitFor()
  await assertUnified()
  assert.deepEqual(await ids(),['qqmusic:3'])
  assert.ok(!libraryCalls.some(x=>['commit','edit','addToPlaylist'].includes(x.op)))
  testingLibrary=false
 }
 await page.click('#forYou')
 await page.waitForFunction(()=>document.querySelectorAll('.song').length===8)
 for(const [w,h] of [[1160,760],[390,760]]){
  await page.setViewportSize({width:w,height:h})
  assert(await page.evaluate(()=>document.body.scrollWidth===innerWidth))
  await page.locator('.song .addList').first().waitFor()
  assert(await page.locator('.song .addList').first().evaluate(el=>el.getBoundingClientRect().right<innerWidth))
  assert(await page.evaluate(()=>document.querySelector('#queue').getBoundingClientRect().right<=innerWidth))
  await page.screenshot({path:'.runtime/test-'+w+'.png'})
  await page.getByRole('button',{name:'私选',exact:true}).click()
  await page.locator('.curated .why').first().waitFor()
  assert(await page.evaluate(()=>document.body.scrollWidth===innerWidth))
  await page.locator('#episodeSwitch select').waitFor()
  await assertUnified()
  assert.match(await page.locator('#quality').getAttribute('title'),/音源 · QQ 音乐/)
  await page.screenshot({path:'.runtime/curated-'+w+'.png'})
  await page.locator('#now').click()
  await page.locator('#verses .verse.on').waitFor({timeout:4500})
  assert.ok(await page.locator('#commentPane').isHidden())
  await page.waitForFunction(()=>Math.abs(document.querySelector('.verse.on').getBoundingClientRect().top-document.getElementById('verses').getBoundingClientRect().top-document.getElementById('verses').clientHeight/2)<50)
  assert(await page.evaluate(()=>document.body.scrollWidth===innerWidth))
  await page.screenshot({path:'.runtime/stage-'+w+'.png'})
  await page.click('#queue')
  await page.locator('.qTrack[aria-current]').waitFor()
  await page.click('#queue')
  assert.ok(await page.locator('#stage').isVisible())
  await page.getByRole('button',{name:'展开评论'}).click()
  await page.locator('#notes .comment').first().waitFor()
  assert.equal(await page.locator('#verses').isVisible(),w>1050)
  await page.selectOption('#sortNotes','latest')
  await page.locator('#notes').getByText('latest <a>文本</a>').waitFor()
  assert.equal(await page.locator('.comment a').count(),0)
  assert.equal(await page.locator('footer #comments').count(),0)
  await page.getByRole('button',{name:'收起评论'}).click()
  assert.ok(await page.locator('#verses').isVisible())
  await page.locator('.verse').nth(7).click()
  await page.waitForFunction(()=>document.querySelector('.verse.on')?.textContent==='路灯一盏一盏亮起')
  await page.keyboard.press('Escape')
  assert(await page.locator('#stage').isHidden())
  const before=playCalls
  await page.locator('.song .meta').first().dblclick()
  await page.waitForFunction(()=>document.querySelector('.song.current')?.dataset.key==='qqmusic:0')
  assert.equal(playCalls,before+1)
  assert.ok(await page.locator('#stage').isHidden())
  await page.click('#now')
  await page.locator('#stage').waitFor()
  await page.click('#minimize')
  await page.click('#forYou')
 }
 await page.click('#queue')
 await page.locator('.qTrack').nth(38).locator('.qPlay').click()
 await page.waitForFunction(()=>document.querySelectorAll('.qTrack')[38].getAttribute('aria-current')==='true')
 await page.click('#queueClose')
 assert.notEqual(await page.locator('#title').innerText(),'播放队列')
 // An automatic transition belongs to the playing list, even for identical recordings.
 await page.setViewportSize({width:1160,height:690})
 longLists=true
 const scroller=page.locator('section')
 const openList=async name=>{
   await page.locator('#lists .nav').filter({hasText:name}).first().click()
   await page.waitForFunction(name=>document.querySelector('#title').textContent===name&&document.querySelectorAll('#rows .song').length===70,name)
 }
 const transition=async i=>{
   fixtureKey='qqmusic:'+i
   await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')))
   await page.waitForFunction(key=>document.querySelector('#rows .song.current')?.dataset.key===key,fixtureKey)
 }
 const fullyVisible=()=>page.waitForFunction(()=>{
   const row=document.querySelector('#rows .song.current')
   if(!row)return false
   const a=row.closest('section').getBoundingClientRect(),b=row.getBoundingClientRect()
   return b.top>=a.top&&b.bottom<=a.bottom
 })
 // Two different editions also share every track in this fixture.
 await page.emulateMedia({reducedMotion:'reduce'})
 await page.setViewportSize({width:390,height:650})
 await page.selectOption('#episodeSwitch select','499')
 await checkEdition(2)
 await page.locator('#rows .song .meta').first().dblclick()
 await page.waitForFunction(()=>document.querySelector('#now strong').textContent==='岛屿的黄昏'&&document.querySelector('#rows .song.current')?.dataset.key==='qqmusic:0')
 await transition(7)
 await fullyVisible()
 await page.selectOption('#episodeSwitch select','498')
 await checkEdition(3)
 await scroller.evaluate(el=>{el.scrollTop=0})
 await transition(6)
 assert.equal(await scroller.evaluate(el=>el.scrollTop),0)
 assert.equal(await page.locator('#episodeSwitch select').inputValue(),'498')
 await page.setViewportSize({width:1160,height:690})
 await page.emulateMedia({reducedMotion:'no-preference'})
 await openList('自驾出行')
 const play0=playCalls
 await page.locator('#rows .song[data-key="qqmusic:1"] .meta').dblclick()
 await page.waitForFunction(()=>document.querySelector('#now strong').textContent==='岛屿的黄昏')
 assert.equal(playCalls,play0+1)
 assert.ok(await page.locator('#stage').isHidden())
 fixtureKey='qqmusic:84'
 await page.waitForFunction(()=>document.querySelector('#rows .song.current[data-key="qqmusic:84"]'))
 await fullyVisible()
 assert.equal(await page.locator('#rows .song').count(),100)
 await page.emulateMedia({reducedMotion:'reduce'})
 const top=()=>scroller.evaluate(el=>el.scrollTop)
 await scroller.evaluate(el=>{el.scrollTop+=el.querySelector('.current').getBoundingClientRect().top-el.getBoundingClientRect().top-100})
 const stableTop=await top()
 await transition(85)
 await fullyVisible()
 assert.equal(await top(),stableTop)
 await openList('2025')
 await scroller.evaluate(el=>{el.scrollTop=300})
 await page.click('#queue')
 await page.locator('#queueList [aria-current=true]').waitFor()
 await transition(0)
 await page.click('#queueClose')
 assert.equal(await top(),300)
 assert.equal(await page.locator('#title').textContent(),'2025')
 assert.equal(await page.locator('#rows .song').count(),70)
 await openList('自驾出行')
 await transition(65)
 await fullyVisible()
 await page.click('#now')
 await page.locator('#stage').waitFor()
 await transition(1)
 await page.click('#minimize')
 await fullyVisible()
 assert.equal(playCalls,play0+1)
 assert.deepEqual(errors,[])
 console.log('ui smoke passed: desktop, mobile, fixture screenshots. no playback or writes')
}finally{
 if(browser)await browser.close()
 server.close()
 bridge.close()
}
