// Run from a fresh OS data directory, without a logged-in player.
import assert from 'node:assert/strict'
import {existsSync,mkdtempSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {Bridge} from './bridge.mjs'
const base=mkdtempSync(join(tmpdir(),'dsh-music-baseline-'))
Object.assign(process.env,{
  DSH_MUSIC_DATA:join(base,'data'),DSH_MUSIC_CACHE:join(base,'cache'),
  DSH_MUSIC_PROFILE:join(base,'profile'),QT_QPA_PLATFORM:'offscreen'
})
const bridge=new Bridge()
try{
  const status=await bridge.call({op:'summary'})
  assert.equal(status.ok,true,status.error)
  assert.equal(status.data.connected,0)
  const home=await bridge.call({op:'home'})
  assert.equal(home.ok,true,home.error)
  assert.deepEqual(home.data.lists,[])
  assert.equal(home.data.providers.qqmusic.connected,false)
  assert.equal((await bridge.call({op:'weeklyBind'})).ok,false)
  assert.ok(existsSync(join(base,'data','music.sqlite')))
  console.log('Clean player: no account, no playlists, weekly task not bound')
}finally{bridge.close()}
