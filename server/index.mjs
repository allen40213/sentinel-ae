import express from 'express';
import {BarrierService} from './barriers.mjs';
import {ReportBroker,addBarrierRoutes} from './access-reports.mjs';
import {SkillCatalog} from './skills.mjs';
import { createServer as createHttpServer } from 'node:http';
import { resolve } from 'node:path';
import { existsSync,readFileSync,writeFileSync,chmodSync,lstatSync,constants } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { z } from 'zod';
import { openStore } from './store.mjs';
import { createRunner,callGemini } from './agent.mjs';
import { MODELS } from './models.mjs';
import { attachVoiceServer,connectLive,liveTools } from './voice.mjs';
import {ModelAccess,specialistRequest} from './inference.mjs';
import { ComputerRuntime,publicTask } from './computer.mjs';
import { ContextCompanion } from './context.mjs';
import { MemoryService,preferenceSchema,localAnswer } from './memory.mjs';
import { MeetingManager } from './meetings.mjs';

const root=fileURLToPath(new URL('../',import.meta.url));
const nonempty=z.string().trim().min(1).max(12000);
const port=Number(process.env.PORT || 4317);
export function createApp({store,provider=callGemini,computer,context,memory,meetings,skills,reportBroker,envPath=resolve(root,'.env.local')}={}) {
  store ||= openStore(resolve(root,'data/sentinel.sqlite'));
  let apiKey=process.env.GEMINI_API_KEY || process.env.GOOGLE_API_KEY || '';
  const savedSettings=()=>store.get('settings','preferences') || {model:process.env.GEMINI_MODEL || 'gemini-3.5-flash-lite',name:'Sentinel'};
  const access=new ModelAccess(()=>apiKey,{
    cache:store.get('inferenceProfiles','current'),onCheck:cache=>store.save('inferenceProfiles',{id:'current',...cache}),
    textProbe:({apiKey,model})=>provider({apiKey,model,input:'Reply with Connected. Do not call tools.',system:'Synthetic connection check.',signal:AbortSignal.timeout(20000)}),
    voiceProbe:async({apiKey,model})=>{
      let session;let expired=false;
      await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>{expired=true;session?.close();reject(Error('Voice setup timed out'));},20000);
        connectLive({apiKey,model,config:{responseModalities:['AUDIO'],tools:[{functionDeclarations:liveTools}]},callbacks:{onmessage:()=>{},onerror:()=>{clearTimeout(timer);reject(Error('Voice setup failed'));},onclose:()=>{}}}).then(value=>{session=value;session.close();clearTimeout(timer);if(!expired)resolve();},()=>{clearTimeout(timer);reject(Error('Voice setup failed'));});
      });
    },
  });
  const config=()=>({apiKey,model:access.models.quick,models:{...access.models},voice:savedSettings().voice||'calm',specialistMode:savedSettings().specialistMode||'local'});
  const request=specialistRequest(config);
  context ||= new ContextCompanion({enabled:false});
  computer ||= new ComputerRuntime(store,config,{context,request});
  memory ||= new MemoryService(store,{answerer:(query,sources)=>{
    if(config().specialistMode==='hosted'&&sources.some(s=>s.kind==='vault')&&!memory.config?.shareWithAgent)throw Error('Vault sharing is disabled.');
    return localAnswer(query,sources,{request});
  }});
  meetings ||= new MeetingManager(store,memory,{request});
  skills ||= new SkillCatalog(store);
  const barriers=new BarrierService(computer,context);
  const runner=createRunner(store,config,provider,{computer,memory,skills,barriers});
  const app=express();
  app.disable('x-powered-by');
  app.use((_req,res,next)=>{res.setHeader('X-Frame-Options','DENY');res.setHeader('Referrer-Policy','no-referrer');next();});
  app.use('/api',(req,res,next)=>{
    const host=(req.headers.host || '').split(':')[0];
    if(!['localhost','127.0.0.1'].includes(host)) return res.status(403).json({error:'Local access only.'});
    res.setHeader('Cache-Control','no-store');
    res.setHeader('X-Content-Type-Options','nosniff');
    if(!['GET','HEAD'].includes(req.method)) {
      const origin=req.headers.origin;
      if(req.headers['x-sentinel-client']!=='1' || (origin&&origin!==`http://${req.headers.host}`)) return res.status(403).json({error:'Request origin not allowed.'});
    }
    next();
  });
  app.use(express.json({limit:'100kb'}));
  addBarrierRoutes(app,barriers,reportBroker||new ReportBroker());
  app.get('/api/state',(_req,res)=>res.json({
    ...Object.fromEntries(['chats','messages','goals','memories','artifacts','jobs','approvals','activity','reminders'].map(k=>[k,store.list(k)])),
    settings:{...savedSettings(),model:'auto',voice:savedSettings().voice||'calm',routing:'automatic',configured:!!apiKey,provider:'Sentinel',specialistMode:config().specialistMode,modelAccess:access.snapshot(),assets:{speech:existsSync(resolve(root,'public/models/meeting/onnx/encoder_model_quantized.onnx'))&&existsSync(resolve(root,'public/models/wake/onnx/encoder_model_quantized.onnx')),speakers:existsSync(resolve(root,'data/models/speaker-embedding/onnx/model_quantized.onnx'))&&existsSync(resolve(root,'data/models/speaker-segmentation/onnx/model.onnx'))}},
    computer:{...computer.statusCache,tasks:store.list('computerTasks').slice(-15).reverse().map(publicTask)},
  }));
  const skillAction=fn=>async(req,res)=>{try{res.json(await fn(req));}catch{res.status(400).json({error:'The skill request could not finish. Check the repository, selected skill, review expiry or network access and try again.'});}};
  app.get('/api/skills',(_req,res)=>res.json({skills:skills.list(),credit:'Powered by Vercel Labs Skills (MIT). Adapted for Sentinel with voice discovery, source review and permission-aware use.'}));
  app.post('/api/skills/search',skillAction(req=>skills.search(req.body.query)));
  app.post('/api/skills/preview',skillAction(req=>skills.preview(req.body.repository,req.body.name)));
  app.post('/api/skills/install',skillAction(req=>skills.install(z.string().uuid().parse(req.body.reviewId))));
  app.post('/api/skills/discard',skillAction(req=>skills.discard(z.string().uuid().parse(req.body.reviewId))));
  app.patch('/api/skills/:id',skillAction(req=>skills.setEnabled(req.params.id,req.body.enabled)));
  app.get('/api/computer' ,async(_req,res,next)=>{try{res.json(await computer.status());}catch(error){next(error);}});
  app.post('/api/computer/reconnect',async(req,res,next)=>{
    if(req.body?.action!=='connect-desktop')return res.status(400).json({error:'Choose Connect desktop in the Computer view.'});
    try{await computer.reconnectDesktop();res.json({connected:computer.statusCache.desktop});}
    catch(error){
      if(error.status===409)return next(error);
      res.status(503).json({error:'The Linux desktop could not reconnect. Check that Docker Desktop is running and the Sentinel workspace is installed. Browser tasks can continue if the browser is connected.'});
    }
  });
  app.get('/api/computer/scene',(_req,res)=>{const {image,...scene}=computer.lastScene||{};res.json(scene);});
  app.get('/api/computer/screen',async(_req,res,next)=>{try{res.type('png').set('Cache-Control','no-store').send(await computer.screenshot());}catch{res.status(503).json({error:'Sentinel’s computer screen is unavailable.'});}});
  const searchInput=z.object({chatId:z.string().min(1),query:z.string().trim().min(1).max(4000)}).strict();
  const resultInput=z.object({chatId:z.string().min(1),searchId:z.string().min(1),position:z.number().int().min(1).max(8)}).strict();
  for(const [action,schema] of [['search',searchInput],['result',resultInput]]){
    app.post('/api/computer/'+action,(req,res)=>{
      const input=schema.safeParse(req.body);
      if(!input.success)return res.status(400).json({error:'Enter search terms or choose a numbered result.'});
      const {chatId,query,searchId,position}=input.data;
      if(!store.get('chats',chatId))return res.status(404).json({error:'Conversation not found.'});
      try{
        const task=action==='search'?computer.startSearch(chatId,query):computer.openResult(chatId,position,searchId);
        res.status(202).json(task);
      }catch(error){res.status(409).json({error:error.message});}
    });
  }
  app.post('/api/computer/tasks',(req,res,next)=>{try{const {goal,chatId}=z.object({goal:nonempty,chatId:z.string()}).parse(req.body);if(!store.get('chats',chatId))return res.status(404).json({error:'Conversation not found.'});res.status(202).json(computer.start(chatId,goal));}catch(error){next(error);}});
  app.post('/api/computer/stop',(req,res)=>{const active=store.list('computerTasks').filter(t=>['queued','running','awaiting_approval'].includes(t.status));for(const task of active)computer.stop(task.id);res.json({stopped:active.length});});
  app.post('/api/context/restore',async(_req,res)=>res.json(await context.restore()));
  app.get('/api/context/status',async(_req,res)=>res.json(await context.status()));
  app.post('/api/context/orb',async(req,res,next)=>{try{const {mode,muted}=z.object({mode:z.enum(['Listening','Speaking','Muted']),muted:z.boolean()}).parse(req.body);res.json(await context.orb(mode,muted));}catch(error){next(error);}});
  app.get('/api/memory/status',(_req,res)=>res.json({vault:memory.status(),preferences:memory.preferences(),planning:store.list('contextNotes').filter(n=>!n.archived),proposals:store.list('approvals').filter(a=>['vault_write','access_preference'].includes(a.type)&&a.status==='pending')}));
  app.get('/api/memory/graph',(_req,res)=>res.json(memory.graph()));
  app.post('/api/meetings/speaker-engine/prepare',async(_req,res,next)=>{try{res.json(await meetings.speakers.runtime.prepare());}catch(e){next(Object.assign(e,{status:503}));}});
  app.get('/api/meetings/speaker-profiles',(_req,res)=>res.json({profiles:meetings.speakers.profiles()}));
  app.post('/api/meetings/speaker-profiles/:profileId/forget',(req,res)=>res.json(meetings.speakers.forget(req.params.profileId)));
  app.post('/api/meetings/:id/speaker-audio',express.raw({type:'application/octet-stream',limit:'400kb'}),async(req,res,next)=>{try{
    const m=meetings.get(req.params.id);if(m.status==='ended'||m.source==='transcript'||!m.speakerTracking)return res.status(409).json({error:'Speaker capture is not active for this meeting.'});
    const clientId=z.string().uuid().parse(req.query.clientId),startMs=z.coerce.number().min(0).max(86400000).parse(req.query.startMs);if(!Buffer.isBuffer(req.body)||req.body.length<3200||req.body.length>384000||req.body.length%2)throw Object.assign(Error('Expected at most twelve seconds of mono 16 kHz PCM16 audio.'),{status:400});
    const samples=new Float32Array(req.body.length/2);for(let i=0;i<samples.length;i++)samples[i]=req.body.readInt16LE(i*2)/32768;
    res.json(await meetings.speakers.audio(m.id,clientId,startMs,samples));
  }catch(e){next(e);}});
  app.patch('/api/meetings/:id/speakers/:speakerId',(req,res)=>res.json(meetings.speakerName(req.params.id,req.params.speakerId,req.body)));
  app.post('/api/meetings/:id/speakers/:speakerId/remember',(req,res)=>res.json(meetings.speakers.remember(req.params.id,req.params.speakerId,req.body)));
  app.patch('/api/meetings/:id/segments/:segmentId/speaker',(req,res)=>res.json(meetings.assignSpeaker(req.params.id,req.params.segmentId,req.body)));
  app.get('/api/meetings',(_req,res)=>res.json({meetings:meetings.list(),vaultConnected:!!memory.config}));
  app.post('/api/meetings',(req,res)=>res.json(meetings.create(req.body)));
  app.get('/api/meetings/:id',(req,res)=>res.json(meetings.detail(req.params.id)));
  app.post('/api/meetings/:id/segments',(req,res)=>res.json(meetings.ingest(req.params.id,req.body)));
  app.post('/api/meetings/:id/control',(req,res)=>res.json(meetings.control(req.params.id,z.enum(['pause','resume','heartbeat']).parse(req.body.action))));
  app.post('/api/meetings/:id/finish',async(req,res,next)=>{try{res.json(await meetings.finish(req.params.id));}catch(e){next(e);}});
  app.post('/api/meetings/:id/analyze',async(req,res,next)=>{try{await meetings.run(req.params.id);res.json(meetings.detail(req.params.id));}catch(e){next(e);}});
  app.post('/api/meetings/:id/export',async(req,res,next)=>{try{res.json(await meetings.export(req.params.id));}catch(e){next(e);}});
  app.patch('/api/meetings/:id/questions/:questionId',(req,res)=>res.json(meetings.question(req.params.id,req.params.questionId,req.body)));
  app.patch('/api/meetings/:id/segments/:segmentId',(req,res)=>res.json(meetings.correct(req.params.id,req.params.segmentId,nonempty.parse(req.body.text))));
  app.post('/api/memory/choose-vault',async(_req,res)=>res.json(await context.chooseVault()));
  app.post('/api/memory/connect',(req,res)=>res.json(memory.connect(req.body)));
  app.post('/api/memory/disconnect',(_req,res)=>res.json(memory.disconnect()));
  app.post('/api/memory/refresh',(_req,res)=>{memory.refresh();res.json(memory.status());});
  app.post('/api/memory/search',(req,res)=>{const input=z.object({query:nonempty,kind:z.enum(['all','vault','conversation','planning']).default('all')}).strict().parse(req.body);res.json(memory.search(input.query,{kind:input.kind}));});
  app.post('/api/memory/recall',async(req,res,next)=>{try{res.json(await memory.recall(z.string().trim().min(1).max(1000).parse(req.body.query)));}catch(error){next(error);}});
  app.post('/api/memory/note',(req,res)=>res.json(memory.read(z.string().max(1000).parse(req.body.path))));
  app.post('/api/memory/propose-note',(req,res)=>{const input=z.object({path:z.string(),content:z.string(),expectedHash:z.string().nullable().default(null)}).strict().parse(req.body);res.json(memory.propose('main',input));});
  app.post('/api/memory/export-profile',(_req,res)=>{if(!memory.config)return res.status(409).json({error:'Choose a vault first.'});const path=memory.config.writeFolder+'/My Sentinel.md';let expectedHash=null;try{expectedHash=memory.read(path).hash;}catch(e){if(e.status!==404)throw e;}res.json(memory.propose('main',{path,content:memory.profileMarkdown(),expectedHash}));});
  app.post('/api/memory/preferences',(req,res)=>res.json(memory.savePreference(req.body)));
  app.patch('/api/memory/preferences/:id',(req,res)=>{const {expectedUpdatedAt,...input}=z.object({...preferenceSchema.shape,expectedUpdatedAt:z.string()}).strict().parse(req.body);res.json(memory.savePreference(input,{id:req.params.id,expectedUpdatedAt}));});
  app.post('/api/memory/preferences/:id/archive', (req,res)=>res.json(store.patch('accessPreferences',req.params.id,{archived:true})));
  app.post('/api/memory/context/:id/archive',(req,res)=>{store.patch('contextNotes',req.params.id,{archived:true});memory.refresh();res.json({ok:true});});
  app.post('/api/memory/conversations/:id/forget',(req,res)=>{store.patch('messages',req.params.id,{forgotten:true});memory.refresh();res.json({ok:true});});
  app.post('/api/settings',(req,res)=>{
    const input=z.object({model:z.literal('auto').optional(),name:z.string().trim().min(1).max(40),voice:z.enum(['calm','warm','bright']).optional(),specialistMode:z.enum(['local','hosted']).optional()}).parse(req.body);
    store.save('settings',{...savedSettings(),...input,id:'preferences'});
    res.json({ok:true});
  });
  app.post('/api/credentials',(req,res)=>{
    const key=z.string().trim().min(20).max(512).regex(/^[a-zA-Z0-9._-]+$/).parse(req.body.key);
    // The user enters the secret themselves. Never return it, log it, or put it in SQLite.
    if(existsSync(envPath)&&(!lstatSync(envPath).isFile()||lstatSync(envPath).isSymbolicLink())) return res.status(400).json({error:'The local configuration must be a regular file.'});
    const lines=existsSync(envPath)?readFileSync(envPath,'utf8').split('\n'):[];
    const next=lines.filter(line=>!/^\s*(GEMINI_API_KEY|GOOGLE_API_KEY)\s*=/.test(line));
    next.push(`GEMINI_API_KEY=${key}`);
    writeFileSync(envPath,next.filter(Boolean).join('\n')+'\n',{mode:0o600,flag:constants.O_WRONLY|constants.O_CREAT|constants.O_TRUNC|constants.O_NOFOLLOW});
    chmodSync(envPath,0o600);
    apiKey=key;access.reset();
    res.json({ok:true});
  });
  app.post('/api/connection-test',async(_req,res)=>{
    if(!apiKey)return res.status(400).json({error:'Add your API key first.'});
    const report=await access.check();res.json({ok:report.status==='ready',...report});
  });
  app.post('/api/chats',(req,res)=>res.json(store.save('chats',{title:z.string().trim().min(1).max(80).parse(req.body.title)})));
  app.post('/api/messages',(req,res)=>{
    const {chatId,content}=z.object({chatId:z.string(),content:nonempty}).parse(req.body);
    if(!store.get('chats',chatId)) return res.status(404).json({error:'Conversation not found.'});
    if(!apiKey) return res.status(409).json({error:'Connect your agent in Settings before sending a message.'});
    if(store.list('jobs').filter(x=>['queued','running'].includes(x.status)).length>=10) return res.status(429).json({error:'Your task queue is full. Let a request finish first.'});
    const job=store.save('jobs',{title:content.slice(0,100),chatId,status:'queued'});
    store.save('messages',{chatId,role:'user',content,jobId:job.id});
    res.status(202).json(job);
    void runner.tick();
  });
  app.post('/api/jobs/:id/cancel',(req,res)=>{
    const job=store.get('jobs',req.params.id);
    if(!job) return res.status(404).json({error:'Task not found.'});
    if(!['queued','running'].includes(job.status)) return res.status(409).json({error:'This task has already stopped.'});
    store.patch('jobs',job.id,{status:'cancelled'});
    if(job.status==='running') runner.cancel();
    res.json({ok:true});
  });
  app.post('/api/approvals/:id',async(req,res,next)=>{
    try{
    const decision=z.enum(['approved','rejected']).parse(req.body.decision);
    const approval=store.get('approvals',req.params.id);
    if(!approval) return res.status(404).json({error:'Approval not found.'});
    if(approval.status!=='pending') return res.status(409).json({error:'This request has already been decided.'});
    if(approval.type==='computer_action')return res.json(await computer.decide(approval.id,decision));
    if(approval.type==='vault_write')return res.json(memory.decide(approval.id,decision));
    if(approval.type==='access_preference'){
      if(decision==='approved')memory.savePreference(approval.preference);
      store.patch('approvals',approval.id,{status:decision});return res.json({ok:true});
    }
    if(decision==='approved') store.save('memories',{content:approval.content,source:'Approved proposal',archived:false});
    store.patch('approvals',approval.id,{status:decision});
    store.save('activity',{title:decision==='approved'?'Memory approved':'Memory declined',detail:approval.content,chatId:approval.chatId});
    res.json({ok:true});
    }catch(error){next(error);}
  });
  app.post('/api/memories',(req,res)=>res.json(store.save('memories',{content:nonempty.parse(req.body.content),source:'Added by you',archived:false})));
  app.patch('/api/memories/:id',(req,res)=>res.json(store.patch('memories',req.params.id,z.object({content:nonempty.optional(),archived:z.boolean().optional()}).parse(req.body))));
  app.post('/api/goals',(req,res)=>{
    const {title,description,steps}=z.object({title:nonempty,description:z.string().max(12000).default(''),steps:z.array(z.string().min(1).max(500)).max(12).default([])}).parse(req.body);
    res.json(store.save('goals',{title,description,steps:steps.map(title=>({title,done:false})),archived:false}));
  });
  app.patch('/api/goals/:id',(req,res)=>res.json(store.patch('goals',req.params.id,z.object({archived:z.boolean().optional(),steps:z.array(z.object({title:z.string().min(1).max(500),done:z.boolean()})).max(12).optional()}).parse(req.body))));
  app.post('/api/reminders',(req,res)=>{
    const {title,dueAt}=z.object({title:nonempty,dueAt:z.string().datetime({offset:true})}).parse(req.body);
    if(new Date(dueAt)<=new Date()) return res.status(400).json({error:'Choose a future time.'});
    res.json(store.save('reminders',{title,dueAt,chatId:'main',status:'scheduled'}));
  });
  app.patch('/api/reminders/:id',(req,res)=>res.json(store.patch('reminders',req.params.id,{status:z.literal('cancelled').parse(req.body.status)})));
  app.patch('/api/artifacts/:id',(req,res)=>res.json(store.patch('artifacts',req.params.id,{archived:z.boolean().parse(req.body.archived)})));
  app.get('/setup',(_req,res)=>res.sendFile(resolve(root,'public/setup.html')));
  app.use((req,res,next)=>/^\/(data|server|test|work|\.env)(\/|\.|$)/.test(req.path)?res.sendStatus(404):next());
  app.use('/api',(_req,res)=>res.status(404).json({error:'API route not found.'}));
  app.use((err,_req,res,_next)=>res.status(err instanceof z.ZodError?400:err.status||500).json({error:err instanceof z.ZodError?'Please check the form fields.':err.status?err.message:'The request could not be completed.'}));
  return {app,store,runner,computer,context,memory,meetings,skills,barriers,voiceConfig:config,modelAccess:access};
}

if(process.argv[1]===fileURLToPath(import.meta.url)) {
  const {app,store,runner,computer,context,memory,meetings,skills,barriers,voiceConfig}=createApp({context:new ContextCompanion()});
  for(const job of store.list('jobs').filter(x=>x.status==='running')) store.patch('jobs',job.id,{status:'failed',error:'The server restarted during this request. Review saved changes before starting again.'});
  if(process.env.NODE_ENV==='production') {
    app.use(express.static(resolve(root,'dist')));
    app.get('/{*path}',(_req,res)=>res.sendFile(resolve(root,'dist/index.html')));
  } else {
    const {createServer}=await import('vite');
    const vite=await createServer({server:{middlewareMode:true},appType:'spa'});
    app.use(vite.middlewares);
  }
  const server=createHttpServer(app);
  memory.start();
  meetings.start();
  const stopVoice=attachVoiceServer(server,{store,getConfig:voiceConfig,computer,context,memory,skills,barriers});
  server.listen(port,'127.0.0.1',()=>console.log(`Sentinel AE is ready at http://127.0.0.1:${port}`));
  const interval=setInterval(()=>void runner.tick(),1500);
  void runner.tick();
  void computer.status();
  let stopping=false;
  const stop=()=>{if(stopping)return;stopping=true;clearInterval(interval);runner.cancel();stopVoice();context.close();meetings.close();memory.close();void computer.close().finally(async()=>{await skills.close();server.close(()=>{store.close();process.exit(0);});});};
  process.on('SIGINT',stop);process.on('SIGTERM',stop);
}
