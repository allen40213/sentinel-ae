import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync,mkdirSync,writeFileSync,readFileSync,rmSync,symlinkSync,renameSync,existsSync,readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { EventEmitter } from 'node:events';
import { openStore } from '../server/store.mjs';
import { MemoryService } from '../server/memory.mjs';
import { executeMemoryTool } from '../server/memory-tools.mjs';
import { systemPrompt,createRunner } from '../server/agent.mjs';
import { serveVoice } from '../server/voice.mjs';
import { createApp } from '../server/index.mjs';

function fixture(t,options={}){
  const directory=mkdtempSync(join(tmpdir(),'sentinel-memory-')),vault=join(directory,'Vault');mkdirSync(vault);mkdirSync(join(vault,'Training'));mkdirSync(join(vault,'Private'));
  writeFileSync(join(vault,'Training','Applications.md'),'# Application review\n\nIf a document is missing, save the application as a draft and ask the supervisor.\n\n## Unresolved\nWho covers the review when the supervisor is absent?');
  writeFileSync(join(vault,'Private','Excluded.md'),'The private zebra note must not appear.');
  const store=openStore(join(directory,'test.sqlite')),memory=new MemoryService(store,options);
  t.after(()=>{memory.close();store.close();rmSync(directory,{recursive:true,force:true});});
  const connect=(extra={})=>memory.connect({path:vault,folders:['Training'],writeFolder:'Sentinel',shareWithAgent:false,...extra});
  return {directory,vault,store,memory,connect};
}
test('vault indexing respects selected folders, ignores links and hidden files, follows edits and deletions',t=>{
  const f=fixture(t);writeFileSync(join(f.vault,'Training','.hidden.md'),'hidden zebra');symlinkSync(join(f.vault,'Private','Excluded.md'),join(f.vault,'Training','Linked.md'));
  f.connect();assert.equal(f.memory.status().noteCount,1);assert.equal(f.memory.search('private zebra').results.length,0);
  assert.match(f.memory.search('missing documents').results[0].excerpt,/save the application/);
  writeFileSync(join(f.vault,'Training','Applications.md'),'# Updated\n\nCall the accessibility coordinator about magnification.');
  assert.equal(f.memory.search('missing document').results.length,0);assert.equal(f.memory.search('magnification').results.length,1);
  renameSync(join(f.vault,'Training','Applications.md'),join(f.vault,'Training','Updated.md'));
  assert.equal(f.memory.search('magnification').results[0].source,'Training/Updated.md');
  rmSync(join(f.vault,'Training','Updated.md'));assert.equal(f.memory.search('magnification').results.length,0);
});
test('vault reads reject traversal, outside scope and replacement of the connected root',t=>{
  const f=fixture(t);f.connect();assert.throws(()=>f.memory.read('../Private/Excluded.md'));assert.throws(()=>f.memory.read('Private/Excluded.md'),/outside/);
  const moved=f.vault+'-moved';renameSync(f.vault,moved);mkdirSync(f.vault);mkdirSync(join(f.vault,'Training'));writeFileSync(join(f.vault,'Training','Applications.md'),'replacement');
  assert.throws(()=>f.memory.read('Training/Applications.md'),/location changed/);assert.equal(f.memory.search('application').results.length,0);assert.ok(f.memory.status().error);
});
test('vault contents are blocked from hosted tools unless explicitly enabled and disconnect clears retrieval',t=>{
  const f=fixture(t);f.connect();assert.equal(executeMemoryTool(f.memory,f.store,'main','search_vault',{query:'missing'}).sharingAllowed,false);
  assert.equal(f.memory.search('missing',{forAgent:true}).results.length,0);
  f.connect({shareWithAgent:true});assert.equal(executeMemoryTool(f.memory,f.store,'main','search_vault',{query:'missing'}).results.length,1);
  f.memory.disconnect();assert.equal(f.memory.search('missing').results.length,0);assert.ok(existsSync(join(f.vault,'Training','Applications.md')));
});
test('reviewed writes are scoped, exactly once, version checked and preserve previous revisions',t=>{
  const f=fixture(t);f.connect();assert.throws(()=>f.memory.propose('main',{path:'Training/Edit.md',content:'No'}),/configured/);
  const a=f.memory.propose('main',{path:'Sentinel/Questions.md',content:'# Questions\n\nWho reviews incomplete cases?'});
  assert.equal(existsSync(join(f.vault,'Sentinel')),false);f.memory.decide(a.id,'approved');assert.match(readFileSync(join(f.vault,a.path),'utf8'),/Who reviews/);
  assert.throws(()=>f.memory.decide(a.id,'approved'),/no longer/);
  const original=f.memory.read(a.path),update=f.memory.propose('main',{path:a.path,content:'# Resolved\n\nAsk the supervisor.',expectedHash:original.hash});
  writeFileSync(join(f.vault,a.path),'External edit');assert.throws(()=>f.memory.decide(update.id,'approved'),/changed/);assert.equal(readFileSync(join(f.vault,a.path),'utf8'),'External edit');
  const fresh=f.memory.propose('main',{path:a.path,content:'Reviewed new text',expectedHash:f.memory.read(a.path).hash});f.memory.decide(fresh.id,'approved');
  const revision=readdirSync(join(f.vault,'Sentinel')).find(n=>n.endsWith('.sentinel-revision'));assert.equal(readFileSync(join(f.vault,'Sentinel',revision),'utf8'),'External edit');
  assert.equal(f.memory.search('External edit').results.length,0);
});
test('declines, expiry, competing locks and symlink output cannot write',t=>{
  const f=fixture(t);f.connect();const a=f.memory.propose('main',{path:'Sentinel/Test.md',content:'Test content'});f.memory.decide(a.id,'rejected');assert.equal(existsSync(join(f.vault,'Sentinel')),false);
  const b=f.memory.propose('main',{path:'Sentinel/Test.md',content:'Test content'});f.store.patch('approvals',b.id,{expiresAt:0});assert.throws(()=>f.memory.decide(b.id,'approved'),/changed/);
  mkdirSync(join(f.vault,'Sentinel'));const c=f.memory.propose('main',{path:'Sentinel/Test.md',content:'Test content'});const lock=join(f.vault,'Sentinel','Test.md.sentinel-lock');writeFileSync(lock,'other writer');
  assert.throws(()=>f.memory.decide(c.id,'approved'),/edited/);assert.equal(readFileSync(lock,'utf8'),'other writer');rmSync(lock);
  rmSync(join(f.vault,'Sentinel'),{recursive:true});symlinkSync(join(f.vault,'Private'),join(f.vault,'Sentinel'));assert.throws(()=>f.memory.decide(c.id,'approved'),/Linked/);assert.equal(existsSync(join(f.vault,'Private','Test.md')),false);
});
test('recall spans old conversations and imported planning, with source attribution and exclusions',t=>{
  const f=fixture(t);f.store.save('chats',{id:'older',title:'Earlier training'});const old=f.store.save('messages',{chatId:'older',role:'user',content:'For Citrix onboarding, give me headings before details.'});
  for(let i=0;i<40;i++)f.store.save('messages',{chatId:'main',role:'assistant',content:'Unrelated recent message '+i});
  f.store.save('contextNotes',{title:'Planning decisions',sourceLabel:'User-authorized planning summary',content:'Citrix access is a target, not a verified capability.'});
  const result=executeMemoryTool(f.memory,f.store,'main','recall_conversations',{query:'Citrix'});assert.equal(result.results.length,2);assert.equal(result.results.find(s=>s.kind==='conversation').role,'user');
  f.store.patch('messages',old.id,{forgotten:true});assert.equal(f.memory.search('Citrix',{kind:'conversation'}).results.length,0);
});
test('reading-order recall does not match ready greetings and long messages remain searchable',t=>{
  const f=fixture(t);f.store.save('messages',{chatId:'main',role:'assistant',content:'I am ready whenever you are ready.'});
  f.store.save('contextNotes',{title:'Reading preferences',content:'Choose the reading order of headings and actions.'});
  assert.equal(f.memory.search('reading order').results.length,1);
  f.store.save('messages',{chatId:'main',role:'user',content:'Long discussion. '.repeat(1000)+'Unique capybara requirement.'});
  assert.match(f.memory.search('capybara').results[0].excerpt,/capybara/);
});
test('conversation recall remains available when many vault passages match the same words',t=>{
  const f=fixture(t);
  for(let i=0;i<110;i++)writeFileSync(join(f.vault,'Training',`Topic ${i}.md`),'# Magnification\n\nMagnification settings.');
  f.store.save('messages',{chatId:'main',role:'user',content:'For magnification, use the preference we discussed during training.'});f.connect();
  const result=f.memory.search('magnification',{kind:'conversation',forAgent:true});assert.equal(result.results.length,1);assert.equal(result.results[0].kind,'conversation');
});
test('confirmed profile is reviewable and stale edits cannot replace newer preferences',t=>{
  const f=fixture(t);const p=f.memory.savePreference({category:'Reading order',scope:'Training',content:'Read actions before background.'});assert.match(systemPrompt(f.store),/Read actions before background/);
  assert.throws(()=>f.memory.savePreference({category:'Reading order',scope:'Training',content:'Overwrite'},{id:p.id,expectedUpdatedAt:'old'}),/changed/);
  const proposal=executeMemoryTool(f.memory,f.store,'main','propose_access_preference',{category:'Communication',scope:'General',content:'Ask one question at a time.'});assert.equal(proposal.status,'pending');assert.equal(f.memory.preferences().length,1);
  f.store.patch('accessPreferences',p.id,{archived:true});assert.equal(f.memory.preferences().length,0);assert.equal(systemPrompt(f.store).includes('Read actions before background'),false);
});
test('local answers cannot invent quotations, and source edits invalidate an in-flight answer',async t=>{
  let finish;const f=fixture(t,{answerer:()=>new Promise(r=>finish=r)});f.connect();
  let pending=f.memory.recall('missing document');finish({quotes:[{id:'S1',text:'Invented procedure and imaginary permission.'}]});let result=await pending;assert.equal(result.quotes.length,0);assert.match(result.answer,/do not establish/);
  pending=f.memory.recall('missing document');writeFileSync(join(f.vault,'Training','Applications.md'),'Changed during recall');finish({quotes:[]});await assert.rejects(pending,/source changed/);
});
test('API exposes local recall without a model key and rejects cross-origin vault changes',async t=>{
  const f=fixture(t);const {app}=createApp({store:f.store,memory:f.memory});const server=app.listen(0,'127.0.0.1');await new Promise(r=>server.once('listening',r));t.after(()=>new Promise(r=>server.close(r)));const base=`http://127.0.0.1:${server.address().port}`;
  const post=(path,body,headers={})=>fetch(base+'/api/memory'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Sentinel-Client':'1',...headers},body:JSON.stringify(body)});
  assert.equal((await post('/connect',{path:f.vault,folders:['Training']},{Origin:'https://example.com'})).status,403);
  assert.equal((await post('/connect',{path:f.vault,folders:['Training']})).status,200);
  const results=await (await post('/search',{query:'missing'})).json();assert.equal(results.results.length,1);
  const exportResponse=await post('/export-profile',{});assert.equal(exportResponse.status,200);assert.equal((await exportResponse.json()).type,'vault_write');
});
test('voice recalls old conversations and only saves a preference after presentation and the exact command',async t=>{
  const f=fixture(t);f.store.save('messages',{chatId:'older',role:'user',content:'My preferred navigation starts with headings.'});
  class Socket extends EventEmitter{readyState=1;send(){}close(){this.readyState=3;}}
  let callbacks;const responses=[];const socket=new Socket();const call=serveVoice(socket,{store:f.store,memory:f.memory,chatId:'main',getConfig:()=>({apiKey:'test',voice:'calm'}),connect:async options=>{callbacks=options.callbacks;return {sendClientContent(){},sendToolResponse(r){responses.push(r);},close(){}};}});await call.ready;t.after(()=>call.stop());
  await callbacks.onmessage({toolCall:{functionCalls:[{id:'r1',name:'recall_conversations',args:{query:'preferred navigation'}}]}});assert.equal(responses[0].functionResponses[0].response.result.results[0].role,'user');
  await callbacks.onmessage({toolCall:{functionCalls:[{id:'p1',name:'propose_access_preference',args:{category:'Reading order',scope:'General',content:'Headings first.'}}]}});
  await callbacks.onmessage({serverContent:{inputTranscription:{text:'save preference',finished:true}}});assert.equal(f.memory.preferences().length,0);
  await callbacks.onmessage({serverContent:{outputTranscription:{text:'Reading order: headings first. Say save preference to confirm.'},turnComplete:true}});
  await callbacks.onmessage({serverContent:{inputTranscription:{text:'save preference',finished:true}}});assert.equal(f.memory.preferences().length,1);
  await callbacks.onmessage({serverContent:{inputTranscription:{text:'save preference',finished:true}}});assert.equal(f.memory.preferences().length,1);call.stop();
});
