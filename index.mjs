import { Bridge } from './bridge.mjs'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import {scheduler} from './schedule.mjs'
async function findTool(){
  for(const base of [import.meta.url,join(process.cwd(),'package.json'),process.argv[1]]){
    if(!base)continue
    try{return (await import(pathToFileURL(createRequire(base).resolve('@deepseek-ai/dsh-tools')).href)).defineTool}
    catch{}
  }
}
const defineTool=await findTool()
export const name='personal-music'
export const inject=['webServer']
const files=new Map([['/music/tone.js',['tone.js','text/javascript']],['/music/',['index.html','text/html']],['/music/music.css',['music.css','text/css']],['/music/music.js',['music.js','text/javascript']]])
const allowed=new Set('artStatus artEnable artRead status home sync list local search mix voteEdition feedback edit commit login logout addToPlaylist portrait selection lyrics comments queue play control'.split(' '))
export function handlerFor(bridge,weekly=scheduler(null,bridge)){
  return async function handler(req,res){
    res.setHeader('Cache-Control','private, no-store')
    res.setHeader('X-Content-Type-Options','nosniff')
    res.setHeader('Content-Security-Policy',"default-src 'self'; connect-src 'self'; img-src 'self' https://y.gtimg.cn; frame-ancestors 'self'; object-src 'none'; base-uri 'none'; form-action 'none'")
    const finish=(code,body,type='application/json')=>{
      res.setHeader('Content-Type',type+'; charset=utf-8')
      res.statusCode=code
      res.end(typeof body==='string'?body:JSON.stringify(body))
    }
    const host=req.headers.host||''
    const forwarded=Object.keys(req.headers).some(k=>k==='forwarded'||k.startsWith('x-forwarded-')||k==='x-real-ip'||k==='cf-connecting-ip')
    if(forwarded||!['127.0.0.1','::1','::ffff:127.0.0.1'].includes(req.socket.remoteAddress)||
       !/^(127\.0\.0\.1|localhost|\[::1\]):\d+$/.test(host))return finish(403,{error:'仅允许在本机使用'})
    try{
      const path=new URL(req.url,'http://localhost').pathname
      if(req.method==='GET'&&files.has(path)){
        const [file,type]=files.get(path)
        return finish(200,readFileSync(new URL(file,import.meta.url),'utf8'),type)
      }
      if(path!=='/music/rpc'||req.method!=='POST')return finish(404,{error:'No route'})
      if(req.headers.origin!=='http://'+host||req.headers['x-personal-music']!=='1'||req.headers['content-type']!=='application/json')return finish(403,{error:'仅支持本机同源请求'})
      let bytes=0;const chunks=[]
      for await(const chunk of req){
        bytes+=chunk.length
        if(bytes>131072)return finish(413,{error:'请缩小操作范围'})
        chunks.push(chunk)
      }
      const args=JSON.parse(Buffer.concat(chunks).toString())
      if(['weeklySetting','weeklyStatus'].includes(args.op))return finish(200,await weekly.call(args))
      if(!allowed.has(args.op))return finish(400,{error:'不支持该操作'})
      return finish(200,await bridge.call(args))
    }catch{return finish(400,{error:'请求未完成，请刷新检查'})}
  }
}
export function apply(ctx){
  const bridge=new Bridge()
  let weekly=scheduler(null,bridge)
  const settings={call:args=>weekly.call(args)}
  ctx.effect(()=>()=>bridge.close(),'personal-music: player')
  ctx.effect(()=>ctx.webServer.register({kind:'prefix',path:'/music',handler:handlerFor(bridge,settings)}),'personal-music: local UI')
  if(!defineTool)return
  if(typeof ctx.inject==='function'){
    ctx.inject(['tools'],scope=>registerTools(scope,bridge))
    ctx.inject(['tools','schedule'],scope=>{
      const installed=scheduler(scope.schedule,bridge)
      weekly=installed
      scope.effect(()=>()=>{if(weekly===installed)weekly=scheduler(null,bridge)},'music: disable weekly hook')
      registerWeekly(scope,installed)
    })
  }else if(ctx.tools){
    registerTools(ctx,bridge)
    if(ctx.schedule){weekly=scheduler(ctx.schedule,bridge);registerWeekly(ctx,weekly)}
  }
}
function registerTools(ctx,bridge){
  const output={schema:{type:'string'},render:(_,text)=>[{type:'text',text}]}
  const tool=(name,description,parameters,build)=>ctx.tools.register(defineTool({
    name,description,parameters,output,timeoutMs:70000,
    async execute(args){
      const result=await bridge.call(build(args))
      return JSON.stringify({page:'/music/',...(result.ok?result.data:{error:result.error})})
    }
  }))
  tool('personal_music_status','查看本机个人音乐库的同步状态和数量，不返回曲名或账号。',{},()=>({op:'summary'}))
  tool('personal_music_recommend','为本人按偏好准备音乐。只更新本机推荐，不播放，不写入云端。mode 为 personal、daily、focus、memory、new 或四位年份。personal 打开本机大模型已编排的专属歌单。daily 混合 QQ 新发现与红心，new 只推荐当前记录以外的歌曲。',{mode:{type:'string'},source:{type:'string'}},a=>({op:'agent',mode:a.mode||'daily',source:a.source||''}))
  tool('personal_music_refresh','从 QQ 音乐重新拉取歌单。只读，不写回。',{},()=>({op:'sync'}))
}
function registerWeekly(ctx,weekly){
  const output={schema:{type:'string'},render:(_,text)=>[{type:'text',text}]}
  ctx.tools.register(defineTool({
    name:'personal_music_weekly',description:'仅限已启用的每周私选。prepare 读取授权的听歌偏好与候选摘要。publish 用 payload 提交五期 JSON，仅写入本地私选。',
    parameters:{action:{type:'string',required:true},payload:{type:'string'}},output,timeoutMs:250000,
    async execute(args){return JSON.stringify(await weekly.execute(args))}
  }))
}
