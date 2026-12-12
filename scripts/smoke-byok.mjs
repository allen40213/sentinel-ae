// Uses YOUR configured key for small synthetic checks. Never prints credentials.
// No personal vault, browser profile, microphone or production database is used.
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,writeFileSync,rmSync,existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createApp} from '../server/index.mjs';
import {openStore} from '../server/store.mjs';

if(!process.env.GEMINI_API_KEY&&!process.env.GOOGLE_API_KEY)throw Error('Supply your own key in .env.local before running this smoke check.');
const directory=mkdtempSync(join(tmpdir(),'sentinel-byok-')),vault=join(directory,'Vault');mkdirSync(vault);
const store=openStore(join(directory,'test.sqlite'));
store.save('settings',{id:'preferences',name:'Sentinel',specialistMode:'hosted'});
const before=process.env.SENTINEL_BROWSER_MODE;process.env.SENTINEL_BROWSER_MODE='standalone';
const services=createApp({store,envPath:join(directory,'.env.local')});
try{
  const report=await services.modelAccess.check();assert.equal(report.status,'ready');console.log('Account checks: voice, text, reasoning and structured image input ready.');
  services.memory.connect({path:vault,folders:['.'],writeFolder:'Sentinel',shareWithAgent:true});
  writeFileSync(join(vault,'Practice.md'),'# Practice\n\nThe synthetic training code is BLUEBIRD.');services.memory.refresh();
  const answer=await services.memory.recall('synthetic training code');assert.match(answer.answer,/BLUEBIRD/);console.log('Hosted recall: exact synthetic source quotation verified.');
  const meeting=services.meetings.create({title:'BYOK synthetic training',source:'transcript',autoSave:true});
  for(const [i,text] of ['Save the draft before closing the page.','If a document is missing, send the application back.','Are there any questions?'].entries())services.meetings.ingest(meeting.id,{clientId:'smoke-'+i,startMs:i*5000,endMs:i*5000+4000,text});
  await services.meetings.finish(meeting.id);const saved=services.meetings.detail(meeting.id);
  assert.ok(saved.notes.length);assert.ok(saved.questions.some(q=>/\b(I|me|my)\b/.test(q.question)));assert.ok(saved.exportPaths.length);assert.ok(saved.exportPaths.every(p=>existsSync(join(vault,p))));
  console.log('Hosted meeting: source-linked notes, first-person clarification and Brain export verified.');
  const browser=await services.computer.browser();await browser.goto('https://example.com',{waitUntil:'domcontentloaded'});
  const task=services.computer.start('main','Inspect the current page. Tell me its heading and domain. Do not navigate or activate anything. Finish using only the observed page.');
  const deadline=Date.now()+90000;
  while(['queued','running'].includes(services.computer.task(task.id).status)&&Date.now()<deadline)await new Promise(r=>setTimeout(r,200));
  const result=services.computer.task(task.id);assert.equal(result.status,'done');assert.match(result.result,/example/i);
  console.log('Dedicated browser: real page observed and hosted specialist completed an inspection without Docker or Ollama.');
  console.log('BYOK smoke passed. This checks one account and synthetic tasks, not general accessibility or enterprise compatibility.');
}finally{
  await services.skills.close();await services.computer.close();services.context.close();services.meetings.close();services.memory.close();store.close();rmSync(directory,{recursive:true,force:true});
  if(before===undefined)delete process.env.SENTINEL_BROWSER_MODE;else process.env.SENTINEL_BROWSER_MODE=before;
}
