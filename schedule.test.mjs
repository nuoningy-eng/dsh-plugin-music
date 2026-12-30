import {test} from 'node:test'
import assert from 'node:assert/strict'
import {scheduler} from './schedule.mjs'
test('opt-in, weekly clock, resume, isolation, disable',async()=>{
 const tasks=[{id:'other',title:'other',status:'active'}],ops=[]
 const api={catalog:async()=>tasks,create:async data=>{const t={...data,id:'music',status:'active'};tasks.push(t);return t},
 edit:async ({id,patch})=>{tasks.find(t=>t.id===id).status=patch.active?'active':'paused'}}
 const s=scheduler(api,{call:async a=>{ops.push(a.op);return {ok:true,data:{}}}})
 const set=enabled=>s.call({op:'weeklySetting',enabled})
 assert.equal((await s.call({})).data.enabled,false)
 assert.ok((await s.execute({action:'prepare'})).error)
 assert.deepEqual(ops,[])
 assert.ok((await set(true)).data.enabled)
 await set(true)
 assert.equal(tasks.length,2)
 assert.deepEqual(tasks[1].timing,{kind:'weekly',weekly:{time:'18:00:00',time_zone:'Asia/Shanghai',weekdays:[5]}})
 await s.execute({action:'prepare'});await s.execute({action:'publish',payload:'{}'})
 assert.deepEqual(ops.slice(-2),['weeklyPrepare','weeklyPublish'])
 await set(false)
 assert.equal(tasks[0].status,'active')
 assert.equal(tasks[1].status,'paused')
 assert.ok((await s.execute({action:'publish'})).error)
 await set(true);assert.equal(tasks.length,2)
 assert.equal((await scheduler(null,{}).call({})).data.available,false)
})
