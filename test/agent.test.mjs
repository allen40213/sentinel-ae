import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync,rmSync,statSync,readFileSync,symlinkSync,writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { openStore } from '../server/store.mjs';
import { executeTool,createRunner,callGemini } from '../server/agent.mjs';
import { createApp } from '../server/index.mjs';

function fixture(t){const directory=mkdtempSync(join(tmpdir(),'sentinel-test-'));const store=openStore(join(directory,'test.sqlite'));t.after(()=>{store.close();rmSync(directory,{recursive:true,force:true});});return {store,directory};}
function enqueue(store,content,chatId='main'){const job=store.save('jobs',{chatId,title:content,status:'queued'});store.save('messages',{chatId,role:'user',content,jobId:job.id});return job;}
async function serverFixture(t,provider){const f=fixture(t);const {app,runner}=createApp({store:f.store,envPath:join(f.directory,'.env.local'),provider});const server=app.listen(0,'127.0.0.1');await new Promise(r=>server.once('listening',r));t.after(()=>new Promise(r=>server.close(r)));const base=`http://127.0.0.1:${server.address().port}`;return {...f,runner,base,request:async(path,body,method='POST',headers={})=>fetch(base+'/api'+path,{method,headers:{'Content-Type':'application/json','X-Sentinel-Client':'1',...headers},...(body?{body:JSON.stringify(body)}:{})})};}
test('memory proposals require a decision, and duplicate decisions cannot duplicate memories',async t=>{
  const f=await serverFixture(t);const proposal=executeTool(f.store,'main','propose_memory',{content:'Prefers short checklists.',reason:'The user asked to remember this.'});
  assert.equal(f.store.list('memories').length,0);
  let response=await f.request(`/approvals/${proposal.id}`,{decision:'approved'});assert.equal(response.status,200);assert.equal(f.store.list('memories').length,1);
  response=await f.request(`/approvals/${proposal.id}`,{decision:'approved'});assert.equal(response.status,409);assert.equal(f.store.list('memories').length,1);
  const denied=executeTool(f.store,'main','propose_memory',{content:'A second preference.',reason:'Proposed.'});
  await f.request(`/approvals/${denied.id}`,{decision:'rejected'});assert.equal(f.store.list('memories').length,1);
});
test('API key is only saved server-side, with restricted permissions, and cannot be read through state',async t=>{
  const f=await serverFixture(t);const fakeKey='AQ.test-only-not-a-real-google-key';
  const response=await f.request('/credentials',{key:fakeKey});assert.equal(response.status,200);
  assert.equal(statSync(join(f.directory,'.env.local')).mode&0o777,0o600);
  assert.equal(readFileSync(join(f.directory,'.env.local'),'utf8'),`GEMINI_API_KEY=${fakeKey}\n`);
  const state=await (await fetch(f.base+'/api/state')).text();assert.equal(state.includes(fakeKey),false);assert.equal(JSON.parse(state).settings.configured,true);
});
test('cross-origin mutations and configuration symlinks are rejected',async t=>{
  const f=await serverFixture(t);
  assert.equal((await f.request('/memories',{content:'Blocked'},'POST',{Origin:'https://example.com'})).status,403);
  const response=await fetch(f.base+'/api/memories',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:'Blocked'})});assert.equal(response.status,403);
  const target=join(f.directory,'other');writeFileSync(target,'preserve me');symlinkSync(target,join(f.directory,'.env.local'));
  assert.equal((await f.request('/credentials',{key:'test-only-not-a-real-key'})).status,400);assert.equal(readFileSync(target,'utf8'),'preserve me');
});
test('queued turns do not see later requests and complete tool signatures are retained for follow-up',async t=>{
  const {store}=fixture(t);const first=enqueue(store,'First request');const second=enqueue(store,'Second request');let calls=0;
  const provider=async({input})=>{
    calls++;
    if(calls===1){assert.equal(JSON.stringify(input).includes('Second request'),false);return {steps:[{type:'thought',signature:'preserved-signature'},{type:'function_call',id:'goal-call',name:'create_goal',arguments:{title:'First goal',description:'A real saved goal',steps:['Take one step']}}]};}
    if(calls===2){assert.ok(input.some(x=>x.type==='function_result'));return {steps:[{type:'model_output',content:[{type:'text',text:'Created your goal.'}]}]};}
    assert.ok(JSON.stringify(input).includes('preserved-signature'));assert.ok(JSON.stringify(input).includes('Second request'));return {steps:[{type:'model_output',content:[{type:'text',text:'Second reply.'}]}]};
  };
  const runner=createRunner(store,()=>({apiKey:'test-only',model:'mock'}),provider);
  await runner.tick();assert.equal(store.get('jobs',first.id).status,'done');assert.equal(store.get('jobs',second.id).status,'queued');assert.equal(store.list('goals').length,1);
  await runner.tick();assert.equal(store.get('jobs',second.id).status,'done');assert.equal(calls,3);
});
test('cancellation prevents tool side effects from a late model response',async t=>{
  const {store}=fixture(t);const job=enqueue(store,'Cancel this task');let finish;
  const provider=()=>new Promise(resolve=>{finish=resolve;});
  const runner=createRunner(store,()=>({apiKey:'test',model:'mock'}),provider);const running=runner.tick();
  store.patch('jobs',job.id,{status:'cancelled'});runner.cancel();
  finish({steps:[{type:'function_call',id:'cancelled-call',name:'create_goal',arguments:{title:'Must not exist',description:'Cancelled',steps:['Nothing']}}]});await running;
  assert.equal(store.list('goals').length,0);assert.equal(store.get('jobs',job.id).status,'cancelled');
});
test('overdue reminders deliver once and completed work persists after reopening',async t=>{
  const {store,directory}=fixture(t);const reminder=store.save('reminders',{chatId:'main',title:'Check your plan',dueAt:new Date(Date.now()-1000).toISOString(),status:'scheduled'});
  const runner=createRunner(store,()=>({}));await runner.tick();await runner.tick();assert.equal(store.get('reminders',reminder.id).status,'delivered');assert.equal(store.list('messages').length,1);
  const reopened=openStore(join(directory,'test.sqlite'));assert.equal(reopened.list('messages')[0].content,'Reminder: Check your plan');reopened.close();
});
test('invalid and unsupported tools cannot create side effects',t=>{
  const {store}=fixture(t);
  assert.throws(()=>executeTool(store,'main','run_shell',{command:'echo no'}),/Unknown tool/);
  assert.throws(()=>executeTool(store,'main','create_goal',{title:'Incomplete'}));
  assert.throws(()=>executeTool(store,'main','schedule_reminder',{title:'Past',due_at:'2020-01-01T00:00:00Z'}),/future/);
  assert.equal(store.list('goals').length,0);assert.equal(store.list('reminders').length,0);
});
test('temporary model overload is reported without blaming or exposing credentials',async t=>{
  t.mock.method(globalThis,'fetch',async()=>({ok:false,status:503}));
  await assert.rejects(callGemini({apiKey:'test-only-key',model:'test',input:'Hello',system:'Test'}),/temporarily busy/);
});

test('system prompt uses the local or configured timezone, not a hardcoded city',async()=>{
  const { userTimeZone }=await import('../server/agent.mjs');
  const saved=process.env.SENTINEL_TIMEZONE;
  try{
    process.env.SENTINEL_TIMEZONE='Europe/Madrid';assert.equal(userTimeZone(),'Europe/Madrid');
    process.env.SENTINEL_TIMEZONE='Not/AZone';assert.equal(userTimeZone(),Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC');
  }finally{if(saved===undefined)delete process.env.SENTINEL_TIMEZONE;else process.env.SENTINEL_TIMEZONE=saved;}
});
