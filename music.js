import {palette,artworkColor} from './tone.js'
'use strict'
const $=id=>document.getElementById(id),names={qqmusic:'QQ 音乐',netease:'网易云历史'},modes={personal:'私选',daily:'每日',focus:'专注',memory:'回听',new:'发现'}
const node=(tag,text,cls='')=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;e.className=cls;return e}
const btn=(text,fn,cls='')=>{const e=node('button',text,cls);e.onclick=run(fn);return e}
const fmt=n=>Math.floor(n/60)+':'+String(Math.floor(n%60)).padStart(2,'0')
const clear=e=>e.replaceChildren()
let activeEdition,manualEdition=false
const isKnown=stamp=>stamp&&state.series?.some(ep=>ep.created===stamp)
function defaultEdition(){
  if(state.queueActive&&isKnown(state.queueEdition))return state.queueEdition
  return state.todayEdition||state.edition?.created
}
function dateHint(ep){
  const date=ep.planned?.slice(5).replace('-','/')||''
  return ep.created===state.todayEdition?'今日':date
}
let state={lists:[],providers:{}},rows=[],limit=70,view='home',mode='daily',current='',queue=[],playing='',version=-1,toastTimer,serial=0,agentStamp,dialogType='',tick,refreshing=false
// Only adapt app-generated copy. Leave metadata, user names, lyrics and comments intact.
function libraryText(text){
  return String(text??'')
    .replace(/QQ\s*(?:音乐)?\s*(?:与|和|、)\s*网易云(?:音乐)?(?:本机)?(?:历史)?/g,'个人曲库与历史收藏')
    .replace(/网易云(?:音乐)?(?:本机)?(?:历史)?(?:收藏)?/g,'历史收藏')
    .replace(/QQ\s*(?:音乐)?\s*(?=红心|喜欢|我喜欢|收藏|歌单|自建|账号|曲库|曲目|同步|未|已|没有|返回|版本|登录|不|校验|日推)/g,'')
    .replace(/QQ\s*音乐/g,'音乐服务')
    .replace(/\bQQ\b/g,'音乐服务')
}
function error(msg){
  if(!$('dialog').open||!['account','signout'].includes(dialogType))msg=libraryText(msg)
  if($('dialog').open){
    let e=$('detail').querySelector('.alert')
    if(!e){e=node('p',null,'alert');$('detail').prepend(e)}
    e.textContent=msg;e.scrollIntoView({block:'nearest'});return
  }
  $('toast').textContent=msg;$('toast').hidden=false;clearTimeout(toastTimer)
  toastTimer=setTimeout(()=>$('toast').hidden=true,5000)
}
function run(fn){return async function(e){try{await fn(e)}catch(err){error(err.message)}}}
async function rpc(op,args={}){
  const res=await fetch('/music/rpc',{method:'POST',headers:{'Content-Type':'application/json','X-Personal-Music':'1'},body:JSON.stringify({op,...args})})
  const result=await res.json()
  if(!result.ok)throw Error(result.error||'本机音乐引擎暂时不可用')
  return result.data
}
function dialog(title,type){
  $('dialog').querySelector('h2').textContent=title;dialogType=type
  clear($('detail'));if(!$('dialog').open)$('dialog').showModal()
  return $('detail')
}
function close(){ $('dialog').close() }
const appearanceKey='dsh.music.appearance.v1'
const darkMode=matchMedia('(prefers-color-scheme: dark)')
const defaults={mode:'auto',accent:'#087657',dense:false,art:true,follow:true}
let autoColor='',artTimer
const sceneColors={rain:'#537e99',road:'#bb6b36',dawn:'#c95e78',forest:'#168067',club:'#864db6',sea:'#0085aa',ink:'#596176',city:'#475fd1'}
function arrangeSleeve(){
  const intro=document.querySelector('.intro')
  const show=appearance.art&&!!intro.querySelector('.coverZoom')
  if(show===intro.classList.contains('illustrated'))return
  intro.classList.toggle('illustrated',show)
  if(show){
    intro.append($('actions'))
    $('toolbar').append($('status'))
    $('playAll').after($('voteEdition'))
  }else{
    $('toolbar').after($('actions'))
    $('actions').append($('status'))
    if($('voteEdition'))$('title').after($('voteEdition'))
  }
}
function coverViewer(img,title){
  const large=node('canvas',null,'coverLarge')
  large.width=img.width;large.height=img.height
  large.getContext('2d').drawImage(img,0,0)
  large.setAttribute('role','img')
  large.setAttribute('aria-label',title+' · 私选封面')
  dialog(title,'cover').append(large)
}
async function sleeve(edition,n){
  const key=edition.scene||Object.keys(sceneColors)[edition.created%8]
  autoColor=sceneColors[key]||appearance.accent
  repaint()
  try{
    const art=await rpc('artRead',{edition:edition.created})
    if(n!==serial)return
    if(art.pending){artTimer=setTimeout(()=>sleeve(edition,n),12000);return}
    if(!art.image)return
    // Decode local bytes without allowing inline image URLs in the page policy.
    const bytesIn=Uint8Array.from(atob(art.image),c=>c.charCodeAt(0))
    const bitmap=await createImageBitmap(new Blob([bytesIn]))
    const img=node('canvas',null,'coverPrint')
    try{
      if(n!==serial)return
      img.width=bitmap.width;img.height=bitmap.height
      img.getContext('2d').drawImage(bitmap,0,0)
    }finally{bitmap.close()}
    img.setAttribute('aria-hidden','true')
    const zoom=btn('',()=>coverViewer(img,edition.title),'coverZoom')
    zoom.title='放大查看封面'
    zoom.setAttribute('aria-label',zoom.title)
    zoom.append(img)
    document.querySelector('.intro').prepend(zoom)
    // Only the backdrop is downsampled. Keep the full composition on the sleeve.
    const canvas=node('canvas',null,'editionArt')
    canvas.setAttribute('aria-hidden','true')
    const size=40
    canvas.width=canvas.height=size
    const ctx=canvas.getContext('2d')
    ctx.drawImage(img,0,0,size,size)
    document.querySelector('main').prepend(canvas)
    autoColor=artworkColor(ctx.getImageData(0,0,size,size).data,size,size)||'#787878'
    repaint()
  }catch{} // A missing image must never prevent music browsing.
}
let appearance={...defaults}
try{
  const saved=JSON.parse(localStorage.getItem(appearanceKey))
  if(saved&&['auto','light','dark'].includes(saved.mode)&&/^#[0-9a-f]{6}$/i.test(saved.accent))
    appearance={mode:saved.mode,accent:saved.accent,dense:saved.dense===true,art:saved.art!==false,follow:saved.follow!==false}
}catch{}
function repaint(){
  const dark=appearance.mode==='dark'||(appearance.mode==='auto'&&darkMode.matches)
  const root=document.documentElement
  root.style.colorScheme=dark?'dark':'light'
  for(const [key,color] of Object.entries(palette(appearance.follow&&autoColor||appearance.accent,dark)))root.style.setProperty('--'+key,color)
  root.classList.toggle('dense',appearance.dense)
  root.classList.toggle('noDisc',!appearance.art)
  arrangeSleeve()
  if(!$('stage').hidden)paintStageScene()
}
function changeLook(delta){
  Object.assign(appearance,delta)
  repaint()
  try{localStorage.setItem(appearanceKey,JSON.stringify(appearance))}catch{error('当前浏览器不允许保存外观设置')}
}
darkMode.addEventListener('change',repaint)
repaint()
$('settings').onclick=run(async()=>{
  const d=dialog('外观与私选','settings')
  const modes=node('div',null,'appearanceRow'),colors=node('div',null,'appearanceRow')
  const custom=node('input');custom.type='color';custom.setAttribute('aria-label','自定义主题色')
  const dense=node('input'),art=node('input'),follow=node('input')
  function update(delta){
    changeLook(delta)
    for(const b of modes.children)b.setAttribute('aria-pressed',String(b.dataset.mode===appearance.mode))
    for(const b of colors.querySelectorAll('button'))b.setAttribute('aria-pressed',String(!(appearance.follow&&autoColor)&&b.dataset.accent===appearance.accent))
    custom.value=appearance.follow&&autoColor||appearance.accent;dense.checked=appearance.dense;art.checked=appearance.art;follow.checked=appearance.follow
  }
  for(const [mode,name] of [['auto','跟随系统'],['light','浅色'],['dark','深色']]){
    const b=btn(name,()=>update({mode}));b.dataset.mode=mode;modes.append(b)
  }
  for(const [accent,name] of [['#087657','松绿'],['#235cad','海蓝'],['#8654b3','暮紫'],['#bc415f','玫瑰'],['#bd5a18','焦糖'],['#676767','石墨']]){
    const b=btn('',()=>update({accent,follow:false}),'swatch')
    b.title=name;b.setAttribute('aria-label',name);b.style.backgroundColor=accent;b.dataset.accent=accent;colors.append(b)
  }
  custom.oninput=()=>update({accent:custom.value,follow:false});colors.append(custom)
  d.append(modes,node('p','手动选色会关闭封面配色'),colors)
  for(const [input,prop,name] of [[follow,'follow','主题色跟随私选封面'],[dense,'dense','紧凑歌曲列表'],[art,'art','显示私选背景图和唱片']]){
    input.type='checkbox';input.onchange=()=>update({[prop]:input.checked})
    const label=node('label',null,'lookOption');label.append(input,document.createTextNode(name));d.append(label)
  }
  d.append(btn('恢复默认外观',()=>update(defaults),'resetTheme'))
  update({})
  const libraryBox=node('div',null,'schedulePanel')
  const destination=node('select')
  destination.setAttribute('aria-label','默认加入歌单')
  destination.append(new Option('每次手动选择',''),new Option('以当年命名的歌单','current-year'))
  for(const target of writableLists())destination.append(new Option(target.name,target.key))
  destination.value=savedPlaylist()
  if(destination.selectedIndex<0)destination.value=''
  destination.onchange=run(()=>localStorage.setItem('dsh.music.playlist.v1',destination.value))
  libraryBox.append(node('strong','默认加入歌单'),node('p','只预选目标，确认后才会写入。'),destination)
  d.append(libraryBox)
  const cover=node('div',null,'schedulePanel')
  d.append(cover)
  function imageSetting(data){
    clear(cover);cover.append(node('strong','生成私选封面'))
    if(!data.host){cover.append(node('p','未配置生图服务，仍可按每期主题自动配色。'));return}
    cover.append(node('p','每周新私选最多生成 5 张，可能计费。只向 '+data.host+' 发送预设画面描述，不附曲名、歌词或历史。'))
    if(data.failed)cover.append(node('p','最近一次封面生成失败，已保留主题配色。'))
    const toggle=btn(data.enabled?'停用自动生图':'启用自动生图',async()=>{
      if(!data.enabled&&!confirm('确定使用 '+data.host+' 为今后发布的私选生成封面？'))return
      toggle.disabled=true
      try{imageSetting(await rpc('artEnable',{enabled:!data.enabled}))}finally{toggle.disabled=false}
    })
    toggle.disabled=!state.providers.qqmusic?.connected
    cover.append(toggle)
  }
  rpc('artStatus').then(imageSetting).catch(()=>{cover.textContent='暂时无法获取生图设置'})
  const area=node('div',null,'schedulePanel')
  d.append(area)
  async function displayPlan(data){
    clear(area)
    area.append(node('strong','DSH 自动私选'))
    if(!data.available){area.append(node('p','当前 DSH 未提供定时任务或工具服务。你仍可使用本地推荐。'));return}
    area.append(node('p','每周五 18:00（北京时间），生成 5 期，每期约 30 首，混合多种风格。使用 DSH 默认会话模型和额度，偏好摘要、点赞主题和候选曲目将进入该模型的会话。仅写本地私选。'))
    const toggle=btn(data.enabled?'暂停每周私选':'启用每周私选',async()=>{
      if(!data.enabled&&!window.confirm('确认使用当前账号的偏好和曲目资料创建 DSH 模型任务？若另有推荐计划，请避免重复启用。'))return
      toggle.disabled=true
      try{await displayPlan(await rpc('weeklySetting',{enabled:!data.enabled}))}
      finally{toggle.disabled=false}
    },data.enabled?'':'solid')
    if(data.enabled&&data.legacy)area.append(node('small','已有旧版任务，关闭再开启即可更新选曲规则。'))
    if(!data.enabled&&!state.providers.qqmusic?.connected){toggle.disabled=true;area.append(node('p','先连接音乐账号。'))}
    area.append(toggle)
    if(data.enabled&&data.next)area.append(node('p','下次运行 · '+new Date(data.next).toLocaleString('zh-CN')))
  }
  try{await displayPlan(await rpc('weeklyStatus'))}catch{area.textContent='暂时无法读取 DSH 任务状态'}
})
function connection(){
  const d=dialog('音乐账号','account')
  d.append(node('p','仅在本机使用 FeelUOwn 原生授权窗口。登录完成后自动读取歌单，每 30 分钟刷新。'))
  for(const [s,n] of Object.entries(names)){
    const p=state.providers[s]||{},line=node('div',null,'line'),info=node('div')
    if(s==='netease'){
      const count=state.lists.filter(x=>x.source===s).length
      info.append(node('strong',n),node('small','本机只读 · '+count+' 张歌单 · 不再同步'))
      line.append(info)
      if(count)info.append(node('small','已并入我的音乐，红心和歌单只写 QQ'))
      d.append(line);continue
    }
    info.append(node('strong',n),node('small',p.error||p.progress||(p.connected?'已连接 · '+state.lists.filter(x=>x.source===s).length+' 张歌单':'未连接')))
    line.append(info,btn(p.connected?'刷新歌单':'连接账号',async()=>{
      if(p.connected){await rpc('sync',{source:s});close();return}
      await rpc('login',{source:s});close();error('请在电脑上的 FeelUOwn 登录窗口完成授权')
    }))
    if(p.connected||p.error)line.append(btn('退出账号',()=>signout(s),'warn'))
    d.append(line)
    if(p.errors)d.append(node('p',p.errors+' 张歌单未完整读取，已暂停写入。','warn'))
  }
  d.append(node('p','默认使用最高可用音质，禁止跨平台替播。账号权益和歌曲可用性由各平台决定。'))
}
function signout(s){
  const d=dialog('退出'+names[s]+'？','signout')
  d.append(node('p','仅清除这个平台在本机 FeelUOwn 独立配置里的登录状态。不会改动云端歌单。播放器会短暂重启。'))
  d.append(node('p','历史偏好和曲库快照按账号隔离存放，同一账号重新登录后仍可使用。'))
  const ok=btn('确认退出',async()=>{
    ok.disabled=true
    try{
      await rpc('logout',{source:s,confirm:s})
      close();rows=[];queue=[];queueSource=null;current='';state.lists=[];clear($('rows'));clear($('lists'))
      $('q').value='';clearTimeout(tick);error('本机已退出，正在重新连接播放器')
      setTimeout(()=>location.reload(),2100)
    }catch(e){ok.disabled=false;throw e}
  },'solid')
  d.append(btn('取消',connection),ok)
}
function navigation(){
  clear($('lists'))
  $('forYou').classList.toggle('active',view==='home')
  const data=libraryGroups()
  $('recent').classList.toggle('active',view==='recent')
  if(state.series?.length){
    const group=node('div',null,'seriesNav')
    group.append(node('h3','私选歌单'))
    for(const ep of state.series.slice(0,5)){
      const selected=view==='home'&&mode==='personal'&&ep.created===activeEdition
      const b=btn('',()=>mix('personal',null,ep.created),'nav'+(selected?' active':''))
      b.title=[ep.title,ep.planned,ep.count&&ep.count+' 首'].filter(Boolean).join(' · ')
      b.append(node('span',ep.title),node('small',dateHint(ep)||ep.count||'',ep.created===state.todayEdition?'today':''))
      group.append(b)
    }
    if(state.series.length>5)group.append(btn('全部私选',allEditions,'nav'))
    $('lists').append(group)
  }
  for(const [title,items] of [['我喜欢',data.filter(x=>x.kind==='likes')],['自建歌单',data.filter(x=>x.kind==='own')],['收藏',data.filter(x=>x.kind==='fav')]]){
    if(!items.length)continue
    if(title!=='我喜欢')$('lists').append(node('h3',title))
    for(const x of items){
      const badge=x.history?'合并':x.source==='netease'?'历史':x.complete?x.count:'待刷新'
      const b=btn('',()=>openList(x.key),'nav'+(view==='list'&&current===x.key?' active':''))
      b.append(node('span',x.kind==='likes'?'我喜欢':x.name),node('small',badge));b.title=x.name+(x.history?' · 含网易云历史':x.source==='netease'?' · 网易云历史':'')
      $('lists').append(b)
    }
  }
}
function start(title,desc,kind){
  $('matchHistory').hidden=true
  document.querySelector('.intro .coverZoom')?.remove()
  document.querySelector('main>.editionArt')?.remove()
  clearTimeout(artTimer);autoColor='';repaint()
  document.getElementById('episodeSwitch')?.remove()
  document.getElementById('voteEdition')?.remove()
  rows=[];clear($('rows'));$('playAll').disabled=true;$('more').hidden=true
  $('title').textContent=title;$('desc').textContent=desc;$('kicker').textContent=kind
  $('forYou').classList.toggle('active',view==='home')
  $('shuffle').hidden=view!=='home'||mode==='personal';clear($('modes'))
  if(view==='home')for(const [k,v] of Object.entries(modes)){
    if(k==='personal'&&!state.edition?.title)continue
    const b=btn(v,()=>mix(k),mode===k?'active':'')
    if(k==='personal')b.title='Agent 私选 · '+(state.series?.find(x=>x.created===defaultEdition())?.title||state.edition.title)
    $('modes').append(b)
  }
  if(view==='search')for(const [k,v] of [['local','我的曲库'],['search','在线搜索']])$('modes').append(btn(v,()=>search(k),mode===k?'active':''))
  document.querySelector('section').scrollTop=0;navigation()
}
function show(data){
  rows=data;limit=70
  refreshPlayActions()
  render()
}
function allEditions(){
  const d=dialog('全部私选','series')
  for(const ep of state.series){
    const label=ep.planned?ep.planned+' · 第 '+ep.number+' 期':ep.week?ep.week+' · 第 '+ep.number+' 期':new Date(ep.created*1000).toLocaleDateString()
    d.append(btn(label+' · '+ep.title+(ep.count?' · '+ep.count+' 首':''),()=>{close();return mix('personal',null,ep.created)},'episode'))
  }
}
function likeIcon(){
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg')
  icon.setAttribute('viewBox','0 0 24 24')
  icon.setAttribute('aria-hidden','true')
  const shape=document.createElementNS(icon.namespaceURI,'path')
  shape.setAttribute('d','M7 10v11H3V10h4Zm0 0c3-2 5-5 5-8 2 0 3 1 3 3l-1 4h5a2 2 0 0 1 2 2l-2 8a2 2 0 0 1-2 2H7')
  icon.append(shape)
  return icon
}
function voteButton(edition){
  const b=btn('',async()=>{
    if(b.disabled)return
    b.disabled=true
    try{
      const result=await rpc('voteEdition',{edition:edition.created,liked:!edition.upvoted})
      edition.upvoted=result.upvoted
      if(b.isConnected)paint()
    }finally{b.disabled=false}
  },'voteEdition')
  b.id='voteEdition'
  const icon=likeIcon()
  function paint(){
    b.setAttribute('aria-pressed',String(!!edition.upvoted))
    b.title=edition.upvoted?'取消这期的赞':'让以后的私选参考这期的风格和编排'
    b.replaceChildren(icon,document.createTextNode(edition.upvoted?'已赞':'赞这期'))
  }
  paint()
  $('title').after(b)
}
function editionSwitcher(stamp){
  const group=node('div',null,'episodeSwitch')
  group.id='episodeSwitch'
  const series=state.series
  const select=node('select')
  select.setAttribute('aria-label','切换私选歌单')
  for(const ep of series){
    const prefix=ep.planned?dateHint(ep)+' · ':''
    const option=new Option(prefix+ep.title+(ep.count?' · '+ep.count+' 首':''),String(ep.created))
    select.append(option)
  }
  select.value=String(stamp)
  const n=select.selectedIndex
  select.onchange=run(()=>mix('personal',null,Number(select.value)))
  const step=delta=>mix('personal',null,series[(n+delta+series.length)%series.length].created)
  const prev=btn('‹',()=>step(-1)),next=btn('›',()=>step(1))
  prev.setAttribute('aria-label','上一张私选')
  next.setAttribute('aria-label','下一张私选')
  group.append(prev,select,next)
  $('playAll').after(group)
}
async function mix(m=state.edition?.title?'personal':'daily',seed,stamp,refresh=false){
  const n=++serial;view='home';mode=m;current=''
  if(m==='personal'&&state.edition?.title){
    if(!refresh)manualEdition=!!stamp
    stamp=stamp||defaultEdition()
    const requested=state.series?.find(x=>x.created===stamp)
    start(requested?.title||state.edition.title,requested?'正在切换歌单…':libraryText(state.edition.summary),'AGENT · 私选')
    const edition=await rpc('mix',{mode:m,source:'qqmusic',edition:stamp,full:true})
    const data=edition.tracks
    if(n!==serial)return
    activeEdition=edition.created
    const fresh=data.filter(x=>x.bucket==='fresh').length
    const seconds=Math.round(data.reduce((n,t)=>n+t.duration,0))
    $('title').textContent=edition.title
    if(edition.created){voteButton(edition);sleeve(edition,n)}
    $('desc').textContent=libraryText(edition.summary)
    const date=requested?.planned
    const when=date?(stamp===state.todayEdition?(date===state.calendarDay?'今日私选':'今日回听'):'私选')+' · '+date.slice(5).replace('-','/'):'私选'
    $('kicker').textContent=when+' · 新 '+fresh+' / 回听 '+(data.length-fresh)+' · '+fmt(seconds)
    if(state.series?.length>1)editionSwitcher(edition.created)
    navigation()
    $('desc').append(btn('我的听歌画像',()=>openPortrait(edition),'profileLink'))
    show(data);return
  }
  start(({daily:'今日推荐',focus:'专注时刻',memory:'那些年',new:'发现新歌'})[m]||m+' 年精选',
    ({daily:'正在按你的口味挑选新发现和红心…',focus:'优先选择带器乐、钢琴或原声标记的曲目。',memory:'重温你历年收藏过的歌。',new:'排除已知曲库和本机听过的歌，无法覆盖所有设备的播放历史。'})[m]||'从这一年的歌单里挑选。','PERSONAL RADIO')
  const data=await rpc('mix',{mode:m,source:'qqmusic',seed})
  if(n!==serial)return
  if(m==='daily'){
    const fresh=data.filter(x=>x.bucket==='fresh').length,liked=data.filter(x=>x.liked).length
    $('desc').textContent=fresh?fresh+' 首新发现 · '+liked+' 首红心回听。新发现已排除已知曲库和本机收听记录。':liked?'暂时没有新的候选，先回听 '+liked+' 首红心。':'连接音乐账号后，根据红心和听歌记录推荐。'
  }
  show(data)
}
// Keep provider records separate from the presentation. Write targets always
// come from the original QQ inventory, never from these grouped entries.
const isQQ=t=>t?.source==='qqmusic'&&t.key?.startsWith('qqmusic:')
function libraryGroups(){
  const qq=state.lists.filter(isQQ).map(x=>({...x}))
  const archive=state.lists.filter(x=>x.source==='netease')
  const label=x=>x.kind==='likes'?'likes':'name:'+x.name.normalize('NFKC').trim().toLowerCase()
  const others=[]
  for(const h of archive){
    const hits=qq.filter(t=>label(t)===label(h))
    if(hits.length===1&&archive.filter(t=>label(t)===label(h)).length===1)hits[0].history=h
    else others.push(h)
  }
  return qq.concat(others)
}
function combine(primary,history){
  const result=[],seen=new Set()
  for(const t of [...primary,...history]){
    if(seen.has(t.key))continue
    seen.add(t.key)
    result.push(t)
  }
  return result
}
async function openList(key){
  const x=libraryGroups().find(t=>t.key===key||t.history?.key===key)
  if(!x)return mix()
  const n=++serial;view='list';current=x.key
  const hint=x.history?'含历史收藏':isQQ(x)?'我的歌单':'网易云历史 · 只读'
  start(x.name,hint+' · 正在读取…','MY LIBRARY')
  const parts=await Promise.all([x,x.history].filter(Boolean).map(t=>rpc('list',{key:t.key,unified:true})))
  if(n!==serial)return
  const data=combine(parts[0],parts[1]||[])
  $('desc').textContent=hint+' · '+data.length+' 首'+(isQQ(x)&&!x.complete?' · 歌单未读全，暂不可写':'')
  show(data)
}
async function recent(){
  const n=++serial;view='recent';current=''
  start('最近播放','保存在本机 · 按最近播放时间排列','LISTENING HISTORY')
  const data=await rpc('local',{source:'qqmusic',recent:true})
  if(n===serial)show(data)
}
async function search(op){
  const q=$('q').value.trim()
  if(!q)return mix()
  const n=++serial;view='search';mode=op;current=''
  start(q,op==='local'?'搜索我的曲库和历史收藏':'在曲库之外查找新歌','SEARCH')
  $('rows').append(node('p','正在搜索…'))
  const [qq,history]=await Promise.all([
    rpc(op,{q,source:'qqmusic'}),
    op==='local'&&state.lists.some(x=>x.source==='netease')?rpc('local',{q,source:'netease',unified:true}):[]
  ])
  if(n===serial)show(combine(qq,history))
}
function refreshPlayActions(){
  const playable=rows.filter(isQQ).length,missing=rows.length-playable
  $('playAll').disabled=!playable
  $('playAll').textContent=missing?'▶　播放已匹配 '+playable+' 首':'▶　播放全部'
  const b=$('matchHistory')
  b.hidden=!missing
  const remaining=rows.filter(x=>!isQQ(x)&&!x.checked).length
  b.disabled=!remaining
  b.textContent=remaining?'匹配音源 · '+Math.min(20,remaining)+' 首':'未匹配 '+missing+' 首'
  b.title='按曲名和歌手查找可播放的版本，每次最多 20 首。仅匹配同一录音，不修改歌单。'
}
async function resolveHistory(track,autoplay=false){
  const n=serial
  const t=await rpc('search',{source:'qqmusic',historyKey:track.key})
  if(n!==serial||!rows.includes(track))return
  if(!isQQ(t)){
    track.checked=true
    if(autoplay)error('未找到唯一对应的录音，已保留历史记录')
    return
  }
  return t
}
let matchingHistory=false
async function matchHistory(one){
  if(matchingHistory)return
  const n=serial,b=$('matchHistory')
  const pending=one?[one]:rows.filter(x=>!isQQ(x)&&!x.checked).slice(0,20)
  const found=new Map()
  matchingHistory=true;b.disabled=true
  try{
    for(const [i,t] of pending.entries()){
      if(n!==serial)return
      b.textContent='匹配中 '+(i+1)+' / '+pending.length
      const linked=await resolveHistory(t,!!one)
      if(linked)found.set(t.key,linked)
      if(!one&&i+1<pending.length)await new Promise(r=>setTimeout(r,400))
    }
  }finally{
    matchingHistory=false
    if(n===serial){
      const existing=new Set(rows.filter(isQQ).map(t=>t.key))
      const keep=rows.filter(t=>!existing.has(found.get(t.key)?.key))
      rows=combine(keep.map(t=>found.get(t.key)||t),[])
      render();refreshPlayActions()
    }
  }
  if(one&&n===serial&&found.has(one.key))await play(rows.findIndex(t=>t.key===found.get(one.key).key))
}
$('matchHistory').onclick=run(()=>matchHistory())
$('recent').onclick=run(recent)
function render(append=false){
  const list=$('rows')
  if(!append)clear(list)
  if(!rows.length){
    const loading=Object.values(state.providers).some(x=>x.progress)
    list.append(node('p',loading?'正在同步曲库，完成后将自动显示。':!state.lists.length?'连接音乐账号后，这里会显示你的推荐。':view==='recent'?'播放几秒后，歌曲会出现在这里。':'没有匹配的歌曲。','empty'))
    if(!loading&&!state.lists.length)list.append(btn('连接账号',connection,'solid'))
  }
  const startAt=append?list.childElementCount:0
  rows.slice(startAt,limit).forEach((x,offset)=>{
    const i=startAt+offset
    const item=node('div',null,'song');item.dataset.key=x.key
    if(!isQQ(x)){
      item.classList.add('unmatched')
      const meta=btn('',e=>{if(e.detail<=1)return matchHistory(x)},'meta')
      meta.append(node('strong',x.title),node('small',x.artist||'未知歌手'))
      const find=btn(x.checked?'未匹配 · 重试':'查找音源',()=>matchHistory(x),'findQQ')
      find.title='按曲名和歌手查找音源，唯一匹配时播放'
      item.append(node('span',String(i+1).padStart(2,'0'),'num'),meta,node('span',x.album,'sub'),node('span','未匹配','src net'),node('small',fmt(x.duration),'len'),find)
      list.append(item);return
    }
    const pick=e=>{if(e.detail<=1)return play(i)}
    const meta=btn('',pick,'meta')
    item.ondblclick=run(e=>{
      if(!e.target.closest('button'))return play(i)
    })
    meta.append(node('strong',x.title),node('small',x.artist||'未知歌手'))
    item.classList.add('qqSong')
    if(view==='recent')meta.append(node('span',new Date(x.listenedAt*1000).toLocaleString()+(x.plays?' · 播放 '+x.plays+' 次':''),'why'))
    const addList=btn('＋ 歌单',()=>choosePlaylist(x),'addList')
    addList.title='加入歌单 · '+x.title
    addList.setAttribute('aria-label',addList.title)
    const heart=btn('',()=>askHeart(x),'heart')
    const more=btn('•••',()=>edit(x));more.title='维护歌单和推荐偏好'
    const number=btn(String(i+1).padStart(2,'0'),pick,'num')
    number.setAttribute('aria-label','播放 '+x.title)
    const label=node('span',libraryText(x.reason)||x.album,'sub');label.title=label.textContent
    if(view==='home'&&mode==='personal'){
      item.classList.add('curated')
      meta.append(node('span',libraryText(x.reason),'why'))
      label.textContent=x.album||''
    }
    item.append(number,meta,label,node('span',x.bucket==='fresh'?'新发现':x.bucket==='heart'?'回听':'','src'),node('small',fmt(x.duration),'len'),addList,heart,more)
    list.append(item)
  })
  $('more').hidden=rows.length<=limit
  paintHearts()
  if(pendingKey||playing)markPlaying(pendingKey||playing)
}
let playIntent=0,waitingTrack=null,stageWaiting=false
function setTrackMarker(item,current){
  const number=item.querySelector('.num')
  if(current){
    item.setAttribute('aria-current','true')
    number.dataset.index=number.textContent
    const bars=node('span',null,'trackMeter')
    bars.setAttribute('aria-hidden','true')
    bars.append(node('i'),node('i'),node('i'))
    number.replaceChildren(bars)
  }else{
    item.removeAttribute('aria-current')
    number.textContent=number.dataset.index
    delete number.dataset.index
  }
}
function markPlaying(key){
  if(queueVisible())markQueue(key)
  for(const item of $('rows').querySelectorAll('.qqSong')){
    const current=item.dataset.key===key
    if(current===item.classList.contains('current'))continue
    item.classList.toggle('current',current)
    setTrackMarker(item,current)
  }
}
function waitingStatus(t){
  const now=$('now')
  now.disabled=false;$('foldNotes').disabled=false
  now.replaceChildren(node('strong',t.title),node('small',[t.artist,'正在准备播放…'].filter(Boolean).join(' · ')))
  $('pos').textContent='0:00';$('dur').textContent=fmt(t.duration||0)
  $('seek').value=0;$('seek').disabled=true;$('quality').textContent='无损优先'
  document.body.dataset.playback='waiting'
  markPlaying(t.key)
}
// Two playlists can contain the same recording, even in the same order.
// Only the list that started the queue follows it. Ad hoc results are scoped
// to the actual result set, not just the name of the search or radio mode.
let queueSource=null,followOnReturn=false
function listSource(){
  if(view==='list')return 'list:'+current
  if(view==='home'&&mode==='personal')return 'edition:'+activeEdition
  return rows
}
function revealTrack(container,row){
  if(!row||!container.clientHeight)return
  const bounds=container.getBoundingClientRect(),rect=row.getBoundingClientRect()
  const delta=rect.top-bounds.top-container.clientTop
  if(delta>=-1&&delta+rect.height<=container.clientHeight+1)return
  const top=container.scrollTop+delta-Math.max(0,(container.clientHeight-rect.height)/2)
  container.scrollTo({top,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
}
function followTrack(){
  followOnReturn=false
  if(!playing||pendingKey)return
  if(queueVisible())revealTrack($('queueList'),$('queueList').querySelector('[aria-current]'))
  if(queueSource!==listSource())return
  if(expanded()){followOnReturn=true;return}
  const index=rows.findIndex(x=>x.key===playing)
  if(index<0)return
  if(index>=limit){
    limit=Math.min(rows.length,index+30)
    render(true)
  }
  revealTrack($('rows').closest('section'),$('rows').children[index])
}
async function play(i,fromQueue=false){
  const sourceRows=fromQueue?queue:rows
  const target=sourceRows[i]
  const set=sourceRows.filter(isQQ).slice(0,3000)
  i=set.indexOf(target)
  const t=set[i]
  if(!t)throw Error('请缩小播放列表')
  if(pendingKey===t.key)return
  const source=fromQueue?queueSource:listSource()
  const intent=++playIntent
  pendingKey=t.key;pendingAt=performance.now();waitingTrack=t
  waitingStatus(t)
  try{
    const edition=fromQueue?state.queueEdition:view==='home'&&mode==='personal'?activeEdition:null
    await rpc('play',{keys:set.map(x=>x.key),index:i,edition})
    if(intent!==playIntent)return
    state.queueActive=true;state.queueEdition=edition
    queueSource=source
    queue=set
    await poll()
  }catch(e){
    if(intent!==playIntent)return
    pendingKey='';waitingTrack=null
    if(expanded()&&stageWaiting)collapse()
    player(latest);markPlaying(playing)
    throw e
  }
}
let heartPending='',addingHeart=false
function paintHearts(){
  for(const [host,items] of [[$('rows'),rows.filter(isQQ)],[$('queueList'),queue]])
  for(const [i,b] of host.querySelectorAll('button.heart').entries()){
    const t=items[i]
    if(!t)continue
    const pending=heartPending===t.key
    const liked=!!t.liked||(pending&&addingHeart)
    b.disabled=!!heartPending
    b.textContent=liked?'♥':'♡'
    b.classList.toggle('liked',liked)
    b.classList.toggle('pending',pending)
    b.title=pending?'正在核对红心':liked?'已喜欢 · 取消喜欢':'加入我喜欢'
    b.setAttribute('aria-label',b.title)
    b.setAttribute('aria-busy',String(pending))
    b.setAttribute('aria-pressed',String(liked))
  }
}
function askHeart(t){
  if(heartPending||!isQQ(t))return
  const target=state.lists.find(p=>p.source==='qqmusic'&&p.kind==='likes')
  if(!target?.complete||state.providers.qqmusic?.progress){
    const d=dialog('红心暂不可用','heart')
    d.append(node('p','红心列表尚未核对完整，本次没有提交。请同步完成后再试。'))
    if(!state.providers.qqmusic?.progress)d.append(btn('同步歌单',async()=>{await rpc('sync',{source:'qqmusic'});close();await poll()},'solid'))
    return
  }
  if(!t.liked)return changeHeart(t,target,false)
  const d=dialog('取消喜欢？','heart')
  d.append(node('strong',t.title),node('p',t.artist),node('p','只从「我喜欢」移除，歌单不变。'))
  d.append(btn('返回',close),btn('确认取消喜欢',()=>{
    close()
    return changeHeart(t,target,true)
  },'warn'))
}
async function changeHeart(t,target,remove){
  if(heartPending)return
  heartPending=t.key;addingHeart=!remove;paintHearts()
  let submitted=false
  try{
    const plan=await rpc('edit',{key:t.key,target:target.key,action:remove?'remove':'add'})
    if(plan.changes?.length!==1||plan.changes[0].track.key!==t.key||plan.changes[0].op!==(remove?'remove':'add'))throw Error('预览不一致，请重新同步')
    submitted=true
    const result=await rpc('commit',{token:plan.token,indices:[0]})
    if(result.uncertain||result.rejected||result.liked!==!remove){
      error(result.message||'请同步后核对，勿重复提交')
    }else{
      t.liked=result.liked
      for(const item of [...queue,...rows])if(item.key===t.key)item.liked=result.liked
      error(result.message)
    }
  }catch(e){
    error(submitted?'暂未确认红心结果，请先同步，不要重复提交。':e.message)
  }finally{
    heartPending='';addingHeart=false;paintHearts()
    try{
      const home=await rpc('home')
      const likes=home.lists.find(x=>x.kind==='likes'&&x.source==='qqmusic')
      const old=state.lists.find(x=>x.key===target.key)
      if(likes&&old&&likes.key===target.key&&home.version>=version&&home.version<=version+1&&home.editionAt===state.editionAt&&old.complete===likes.complete&&current!==target.key&&home.lists.length===state.lists.length){
        const changed=home.lists.some(x=>x.key!==target.key&&!state.lists.some(y=>y.key===x.key&&y.count===x.count&&y.complete===x.complete))
        if(!changed&&home.providers.qqmusic?.at===state.providers.qqmusic?.at){
          version=home.version;state=home;navigation();paintHearts();return
        }
      }
      await load()
    }catch{error('状态刷新失败，请同步后核对')}
  }
}
function savedPlaylist(){
  try{return localStorage.getItem('dsh.music.playlist.v1')??''}catch{return ''}
}
function writableLists(){
  return state.lists.filter(x=>x.source==='qqmusic'&&x.complete&&x.kind==='own')
}
function defaultList(){
  const saved=savedPlaylist()
  if(saved!=='current-year')return saved
  return writableLists().find(x=>x.name===String(new Date().getFullYear()))?.key||''
}
function choosePlaylist(t,batch=false,selected=defaultList(),sourceRows=rows){
  if(!isQQ(t))return
  sourceRows=sourceRows.filter(isQQ)
  const d=dialog('加入歌单','addToPlaylist')
  const targets=writableLists()
  d.append(node('strong',t.title),node('p',t.artist))
  if(!targets.length){d.append(node('p','请先建立自己的歌单，然后同步。'));return}
  const select=node('select');select.setAttribute('aria-label','目标歌单')
  select.append(new Option('请选择歌单',''))
  targets.forEach(x=>select.append(new Option(x.name+' · '+x.count+' 首',x.key)))
  if(selected&&targets.some(x=>x.key===selected))select.value=selected
  d.append(select,node('p','自动跳过重复歌曲，不改变红心。'))
  const items=batch?sourceRows.slice():[t],boxes=[]
  if(batch){
    d.append(btn('全选',()=>boxes.forEach(b=>b.checked=true)),btn('清空选择',()=>boxes.forEach(b=>b.checked=false)))
    for(const item of items){
      const label=node('label',null,'pick'),box=node('input')
      box.type='checkbox';box.checked=item.key===t.key;boxes.push(box)
      label.append(box,node('span',item.title+' · '+item.artist));d.append(label)
    }
  }else if(sourceRows.length>1&&sourceRows.length<=30)d.append(btn('批量选择',()=>choosePlaylist(t,true,select.value,sourceRows)))
  d.append(btn('预览加入',async()=>{
    const keys=items.filter((_,i)=>!batch||boxes[i].checked).map(t=>t.key)
    if(!select.value||!keys.length)throw Error('请选择歌单和曲目')
    review(await rpc('addToPlaylist',{keys,target:select.value}))
  },'solid'))
}
function edit(t,fromQueue=false){
  const d=dialog('维护歌单','edit')
  d.append(node('strong',t.title),node('p',t.artist))
  const items=state.lists.filter(x=>x.source==='qqmusic'&&x.kind==='own'&&x.complete)
  const select=node('select');select.setAttribute('aria-label','选择目标歌单')
  for(const x of items){
    const opt=node('option',x.name);opt.value=x.key;select.append(opt)
  }
  select.prepend(new Option('请选择已有歌单',''));select.value=items.some(x=>x.key===defaultList())?defaultList():''
  d.append(select,btn('预览添加',async()=>{
    if(!select.value)throw Error('请选择目标歌单')
    review(await rpc('edit',{key:t.key,target:select.value,action:'add'}))
  },'solid'))
  const x=state.lists.find(x=>x.key===current)
  if(!fromQueue&&view==='list'&&x&&isQQ(x)&&!t.historyKey&&x.kind==='own'&&x.complete)d.append(btn('从当前歌单移除…',async()=>review(await rpc('edit',{key:t.key,target:x.key,action:'remove'})),'warn'))
  d.append(node('p','只影响个人推荐'),btn(t.rating===1?'已偏好这首':'多推荐类似歌曲',async()=>{await rpc('feedback',{key:t.key,event:'love'});t.rating=1;close();error('偏好已保存在本机')}),btn('减少推荐这首',async()=>{await rpc('feedback',{key:t.key,event:'less'});close();if(view==='home')await mix(mode,null,mode==='personal'?activeEdition:undefined,true)}),btn('清除偏好',async()=>{await rpc('feedback',{key:t.key,event:'reset'});t.rating=0;close();render()}))
}
function review(plan){
  const d=dialog((plan.year||'歌单')+' · 确认变更','review')
  d.append(node('p','待选 '+plan.changes.length+' 项，跳过 '+plan.issues.length+' 项。只有勾选后确认的条目才会写回。'))
  const boxes=[]
  for(const x of plan.changes){
    const label=node('label',null,'pick'),box=node('input')
    box.type='checkbox';box.value=x.index;box.checked=(plan.batch||plan.changes.length===1)&&x.op==='add'
    boxes.push(box);const info=node('div')
    info.append(node('strong',x.track.title+' · '+x.track.artist),node('small',(x.op==='add'?'添加到 ':'从中移除 ')+x.target,x.op==='remove'?'warn':''))
    label.append(box,info);d.append(label)
  }
  if(boxes.length){
    const commit=btn('确认写回',async()=>{
      const indices=boxes.filter(x=>x.checked).map(x=>Number(x.value))
      if(!indices.length||indices.length>30)throw Error('每次请选择 1 至 30 项')
      commit.disabled=true;commit.textContent='逐项核对中…'
      try{
        const result=await rpc('commit',{token:plan.token,indices})
        close();error(result.message);await load()
      }catch(e){commit.textContent='请重新拉取并预览';throw e}
    },'solid')
    d.append(btn('勾选前 30 项新增',()=>{let count=0;boxes.forEach((b,i)=>b.checked=plan.changes[i].op==='add'&&count++<30)}),commit)
  }
  for(const x of plan.issues)d.append(node('p',x.track.title+' · '+x.track.artist+'　'+libraryText(x.why)))
  if(!plan.changes.length&&!plan.issues.length)d.append(node('p','没有需要变更的条目。'))
}
function player(p){
  const next=p.key||''
  if(pendingKey){
    if(next!==pendingKey&&performance.now()-pendingAt<12000)return
    if(next!==pendingKey)error('暂未切到所选歌曲，请检查歌曲可用性')
    pendingKey='';waitingTrack=null
    markPlaying(next)
  }
  latest=p;latestAt=performance.now()
  if(document.body.dataset.playback!==p.state)document.body.dataset.playback=p.state||'stopped'
  $('seek').disabled=false;$('now').disabled=!next;$('foldNotes').disabled=!next
  if(expanded()){
    if(next)paintStage(p)
    else {spinState(null);if(p.state==='stopped'&&!pendingKey)collapse()}
  }
  if(!modeButton.hasAttribute('aria-busy'))paintMode(p.mode)
  if(playing!==next){
    playing=next
    markPlaying(next)
    followTrack()
  }
  const info=$('now')
  clear(info);info.append(node('strong',p.title||'还未播放'),node('small',p.artist?[p.artist,p.codec?.toUpperCase()].filter(Boolean).join(' · '):'选择一首歌开始'))
  $('toggle').classList.toggle('playing',p.state==='playing')
  $('seek').max=p.duration||1
  if(document.activeElement!==$('seek'))$('seek').value=p.position
  if(document.activeElement!==$('volume'))$('volume').value=p.volume
  $('pos').textContent=fmt(p.position);$('dur').textContent=fmt(p.duration)
  $('quality').title=names[p.source]?'音源 · '+names[p.source]:''
  $('quality').textContent=p.codec?[p.codec.toUpperCase(),p.hz?p.hz/1000+' kHz':'',p.kbps?p.kbps+' kbps':''].filter(Boolean).join(' · '):'无损优先'
}
function display(p){
  // The player reports the edition even after a page reload.
  if(!pendingKey){
    if(p.queueActive&&p.queueEdition)queueSource='edition:'+p.queueEdition
    else if(typeof queueSource==='string'&&queueSource.startsWith('edition:')&&p.queueActive)queueSource=null
  }
  player(p.player)
  const values=Object.entries(p.providers)
  $('status').textContent=values.map(([,v])=>libraryText(v.progress||v.error)).filter(Boolean).join('　')||
    (values.some(([,v])=>v.errors)?'部分歌单未读全':libraryGroups().length+' 张歌单')
  $('status').classList.toggle('warn',values.some(([,v])=>v.progress||v.error||v.errors))
  $('sync').disabled=values.some(([,v])=>v.progress)
}
async function load(){
  const first=version===-1,hadEdition=!!state.edition?.title
  const request=serial,home=await rpc('home')
  const dayChanged=state.calendarDay!==home.calendarDay||state.editionAt!==home.editionAt
  state=home;version=state.version;display(state);navigation()
  if(first)agentStamp=JSON.stringify(home.agent)
  if(request!==serial)return
  if(dayChanged&&!home.queueActive&&!first)manualEdition=false
  if(view==='home'&&!hadEdition&&state.edition?.title)mode='personal'
  if(view==='home'&&mode==='personal'&&!state.edition?.title)mode='daily'
  if(view==='list')await openList(current)
  else if(view==='home'){
    const hold=(state.queueActive||manualEdition)&&isKnown(activeEdition)
    await mix(mode,null,mode==='personal'&&hold?activeEdition:undefined,true)
  }
  else if(view==='search')await search(mode)
  else if(view==='recent')await recent()
  else if(view==='selection')show(await rpc('selection',{keys:rows.map(t=>t.key)}))
  if($('dialog').open&&dialogType==='account')connection()
}
async function poll(){
  if(refreshing)return
  refreshing=true
  try{
    const s=await rpc('status');state.providers=s.providers;display(s)
    if(!pendingKey){state.queueActive=s.queueActive;state.queueEdition=s.queueEdition}
    if(!pendingKey&&!heartPending&&(version!==s.version||state.editionAt!==s.editionAt||state.calendarDay!==s.calendarDay))await load()
    const stamp=JSON.stringify(s.agent)
    if(s.agent&&stamp!==agentStamp&&!$('dialog').open){
      agentStamp=stamp
      if(!s.queueActive&&!pendingKey&&!expanded()&&view==='home'&&!manualEdition&&s.agent.mode){await mix(s.agent.mode,s.agent.seed)}
    }
  }catch{ $('status').classList.add('warn');$('status').textContent='连接中断，正在重试' }
  finally{refreshing=false;clearTimeout(tick);tick=setTimeout(poll,document.hidden?12000:pendingKey?(performance.now()-pendingAt<2200?110:320):expanded()?950:2400)}
}
$('search').onsubmit=run(e=>{e.preventDefault();return search('local')})
$('brand').onclick=$('forYou').onclick=run(()=>mix())
$('more').onclick=()=>{limit+=100;render(true)}
$('accounts').onclick=connection;$('sync').onclick=run(async()=>{await rpc('sync',{source:'qqmusic'});await poll()})
$('close').onclick=close;$('playAll').onclick=run(()=>play(rows.findIndex(isQQ)))
$('shuffle').onclick=run(()=>mix(mode,Date.now()))

// The drawer has its own request lifetime and never replaces the current song list.
let queueRequest=0,commentsFromList=false
const queueVisible=()=>!$('queueLayer').hidden
function queueOpen(open){
  $('queueLayer').hidden=!open
  $('queue').setAttribute('aria-expanded',String(open))
  for(const surface of document.querySelectorAll('body>header,body>main,#stage'))surface.inert=open
  if(open)$('queueClose').focus({preventScroll:true})
  else{
    ++queueRequest
    clear($('queueList'))
    $('queue').focus({preventScroll:true})
  }
}
function markQueue(key){
  const list=$('queueList')
  const old=list.querySelector('[aria-current]')
  const i=queue.findIndex(t=>t.key===key)
  const item=i<0?null:list.children[i]
  if(old===item)return
  if(old)setTrackMarker(old,false)
  if(item?.classList.contains('qTrack'))setTrackMarker(item,true)
  $('locateQueue').disabled=!item?.classList.contains('qTrack')
}
function locateQueue(){
  const list=$('queueList'),row=list.querySelector('[aria-current]')
  if(row)list.scrollTop+=row.getBoundingClientRect().top-list.getBoundingClientRect().top-(list.clientHeight-row.offsetHeight)/2
}
function queueRow(t,i){
  const row=node('div',null,'qTrack')
  const pick=btn('',async()=>{
    if((pendingKey||playing)===t.key){queueOpen(false);return}
    await play(i,true)
  },'qPlay')
  const meta=node('span')
  meta.append(node('strong',t.title),node('small',t.artist||'未知歌手'))
  pick.append(node('span',String(i+1).padStart(2,'0'),'num'),meta)
  const add=btn('＋',()=>choosePlaylist(t,false,defaultList(),queue),'qAdd')
  add.title='加入歌单 · '+t.title
  add.setAttribute('aria-label',add.title)
  const more=btn('•••',()=>edit(t,true),'qMore')
  more.title='维护歌单和推荐偏好'
  more.setAttribute('aria-label',more.title+' · '+t.title)
  row.append(pick,node('span',fmt(t.duration||0),'len'),add,btn('',()=>askHeart(t),'heart'),more)
  return row
}
async function loadQueue(){
  const request=++queueRequest,list=$('queueList')
  $('locateQueue').disabled=true
  $('queueCount').textContent=''
  list.replaceChildren(node('p','正在读取队列…','empty'))
  try{
    const items=await rpc('queue')
    if(request!==queueRequest||!queueVisible())return
    queue=items
    $('queueCount').textContent=items.length+' 首'
    if(!items.length){list.replaceChildren(node('p','队列为空','empty'));return}
    list.replaceChildren(...items.map(queueRow))
    paintHearts()
    markQueue(pendingKey||playing)
    locateQueue()
  }catch(e){
    if(request!==queueRequest||!queueVisible())return
    list.replaceChildren(node('p','暂时无法读取队列','empty'),btn('重试',loadQueue))
  }
}
$('queue').onclick=()=>{
  queueOpen(!queueVisible())
  if(queueVisible())loadQueue()
}
$('queueClose').onclick=()=>queueOpen(false)
$('locateQueue').onclick=locateQueue
$('queueLayer').onclick=e=>{if(e.target===$('queueLayer'))queueOpen(false)}
for(const [id,action] of [['prev','previous'],['next','next'],['toggle','toggle']])$(id).onclick=run(async()=>{if(!playing&&!pendingKey){
    const playable=rows.filter(isQQ).slice(0,3000)
    if(!playable.length)return error('请先匹配或选择一首歌曲')
    return play(rows.indexOf(action==='previous'?playable.at(-1):playable[0]))
  }if(pendingKey&&action!=='toggle'){++playIntent;pendingKey='';waitingTrack=null}
  await rpc('control',{action});await poll()})
for(const action of ['seek','volume'])$(action).onchange=run(async e=>{await rpc('control',{action,value:Number(e.target.value)});e.target.blur()})
const modeButton=$('playMode'),modeMenu=$('modeMenu'),modePicker=$('modePicker')
const modeOptions=Array.from(modeMenu.children)

function paintMode(value){
  const selected=modeOptions.find(item=>item.value===value)||modeOptions[0]
  if(modeButton.value===selected.value)return
  modeButton.value=selected.value
  modeButton.title='播放模式 · '+selected.textContent
  modeButton.setAttribute('aria-label',modeButton.title)
  modeButton.replaceChildren(selected.firstElementChild.cloneNode(true))
  for(const item of modeOptions)item.setAttribute('aria-checked',String(item===selected))
}
function showModes(open){
  if(open&&modeButton.hasAttribute('aria-busy'))return
  modeMenu.hidden=!open
  modeButton.setAttribute('aria-expanded',String(open))
  if(open)modeMenu.querySelector('[aria-checked=true]').focus({preventScroll:true})
}
paintMode('loop')
modeButton.onclick=()=>showModes(modeMenu.hidden)
modePicker.addEventListener('keydown',e=>{
  if(modeMenu.hidden){
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();showModes(true)}
    return
  }
  const i=modeOptions.indexOf(e.target),n=modeOptions.length
  if(e.key==='Escape'||e.key==='Tab'){
    if(e.key==='Escape'){e.preventDefault();e.stopPropagation()}
    showModes(false);modeButton.focus({preventScroll:true})
  }else if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){
    e.preventDefault()
    const index=e.key==='Home'?0:e.key==='End'?n-1:(i+n+(e.key==='ArrowDown'?1:-1))%n
    modeOptions[index].focus()
  }
})
modePicker.addEventListener('focusout',e=>{
  if(e.relatedTarget&&!modePicker.contains(e.relatedTarget))showModes(false)
})
document.addEventListener('pointerdown',e=>{
  if(!modeMenu.hidden&&!modePicker.contains(e.target))showModes(false)
})
for(const item of modeOptions)item.onclick=run(async()=>{
  showModes(false)
  modeButton.focus({preventScroll:true})
  if(modeButton.hasAttribute('aria-busy')||modeButton.value===item.value)return
  const previous=modeButton.value
  modeButton.setAttribute('aria-busy','true')
  paintMode(item.value)
  try{
    const result=await rpc('control',{action:'mode',value:item.value})
    paintMode(result.mode)
    player(result)
  }catch(err){paintMode(previous);throw err}
  finally{modeButton.removeAttribute('aria-busy')}
  if(queueVisible())await loadQueue()
})
async function openPortrait(edition){
  const d=dialog('我的听歌画像','taste')
  d.append(node('p','正在整理收藏和歌单记录…'))
  const p=await rpc('portrait')
  if(dialogType!=='taste'||!$('dialog').open)return
  clear(d)
  const a=p.axes
  const total=(axis,name)=>a[axis].find(g=>g.name===name)?.count||0
  const top=node('div',null,'portraitLead')
  const rock=total('style','独立与摇滚'),folk=total('style','民谣与唱作')
  const wordless=total('language','器乐')
  if(rock&&folk&&wordless){
    top.append(node('strong','从人声里的故事，到乐队的爆发力'))
    top.append(node('p','样本里，独立与摇滚有 '+rock+' 首，民谣与唱作有 '+folk+' 首。还有 '+wordless+' 首无词器乐，适合穿插在不同人声之间。'))
  }else top.append(node('strong','你的红心和自建歌单'))
  top.append(node('small',p.total+' 首去重收藏　·　'+p.both+' 首两边都有　·　'+p.labeled+' 首已标曲风'))
  if(p.listening){
    const l=p.listening
    top.append(node('small','听过 '+l.heard+' 次 · '+l.repeated+' 首反复听完 · 早跳 '+p.events.skip+' 次'))
    if(l.artists.length)top.append(node('p','常听完的歌手　'+l.artists.slice(0,5).map(x=>x[0]).join('、')))
    if(l.replays.length)top.append(node('small','反复听完　'+l.replays.slice(0,3).map(([name,,n])=>name+' × '+n).join('　')))
  }
  const tabs=node('div',null,'portraitTabs'),body=node('div',null,'portraitBody')
  const labels={style:'曲风',sound:'编曲',mood:'情绪',theme:'主题',language:'语言',year:'年份',version:'版本'}
  function choose(axis){
    clear(body)
    for(const b of tabs.children)b.setAttribute('aria-pressed',String(b.dataset.axis===axis))
    const groups=a[axis],count=groups.reduce((n,x)=>n+x.count,0)
    body.append(node('small',axis==='year'?'按加入歌单的年份，展示已标注曲风。':axis==='version'?'从曲名识别出 '+count+' 首有版本标记的歌。':'已标注 '+count+' 首 · 仅统计有依据的样本'))
    if(!groups.length)body.append(node('p','这个维度暂时没有足够的标注。'))
    const max=Math.max(1,...groups.map(g=>g.count))
    for(const g of groups){
      const line=node('details',null,'groupRow')
      const head=node('summary'),meter=node('meter')
      meter.max=max;meter.min=0;meter.value=g.count
      const summary=node('div')
      summary.append(node('strong',g.name),node('small',axis==='year'?g.styles.map(t=>t.name).join(' · ')||'暂无标注':g.examples.slice(0,2).map(t=>t.title).join(' · ')))
      head.append(summary,meter,node('span',g.count+' 首'))
      line.append(head)
      const extra=node('div',null,'groupDetail')
      if(axis==='year')extra.append(node('small','其中 '+g.coverage+' 首已标注曲风'))
      else if(g.years?.length)extra.append(node('small',g.years.join(' · ')+' 年收藏'))
      for(const t of g.examples)extra.append(node('div',t.title+'　·　'+t.artist))
      if(g.keys.length)extra.append(btn('查看曲目 · '+g.keys.length+' 首',async()=>{
        const data=await rpc('selection',{keys:g.keys})
        if(!data.length)throw Error('曲库已变更，请重新打开画像')
        close();++serial;view='selection';current=''
        start(g.name,labels[axis]+' · '+data.length+' 首收藏','我的听歌画像')
        show(data)
      },'solid'))
      else extra.append(node('small','来自历史收藏，仅供回顾'))
      line.append(extra);body.append(line)
    }
  }
  for(const [key,title] of Object.entries(labels)){
    const b=btn(title,()=>choose(key))
    b.dataset.axis=key;tabs.append(b)
  }
  const note=node('details',null,'evidence')
  note.append(node('summary','本期选歌依据与反馈'))
  for(const insight of edition.insights||[])note.append(node('p',libraryText(insight),'insight'))
  note.append(node('p','本机记录了 '+p.events.finish+' 次听完、'+p.events.skip+' 次早跳和 '+p.events.positive+' 个偏好标记。已排除 '+p.excluded+' 首减少推荐的歌。'))
  d.append(top,tabs,body,note,node('small','红心、自建歌单与历史收藏按曲名和歌手去重。标签由模型根据作品资料判断，未分析音频。'))
  choose('style')
}

let latest={},stageKey='',songTicket=0,commentTicket=0,lines=[],activeLine=-1,lineTimer=0,followAt=0,loadingTimer=0,latestAt=0,pendingKey='',pendingAt=0
const expanded=()=>!$('stage').hidden
const viewKey='dsh.music.stageView.v1'
function setArtView(view){
  if(!['still','record','sleeve'].includes(view))view='record'
  $('stage').dataset.view=view
  for(const button of document.querySelectorAll('.artModes button')){
    button.setAttribute('aria-pressed',String(button.dataset.view===view))
  }
  // Move the existing cover between sleeve and record, without another image request.
  const target=view==='record'?$('label'):$('jacket')
  if($('artwork').parentNode!==target)target.append($('artwork'))
}
let savedView
try{savedView=localStorage.getItem(viewKey)}catch{}
setArtView(savedView)
for(const button of document.querySelectorAll('.artModes button')){
  button.onclick=()=>{
    setArtView(button.dataset.view)
    try{localStorage.setItem(viewKey,button.dataset.view)}catch{}
  }
}
function paintStageScene(){
  const source=appearance.art&&document.querySelector('.coverPrint')
  for(const dest of [$('stageScene'),$('editionLabel')]){
    dest.hidden=!source
    if(!source)continue
    dest.width=source.width;dest.height=source.height
    dest.getContext('2d').drawImage(source,0,0)
  }
}
function spinState(p){
  $('stage').classList.toggle('isPlaying',!!(expanded()&&!document.hidden&&!pendingKey&&p?.key&&p.state==='playing'))
}
function collapse(){
  $('stage').hidden=true;spinState(null)
  commentsFromList=false;foldComments(true)
  document.body.classList.remove('expanded')
  ++songTicket;++commentTicket;clearInterval(lineTimer);clearTimeout(loadingTimer)
  noteSizes.disconnect()
  stageKey='';stageWaiting=false;lines=[];clear($('verses'));clear($('notes'))
  $('art').removeAttribute('src')
  $('now').focus({preventScroll:true})
  if(followOnReturn)followTrack()
}
function notesIfVisible(){
  if(expanded()&&stageKey&&!stageWaiting&&!$('notes').hasChildNodes()&&$('commentPane').getClientRects().length)
    requestNotes(songTicket,stageKey)
}
function foldComments(folded){
  $('stage').classList.toggle('folded',folded)
  $('foldNotes').setAttribute('aria-expanded',String(!folded))
  const button=$('foldNotes')
  button.title=folded?'展开评论':'收起评论'
  button.setAttribute('aria-label',button.title)
  if(expanded()){
    notesIfVisible()
    activeLine=-1;followAt=0;syncLines()
  }
}
$('foldNotes').onclick=()=>{
  if(queueVisible()){
    queueOpen(false)
    if(expanded()&&!$('stage').classList.contains('folded'))return
  }
  if(!expanded()){
    expand()
    if(!expanded())return
    commentsFromList=true
  }else if(commentsFromList){collapse();return}
  foldComments(!$('stage').classList.contains('folded'))
}
function expand(p=waitingTrack||latest){
  if(!p?.key)return
  const opening=!expanded()
  $('stage').hidden=false;document.body.classList.add('expanded')
  if(opening){
    paintStageScene()
    foldComments(true)
    requestAnimationFrame(()=>{if(expanded())$('minimize').focus({preventScroll:true})})
    clearInterval(lineTimer);lineTimer=setInterval(syncLines,150)
  }
  paintStage(p)
}
function paintStage(p){
  if(!expanded()||!p.key)return
  spinState(p)
  if(p.key!==stageKey||stageWaiting!==!!pendingKey){
    stageWaiting=!!pendingKey
    stageKey=p.key;const ticket=++songTicket
    activeLine=-1;lines=[];followAt=0
    $('stageTitle').textContent=p.title||'正在加载'
    $('stageArtist').textContent=[p.artist,p.album].filter(Boolean).join(' · ')
    $('art').hidden=true;$('art').removeAttribute('src')
    clearTimeout(loadingTimer);clear($('verses'));$('verses').append(node('p','正在读取歌词…','noLines'))
    clear($('notes'));$('notes').scrollTop=0
    $('sortNotes').value='hot'
    if(stageWaiting){
      $('verses').firstChild.textContent='正在准备播放…'
    }else{
      requestLines(ticket,p.key,0)
      notesIfVisible()
    }
  }
  $('stageArtist').textContent=[p.artist,p.album].filter(Boolean).join(' · ')
  if(p.cover&&$('art').getAttribute('src')!==p.cover)$('art').src=p.cover
  $('stageQuality').textContent=[p.codec?.toUpperCase(),p.hz?p.hz/1000+' kHz':''].filter(Boolean).join(' · ')
}
async function requestLines(ticket,key,attempt){
  let data
  try{data=await rpc('lyrics',{key})}catch{}
  if(ticket!==songTicket||!expanded())return
  if(!data?.lines?.length&&attempt<(data?.pending?14:5)){
    loadingTimer=setTimeout(()=>requestLines(ticket,key,attempt+1),[140,240,420][attempt]||750);return
  }
  const host=$('verses');clear(host);lines=data?.lines||[]
  if(!lines.length){
    const blank=node('div',null,'noLines')
    blank.append(node('p',data?'这首歌暂无同步歌词':'歌词暂时无法读取'),btn('重试',()=>requestLines(ticket,key,0)))
    host.append(blank);return
  }
  for(const [ms,lyric,translation] of lines){
    const line=btn(lyric,async()=>{
      if(key!==playing||ticket!==songTicket)return
      followAt=0;activeLine=-1
      player(await rpc('control',{action:'seek',value:ms/1000,key}))
    },'verse')
    line.title=fmt(ms/1000)
    if(translation)line.append(node('small',translation))
    host.append(line)
  }
  activeLine=-1;syncLines()
}
function syncLines(){
  if(!expanded()||!lines.length||document.hidden||latest.key!==stageKey)return
  const host=$('verses')
  if(!host.clientHeight)return
  const time=1000*(latest.position||0)+(latest.state==='playing'?Math.min(performance.now()-latestAt,3000):0)+180
  let lo=0,hi=lines.length
  while(lo<hi){const m=(lo+hi)>>1;if(lines[m][0]<=time)lo=m+1;else hi=m}
  const i=lo-1
  if(i!==activeLine){
    host.querySelector('.on')?.classList.remove('on')
    host.children[i]?.classList.add('on');activeLine=i
  }else if(!followAt||performance.now()<followAt)return
  if(performance.now()<followAt)return
  followAt=0
  const line=host.children[Math.max(0,i)]
  if(line)host.scrollTo({top:line.offsetTop-(host.clientHeight-line.offsetHeight)/2,behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'})
}
const noteSizes=new ResizeObserver(entries=>{
  for(const {target:body} of entries){
    if(body.clientWidth&&!body.classList.contains('full'))
      body.nextElementSibling.hidden=body.scrollHeight<=body.clientHeight+1
  }
})
function commentNode(x){
  const item=node('article',null,'comment'),by=node('div',null,'noteBy')
  const name=String(x.name||'').trim()||'听友'
  const initial=node('span',Array.from(name)[0],'noteInitial')
  initial.setAttribute('aria-hidden','true')
  const author=node('strong',name)
  author.title=name
  by.append(initial,author)
  if(x.time)by.append(node('time',new Date(x.time*1000).toLocaleDateString()))
  const likes=node('span',null,'noteLikes')
  likes.append(likeIcon(),String(x.likes??0))
  likes.title=(x.likes??0)+' 人赞过'
  likes.setAttribute('role','img')
  likes.setAttribute('aria-label',likes.title)
  by.append(likes)
  const body=node('p',String(x.text||'').replace(/\\n/g,'\n'))
  const more=btn('展开全文',()=>{
    const full=body.classList.toggle('full')
    more.textContent=full?'收起':'展开全文'
    more.setAttribute('aria-expanded',String(full))
    if(!full)item.scrollIntoView({block:'nearest'})
  },'readMore')
  more.hidden=true
  more.setAttribute('aria-expanded','false')
  item.append(by,body,more)
  noteSizes.observe(body)
  return item
}
async function requestNotes(ticket,key){
  const n=++commentTicket,sort=$('sortNotes').value,host=$('notes')
  noteSizes.disconnect()
  clear(host);host.append(node('p','正在读取评论…'))
  let result
  try{result=await rpc('comments',{key,sort})}catch{}
  if(ticket!==songTicket||n!==commentTicket||!expanded())return
  clear(host);host.scrollTop=0
  if(!result?.length)host.append(node('p',result?'还没有评论。':'暂时无法读取评论。'),btn('刷新',()=>requestNotes(ticket,key)))
  for(const x of result||[])host.append(commentNode(x))
}
$('art').onload=()=>{$('art').hidden=false}
$('art').onerror=()=>{$('art').hidden=true}
$('sortNotes').onchange=()=>requestNotes(songTicket,stageKey)
$('now').onclick=()=>{
  if(queueVisible()){queueOpen(false);if(!expanded())expand();return}
  if(expanded())collapse()
  else expand()
}
$('minimize').onclick=collapse
for(const event of ['wheel','touchstart','touchmove','keydown'])$('verses').addEventListener(event,()=>followAt=performance.now()+4500,{passive:true})
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'||$('dialog').open)return
  if(queueVisible())queueOpen(false)
  else if(expanded())collapse()
})
window.addEventListener('resize',()=>{if(expanded()){activeLine=-1;syncLines();notesIfVisible()}})

document.addEventListener('visibilitychange',()=>{spinState(latest);if(!document.hidden)poll()})
load().catch(e=>error(e.message)).finally(poll)
