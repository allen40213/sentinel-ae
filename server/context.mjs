import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createInterface } from 'node:readline';
import { randomUUID } from 'node:crypto';
import { EventEmitter } from 'node:events';

export class ContextCompanion extends EventEmitter{
  constructor({enabled=true}={}){super();this.requests=new Map();this.ready=false;
    const path=fileURLToPath(new URL('../data/SentinelContext.app/Contents/MacOS/SentinelContext',import.meta.url));
    if(!enabled||process.platform!=='darwin'||!existsSync(path))return;
    this.child=spawn(path,[],{stdio:['pipe','pipe','ignore']});
    createInterface({input:this.child.stdout}).on('line',line=>{try{const result=JSON.parse(line);if(result.event==='ready')this.ready=true;else if(result.event)this.emit(result.event);else{const pending=this.requests.get(result.id);if(pending){clearTimeout(pending.timer);this.requests.delete(result.id);pending.resolve(result);}}}catch{}});
    this.child.on('error',()=>{this.ready=false;});this.child.on('exit',()=>{this.ready=false;for(const pending of this.requests.values()){clearTimeout(pending.timer);pending.resolve({available:false,message:'The desktop companion stopped.'});}this.requests.clear();});
  }
  request(command,extra={},timeout=3000){
    if(!this.ready)return Promise.resolve({available:false,restored:false,message:'Call connected. The desktop companion is unavailable; the current page remains your workspace.'});
    const id=randomUUID();return new Promise(resolve=>{const timer=setTimeout(()=>{this.requests.delete(id);resolve({available:false,message:'The desktop companion did not respond.'});},timeout);this.requests.set(id,{resolve,timer});this.child.stdin.write(JSON.stringify({id,command,...extra})+'\n');});
  }
  restore(){return this.request('restore');}
  status(){return this.request('status');}
  chooseVault(){return this.request('choose_vault',{},120000);}
  bindCurrent(){return this.request('bind');}
  context(){return this.request('context');}
  orb(mode,muted=false){return this.request('orb',{mode,muted});}
  hide(){return this.request('hide');}
  close(){this.child?.stdin.end();}
}
