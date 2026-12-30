import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'
import { homedir } from 'node:os'
import { existsSync } from 'node:fs'
import { join } from 'node:path'
const runtime=process.env.DSH_MUSIC_RUNTIME||join(process.env.LOCALAPPDATA||homedir(),'DSHMusic','runtime')
const python=join(runtime,'venv','Scripts','python.exe')
const root=fileURLToPath(new URL('.',import.meta.url))
export class Bridge {
  pending=new Map()
  serial=0
  start(){
    if(this.child)return
    const child=spawn(python,['-u','engine.py'],{
      cwd:root,windowsHide:true,stdio:['pipe','pipe','pipe'],
      env:{...process.env,PYTHONUTF8:'1',PYTHONNOUSERSITE:'1',PYTHONPATH:''}
    })
    this.child=child
    child.stderr.on('data',chunk=>{
      if(process.env.MUSIC_TEST==='1'){
        const s=chunk.toString().split('\n').filter(x=>/^(ImportError|TypeError|ValueError|ModuleNotFoundError|AttributeError|NameError|RuntimeError|SyntaxError|OSError|KeyError):/.test(x))
        for(const line of s)console.error(line.slice(0,150))
      }
    })
    const fail=()=>{
      if(this.child!==child)return
      this.child=null
      for(const item of this.pending.values())item.finish({ok:false,error:'播放器已退出，请重新连接。未核实的写入请先同步。'})
    }
    child.once('error',fail)
    child.once('exit',fail)
    child.stdin.on('error',fail)
    createInterface({input:child.stdout}).on('line',line=>{
      if(!line.startsWith('@music '))return
      try{
        const item=JSON.parse(line.slice(7))
        if(item.id)this.pending.get(item.id)?.finish(item)
      }catch{}
    })
  }
  call(args){
    if(!existsSync(python))return Promise.resolve({ok:false,error:'请在音乐插件目录运行 pwsh ./setup.ps1，安装完成后刷新。'})
    if(this.pending.size>=32)return Promise.resolve({ok:false,error:'操作繁忙，请稍候'})
    this.start()
    const id=++this.serial
    return new Promise(resolve=>{
      const finish=data=>{clearTimeout(timer);this.pending.delete(id);resolve(data)}
      const timer=setTimeout(()=>finish({ok:false,error:'结果尚未确认，请同步检查，不要重复写入'}),['commit','weeklyPrepare'].includes(args.op)?240000:65000)
      this.pending.set(id,{finish})
      this.child.stdin.write(JSON.stringify({...args,id})+'\n')
    })
  }
  close(){
    const child=this.child
    if(!child)return
    child.stdin.end()
    const timer=setTimeout(()=>{if(child.exitCode===null)child.kill()},9000)
    timer.unref()
    child.once('exit',()=>clearTimeout(timer))
  }
}
