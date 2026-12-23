import {randomUUID,createHash} from 'node:crypto';
import {z} from 'zod';
import {advice} from './barriers.mjs';

const repo=z.string().regex(/^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}\/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}$/);
const report=z.object({
  method:z.enum(['github','compose','email']),
  destination:z.string().trim().min(1).max(160),
  title:z.string().trim().min(1).max(140).regex(/^[^\r\n]+$/),
  body:z.string().trim().min(1).max(4000)
}).strict();
const hash=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex');
const fail=message=>{throw Object.assign(Error(message),{status:400});};
const secret=/(?:github_pat_|gh[pousr]_|AIza[\w-]{20}|sk-[a-zA-Z0-9_-]{18}|bearer\s+\S+|(?:password|api[_ -]?key|token)\s*[:=]\s*\S+|-----BEGIN .*PRIVATE KEY|file:\/\/|\/Users\/|[\u202a-\u202e\u2066-\u2069])/i;

export class ReportBroker {
  constructor({token=process.env.SENTINEL_REPORT_TOKEN,targets=process.env.SENTINEL_REPORT_REPOS||'',request=fetch,now=Date.now}={}){
    this.token=token;this.targets=token?targets.split(',').map(s=>s.trim()).filter(s=>repo.safeParse(s).success):[];
    this.request=request;this.now=now;this.pending=new Map();this.uncertain=new Set();
  }
  check(input){
    const data=report.parse(input);
    if(secret.test(data.body+'\n'+data.title))fail('Remove possible credentials, private paths or hidden direction marks before sharing.');
    if(data.method==='email'){
      if(!/^[a-z0-9._+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+$/i.test(data.destination))fail('Enter one verified email address.');
    }else if(!repo.safeParse(data.destination).success)fail('Enter the verified GitHub owner/repository.');
    if(data.method==='github'&&!this.targets.includes(data.destination))fail('Direct posting is unavailable for that repository.');
    if(data.method==='github'&&this.uncertain.has(hash(data)))fail('Check the repository first. This submission may already exist.');
    return data;
  }
  review(input){
    const payload=this.check(input),id=randomUUID(),expires=this.now()+120000;
    for(const [key,p] of this.pending)if(p.expires<=this.now())this.pending.delete(key);
    if(this.pending.size>=10)fail('Close previous reviews or wait two minutes.');
    const timer=setTimeout(()=>this.pending.delete(id),120000);timer.unref();
    this.pending.set(id,{payload,expires,timer});
    return {id,expires,payload};
  }
  cancel(id){const old=this.pending.get(id);if(old)clearTimeout(old.timer);this.pending.delete(id);}
  async approve({id,payload,decision}){
    const pending=this.pending.get(id);
    this.cancel(id);
    if(!pending||decision!=='approve'||pending.expires<=this.now()||hash(payload??null)!==hash(pending.payload))
      fail('Report changed, canceled or expired. Review it again.');
    const {method,destination,title,body}=this.check(pending.payload);
    if(method!=='github'){
      const url=method==='compose'?'https://github.com/'+destination+'/issues/new?title=':'mailto:'+destination+'?subject=';
      return {draft:url+encodeURIComponent(title)+'&body='+encodeURIComponent(body)};
    }
    const key=hash(pending.payload);
    this.uncertain.add(key);
    try{
      const response=await this.request('https://api.github.com/repos/'+destination+'/issues',{
        method:'POST',redirect:'error',signal:AbortSignal.timeout(15000),
        headers:{Authorization:'Bearer '+this.token,Accept:'application/vnd.github+json','Content-Type':'application/json'},
        body:JSON.stringify({title,body})
      });
      if(response.status===201){
        const receipt=await response.json();
        const url='https://github.com/'+destination+'/issues/'+receipt.number;
        if(Number.isSafeInteger(receipt.number)&&receipt.number>0&&receipt.html_url===url&&receipt.title===title&&receipt.body?.replaceAll('\r\n','\n')===body.replaceAll('\r\n','\n'))
          return {sent:true,url};
      }
      if([400,401,403,404,410,422,429].includes(response.status)){
        this.uncertain.delete(key);
        return {sent:false,message:'GitHub rejected the issue. Check repository access, permissions and issue settings before another review.'};
      }
    }catch{/* Do not log provider errors or retry uncertain writes. */}
    return {sent:false,message:'Delivery uncertain. Check the issue list before taking any further action. Sentinel will not retry.'};
  }
}

export function addBarrierRoutes(app,barriers,broker){
  const route=fn=>async(req,res,next)=>{
    try{res.json(await fn(req.body));}
    catch(error){if(error.status===400||error instanceof z.ZodError)return next(error);
      res.status(409).json({error:'Inspection unavailable. Open a page in Sentinel’s browser or bind a readable Mac window during a call. You can still describe a barrier.'});}
  };
  app.post('/api/access/options',route(()=>({targets:broker.targets,manual:[advice('keyboard'),advice('manual')],recent:barriers.recent()})));
  app.post('/api/access/scan',route(({source})=>barriers.scan(z.enum(['browser','mac']).parse(source))));
  app.post('/api/access/review',route(data=>broker.review(data)));
  app.post('/api/access/cancel',route(({id})=>{broker.cancel(id);return {canceled:true};}));
  app.post('/api/access/approve',route(data=>broker.approve(data)));
}
