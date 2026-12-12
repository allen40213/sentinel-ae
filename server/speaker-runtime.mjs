import {Worker} from 'node:worker_threads';
import {randomUUID} from 'node:crypto';
export class SpeakerRuntime{
 constructor(){this.pending=new Map();this.worker=null;this.ready=false;}
 async request(type,samples){if(this.pending.size>=4)throw Error('Local speaker analysis is busy.');if(!this.worker){const worker=new Worker(new URL('./speaker-worker.mjs',import.meta.url));this.worker=worker;worker.on('message',({id,result,error})=>{const entry=this.pending.get(id);if(!entry)return;clearTimeout(entry.timer);this.pending.delete(id);error?entry.reject(Error(error)):entry.resolve(result);});worker.on('error',()=>this.reset());worker.on('exit',()=>{if(this.worker===worker)this.reset();});}
 return new Promise((resolve,reject)=>{const id=randomUUID(),timer=setTimeout(()=>this.reset(),60000);timer.unref?.();this.pending.set(id,{resolve,reject,timer});this.worker.postMessage({id,type,...(samples?{samples:samples.buffer}:{})},samples?[samples.buffer]:[]);});}
 async prepare(){await this.request('prepare');this.ready=true;return {ready:true};}
 async infer(samples){return this.request('infer',samples);}
 reset(){const worker=this.worker;this.worker=null;this.ready=false;for(const p of this.pending.values()){clearTimeout(p.timer);p.reject(Error('Local speaker analysis stopped. Transcript remains available without speaker labels.'));}this.pending.clear();void worker?.terminate();}
 close(){this.reset();}
}
