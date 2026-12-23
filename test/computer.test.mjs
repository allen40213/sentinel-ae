import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync,rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { EventEmitter } from 'node:events';
import { openStore } from '../server/store.mjs';
import { ComputerRuntime,publicUrl,isPrivateAddress } from '../server/computer.mjs';
import { executeAgentTool,toolDeclarations } from '../server/agent.mjs';
import { serveVoice } from '../server/voice.mjs';
import { voiceCommand } from '../src/wake-phrase.mjs';

function fixture(t){
  const dir=mkdtempSync(join(tmpdir(),'sentinel-computer-'));const store=openStore(join(dir,'test.sqlite'));
  const runtime=new ComputerRuntime(store,()=>({}),{planner:async()=>({action:'finish',summary:'Fixture action verified.'}),verifier:async()=>({result:'confirmed',basis:'text',evidence:['fixture']})});
  let clicks=0;
  const element={isConnected:true,value:'',outerHTML:'<button>Save fixture</button>',innerText:'Save fixture',getAttribute:()=>null};
  const handle={evaluate:async fn=>fn(element),getAttribute:async()=>null,click:async()=>{clicks++;},fill:async value=>{element.value=value;},inputValue:async()=>element.value};
  const page={url:()=> 'https://fixture.example/',keyboard:{press:async()=>{}},mouse:{wheel:async()=>{}}};
  runtime.browser=async()=>page;runtime.observe=async()=>({url:page.url(),nodes:[],revision:1,source:'fixture',clicks});runtime.screenshot=async()=>Buffer.from('fixed fixture screen');
  runtime.refs.set('1:1',{handle,node:{role:'button',name:'Save fixture'},url:page.url(),captured:Date.now()});
  t.after(async()=>{await runtime.queue;await runtime.close();store.close();rmSync(dir,{recursive:true,force:true});});
  return {store,runtime,element,clicks:()=>clicks};
}
async function pending(f){
  const task=f.store.save('computerTasks',{chatId:'main',status:'running',goal:'Save synthetic fixture',steps:0});
  f.runtime.controllers.set(task.id,new AbortController());f.runtime.histories.set(task.id,[]);
  const result=await f.runtime.perform({action:'click',ref:'1:1'},{taskId:task.id});
  f.store.patch('computerTasks',task.id,{status:'awaiting_approval',approvalId:result.approvalId});
  return {task,...result};
}
test('computer inputs require approval and an approval dispatches only once',async t=>{
  const f=fixture(t),p=await pending(f);assert.equal(f.clicks(),0);assert.equal(p.approvalRequired,true);
  await f.runtime.decide(p.approvalId,'approved');await f.runtime.queue;
  assert.equal(f.clicks(),1);assert.equal(f.store.get('approvals',p.approvalId).status,'approved');
  await assert.rejects(f.runtime.decide(p.approvalId,'approved'),/no longer/);assert.equal(f.clicks(),1);
});
test('changed target and expired approval cannot dispatch an input',async t=>{
  const f=fixture(t),p=await pending(f);f.element.outerHTML='<button>Delete account</button>';
  await assert.rejects(f.runtime.decide(p.approvalId,'approved'),/changed|expired/);assert.equal(f.clicks(),0);
  f.runtime.controllers.clear();f.store.patch('computerTasks',p.task.id,{status:'paused'});
  const p2=await pending(f);f.store.patch('approvals',p2.approvalId,{expiresAt:'2000-01-01T00:00:00Z'});
  await assert.rejects(f.runtime.decide(p2.approvalId,'approved'),/changed|expired/);assert.equal(f.clicks(),0);
});
test('stop during model planning prevents a late action from being dispatched',async t=>{
  const f=fixture(t);let finish,started;const beginning=new Promise(resolve=>{started=resolve;});
  f.runtime.planner=()=>{started();return new Promise(resolve=>{finish=resolve;});};
  const task=f.runtime.start('main','Do a synthetic action');await beginning;f.runtime.stop(task.id);
  finish({action:'click',ref:'1:1'});await f.runtime.queue;
  assert.equal(f.clicks(),0);assert.equal(f.runtime.task(task.id).status,'cancelled');assert.equal(f.store.list('approvals').length,0);
});
test('restart pauses uncertain work instead of replaying it',t=>{
  const f=fixture(t);const task=f.store.save('computerTasks',{chatId:'main',status:'running',goal:'Uncertain action'});
  new ComputerRuntime(f.store,()=>({}));assert.equal(f.store.get('computerTasks',task.id).status,'paused');assert.equal(f.clicks(),0);
});
test('browser navigation blocks private destinations and credential-bearing URLs',async()=>{
  for(const url of ['http://127.0.0.1/','http://[::1]/','http://169.254.169.254/','http://192.168.1.2/','http://host.docker.internal/','file:///etc/passwd','https://user:secret@example.com/'])await assert.rejects(publicUrl(url),/public|Private/);
  await assert.rejects(publicUrl('https://rebound.example/',async()=>[{address:'10.0.0.1'}]),/Private/);
  assert.equal(await publicUrl('https://public.example/',async()=>[{address:'93.184.216.34'}]),'https://public.example/');
  assert.equal(isPrivateAddress('172.16.0.1'),true);
});
test('worker has no arbitrary shell action and task tools are conversation scoped',async t=>{
  const f=fixture(t);await assert.rejects(f.runtime.perform({action:'run_shell',command:'echo unsafe'}));
  await assert.rejects(f.runtime.perform({action:'open',url:'https://example.com',command:'unexpected field'}));
  const task=f.store.save('computerTasks',{chatId:'other',status:'done',goal:'Private task'});
  await assert.rejects(executeAgentTool(f.store,'main','get_task_status',{task_id:task.id},{computer:f.runtime}),/not found/);
  assert.ok(toolDeclarations.some(t=>t.name==='search_web'));assert.ok(toolDeclarations.some(t=>t.name==='start_computer_task'));
  assert.equal(toolDeclarations.some(t=>/approve/.test(t.name)),false);
});
test('voice delegates computer work immediately and receives actual completion updates',async t=>{
  const f=fixture(t);class Socket extends EventEmitter{readyState=1;messages=[];send(s){this.messages.push(JSON.parse(s));}close(){this.readyState=3;this.emit('close');}}
  const socket=new Socket(),computer=new EventEmitter();let callbacks,toolResponses=[],clientTurns=[];
  computer.start=(_chatId,goal)=>({id:'delegated',status:'queued',goal});
  const call=serveVoice(socket,{store:f.store,chatId:'main',getConfig:()=>({apiKey:'test-only'}),computer,connect:async options=>{callbacks=options.callbacks;return {sendClientContent:v=>clientTurns.push(v),sendToolResponse:v=>toolResponses.push(v),close(){}};}});
  await call.ready;try{
  await callbacks.onmessage({toolCall:{functionCalls:[{id:'call-1',name:'start_computer_task',args:{goal:'Inspect the current screen'}}]}});
  assert.equal(toolResponses[0].functionResponses[0].response.result.status,'queued');assert.ok(socket.messages.some(m=>m.type==='ready'));
  await callbacks.onmessage({serverContent:{turnComplete:true}});
  computer.emit('task',{id:'delegated',chatId:'main',status:'done',result:'Observed the fixture screen.'});
  assert.ok(clientTurns.some(turn=>JSON.stringify(turn).includes('Observed the fixture screen.')));
  assert.ok(socket.messages.some(m=>m.type==='task_update'));
  }finally{call.stop();}
});
test('natural hang-up requests end a call without interpreting a negative as a command',()=>{
  assert.equal(voiceCommand('No, can you hang up?'),'end');assert.equal(voiceCommand('Please end the call.'),'end');assert.equal(voiceCommand("Don't hang up"),null);assert.equal(voiceCommand('Explain how to hang up'),null);
});
test('spoken action approval is bound to the action presented in that call',async t=>{
  const f=fixture(t);class Socket extends EventEmitter{readyState=1;send(){}close(){this.readyState=3;this.emit('close');}}
  const computer=new EventEmitter();let callbacks,decisions=[];
  computer.decide=async(...args)=>{decisions.push(args);};
  const call=serveVoice(new Socket(),{store:f.store,chatId:'main',getConfig:()=>({apiKey:'test-only'}),computer,connect:async options=>{callbacks=options.callbacks;return {sendClientContent(){},close(){}};}});
  await call.ready;try{
    await callbacks.onmessage({serverContent:{inputTranscription:{text:'approve action',finished:true}}});assert.equal(decisions.length,0);
    await callbacks.onmessage({serverContent:{turnComplete:true}});
    computer.emit('task',{id:'task',chatId:'main',status:'awaiting_approval',approvalId:'exact-action',progress:'Activate Save fixture.'});
    await callbacks.onmessage({serverContent:{inputTranscription:{text:'approve action',finished:true}}});
    assert.deepEqual(decisions,[['exact-action','approved']]);
  }finally{call.stop();}
});
test('page-supplied aria-expanded cannot skip approval for a real button',async t=>{
  const f=fixture(t);f.runtime.refs.set('1:1',{...f.runtime.refs.get('1:1'),node:{role:'button',name:'Submit claim',expanded:'false'}});
  const p=await pending(f);assert.equal(p.approvalRequired,true);assert.equal(f.clicks(),0);
});
test('plain links navigate directly without running page click handlers',async t=>{
  const f=fixture(t),page=await f.runtime.browser();const visited=[];page.goto=async url=>{visited.push(url);};page.title=async()=>'Fixture';
  f.runtime.refs.set('1:2',{handle:{evaluate:async fn=>fn({isConnected:true}),getAttribute:async()=>null,click:async()=>{throw Error('click must not run');}},node:{tag:'a',role:'a',name:'Read more',href:'https://93.184.216.34/next'},url:page.url(),captured:Date.now()});
  const task=f.store.save('computerTasks',{chatId:'main',status:'running',goal:'Follow a link'});
  const result=await f.runtime.perform({action:'click',ref:'1:2'},{taskId:task.id});
  assert.deepEqual(visited,['https://93.184.216.34/next']);assert.equal(result.approvalRequired,undefined);assert.equal(f.clicks(),0);
});
test('a real link still needs approval after the planner sees the work window',async t=>{
  const f=fixture(t),page=await f.runtime.browser();
  f.runtime.refs.set('1:2',{...f.runtime.refs.get('1:1'),node:{tag:'a',role:'link',name:'More',href:'https://93.184.216.34/next'},url:page.url()});
  const task=f.store.save('computerTasks',{chatId:'main',status:'running',goal:'Follow a link'});
  f.runtime.hostTasks.add(task.id);
  const result=await f.runtime.perform({action:'click',ref:'1:2'},{taskId:task.id});
  assert.equal(result.approvalRequired,true);assert.equal(f.clicks(),0);
  assert.equal(f.runtime.hostTasks.has(task.id),true);
  f.runtime.stop(task.id);
  assert.equal(f.runtime.hostTasks.has(task.id),false);
});
test('after the work window is shared, opening an address needs approval',async t=>{
  const f=fixture(t);const task=f.store.save('computerTasks',{chatId:'main',status:'running',goal:'Look something up'});
  f.runtime.hostTasks.add(task.id);
  const result=await f.runtime.perform({action:'open',url:'https://public.example/?q=secret'},{taskId:task.id});
  assert.equal(result.approvalRequired,true);assert.match(result.description,/review the address/);
  f.runtime.hostTasks.delete(task.id);
});
test('a new search closes only the earlier search tab, never one an active task is using',async t=>{
  const f=fixture(t);const pages=[];f.runtime.searchRequest=async()=>({ok:false});
  const makePage=()=>{const p={closed:false,isClosed(){return this.closed;},close:async function(){this.closed=true;},setDefaultTimeout(){},goto:async()=>{},evaluate:async()=>[{title:'First second third result',url:'https://93.184.216.34/',snippet:'Fixture'}]};pages.push(p);return p;};
  f.runtime.context={newPage:async()=>makePage()};f.runtime.backgroundBrowser=f.runtime.browser=async()=>f.runtime.page;
  await f.runtime.searchBrowser('first');await f.runtime.searchBrowser('second');
  assert.equal(pages[0].closed,true,'idle earlier search tab is closed');
  f.store.save('computerTasks',{chatId:'main',kind:'computer',status:'awaiting_approval',goal:'Pending action'});
  await f.runtime.searchBrowser('third');
  assert.equal(pages[1].closed,false,'tab is kept while a task awaits approval');
});

test("public feed search works without any workspace and keeps the current tab",async t=>{
  const {runtime}=fixture(t);
  const original=runtime.page={};
  let calls=0;
  runtime.browser=async()=>{calls++;throw Error("Offline");};
  runtime.searchRequest=async()=>new Response("<rss><item><title>Example public result</title><link>https://93.184.216.34/news</link><description>Example</description></item></rss>");
  const result=await runtime.searchBrowser("example");
  assert.equal(result.sources[0].title,"Example public result");assert.equal(calls,0);assert.equal(runtime.page,original);
});

function fakeSession(standalone){
  const connection=new EventEmitter();
  let up=true;
  connection.isConnected=()=>up;
  connection.close=async()=>{up=false;connection.emit("disconnected");};
  return {connection,standalone,page:{isClosed:()=>false},context:{},searchPage:null};
}

test("an unavailable configured desktop falls back locally, preserves the browser and reconnects explicitly",async t=>{
  const {runtime}=fixture(t);
  delete runtime.browser;
  runtime.desktopConfigured=()=>true;
  let attempts=0;
  const browser=fakeSession(true),desktop=fakeSession(false);
  runtime.standaloneSession=async()=>browser;
  runtime.desktopSession=async explicit=>{attempts++;if(!explicit)throw Error("Offline");return desktop;};
  runtime.guest=async()=>({health:async()=>true});
  const [a,b]=await Promise.all([runtime.status(),runtime.status()]);
  assert.ok(a.ready&&b.ready);assert.equal(a.desktop,false);assert.equal(a.canReconnect,true);assert.equal(attempts,1);
  assert.equal(await runtime.browser(),browser.page);
  const status=await runtime.reconnectDesktop();
  assert.equal(status.desktop,true);assert.equal(await runtime.browser(),desktop.page);
  assert.ok(browser.connection.isConnected());
  await desktop.connection.close();
  assert.equal(runtime.statusCache.ready,false);
  assert.equal(await runtime.browser(),browser.page);
});

test("reconnect cannot take an active or pending task off its workspace",async t=>{
  const {runtime,store}=fixture(t);
  runtime.desktopConfigured=()=>true;
  const task=store.save("computerTasks",{status:"queued",kind:"computer"});
  for(const status of ["queued","running","awaiting_approval"]){
    store.patch("computerTasks",task.id,{status});
    await assert.rejects(runtime.reconnectDesktop(),/Finish or stop/);
  }
});

test("an approval cannot move to a different browser after a disconnect",async t=>{
  const f=fixture(t),p=await pending(f);
  const replacement={...await f.runtime.browser()};
  f.runtime.browser=async()=>replacement;
  await assert.rejects(f.runtime.decide(p.approvalId,"approved"),/changed|expired/);
  assert.equal(f.clicks(),0);
  assert.equal(f.store.get("approvals",p.approvalId).status,"expired");
});

test("failed reconnect keeps a working browser and does not expose the failure details",async t=>{
  const {runtime}=fixture(t);delete runtime.browser;
  runtime.desktopConfigured=()=>true;
  const fallback=fakeSession(true);
  runtime.standaloneSession=async()=>fallback;
  runtime.desktopSession=async()=>{throw Error("internal-service-details");};
  await runtime.status();
  await assert.rejects(runtime.reconnectDesktop());
  assert.equal(await runtime.browser(),fallback.page);
  assert.doesNotMatch(runtime.statusCache.message,/internal-service-details/);
});
