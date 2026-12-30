import test from 'node:test'
import assert from 'node:assert/strict'
import http from 'node:http'
import {apply,handlerFor} from './index.mjs'
test('local only, origin protected, no agent commits',async t=>{
 const calls=[]
 const app=http.createServer(handlerFor({call:a=>{calls.push(a);return {ok:true,data:{}}}}))
 await new Promise(resolve=>app.listen(0,'127.0.0.1',resolve)); t.after(()=>app.close())
 const url='http://127.0.0.1:'+app.address().port
 const post=(op,h={})=>fetch(url+'/music/rpc',{method:'POST',headers:{origin:url,'content-type':'application/json','x-personal-music':'1',...h},body:JSON.stringify({op})})
 assert.equal((await fetch(url+'/music/')).status,200)
 assert.equal((await post('status')).status,200)
 assert.equal((await post('commit',{origin:'https://elsewhere.invalid'})).status,403)
 assert.equal((await post('home',{'x-forwarded-for':'127.0.0.1'})).status,403)
 assert.equal((await post('unknown')).status,400)
 assert.equal(calls.length,1)
 const tools=[]
 apply({effect:()=>{},tools:{register:v=>tools.push(v.name)}})
 if(tools.length)assert.deepEqual(tools,['personal_music_status','personal_music_recommend','personal_music_refresh'])
})
