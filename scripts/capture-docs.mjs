// Render the real UI with disposable synthetic data. No microphone, real vault,
// API credential, model inference or target computer is used.
import express from 'express';
import { chromium } from 'playwright';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { createApp } from '../server/index.mjs';
import { openStore } from '../server/store.mjs';
import { MemoryService } from '../server/memory.mjs';
import { MeetingManager } from '../server/meetings.mjs';

delete process.env.GEMINI_API_KEY;
delete process.env.GOOGLE_API_KEY;
const temporary = mkdtempSync(join(tmpdir(), 'sentinel-docs-'));
const vault = join(temporary, 'Demo Vault');
const output = resolve('docs/images');
mkdirSync(vault); mkdirSync(output, {recursive:true});
const notes = {
  'Welcome.md': '# Welcome to my Brain\n\nSynthetic demonstration vault.\n\n[[My Sentinel]] connects my preferences to [[Training checklist]], [[Work procedures]] and [[Questions to clarify]].\n\n#overview',
  'My Sentinel.md': '# My Sentinel\n\nGive me an overview, then let me choose the details. Ask one question at a time.\n\n[[Reading preferences]] · [[Training checklist]]\n\n#preferences',
  'Reading preferences.md': '# Reading preferences\n\nStart with the task, errors and next available action. Preserve exact labels when I ask.\n\n[[My Sentinel]] · [[Work procedures]]\n\n#preferences',
  'Training checklist.md': '# Training checklist\n\n1. Open the draft.\n2. Check required documents.\n3. Clarify missing instructions.\n\n[[Work procedures]] · [[Questions to clarify]]\n\n#training',
  'Work procedures.md': '# Work procedures\n\nSave a draft before leaving the page. Return incomplete applications through the agreed channel.\n\n[[Training checklist]] · [[Questions to clarify]]\n\n#training',
  'Questions to clarify.md': '# Questions to clarify\n\nYou mentioned earlier that I should send an incomplete application back. Which channel should I use?\n\n[[Work procedures]] · [[Training checklist]]\n\n#questions',
};
for (const [name, content] of Object.entries(notes)) writeFileSync(join(vault,name),content);
const store = openStore(join(temporary,'demo.sqlite'));
const memory = new MemoryService(store);
memory.connect({path:vault,folders:['.'],writeFolder:'Sentinel',shareWithAgent:false});
memory.savePreference({category:'Communication',scope:'General',content:'Ask me one question at a time and give me time to answer.'});
memory.savePreference({category:'Reading order',scope:'Work',content:'Give me the overview first, then errors and the next action. Let me choose the details.'});
const meetings = new MeetingManager(store,memory);
const meeting = meetings.create({title:'Training demonstration',source:'transcript',autoSave:true});
const speaker = meetings.speakers.create(meeting.id);
meetings.speakerName(meeting.id,speaker.id,{name:'Alex'});
const passages = ['Save the draft before closing the window.','If an application is missing a document, send it back.','Are there any questions?'];
const segments = passages.map((text,i)=>store.save('meetingSegments',{meetingId:meeting.id,clientId:'demo-'+i,text,startMs:i*10000,endMs:i*10000+8000,quality:'unverified',speakerId:speaker.id,speakerState:'corrected',revision:'demo-'+i}));
store.patch('meetings',meeting.id,{
  transcriptCount:3,analyzedCount:3,status:'ended',endedAt:new Date().toISOString(),
  notes:[{id:'demo-note',kind:'step',text:passages[0],evidence:[{segmentId:segments[0].id,quote:passages[0]}],verified:false}],
  questions:[{id:'demo-question',question:'You mentioned earlier that I should send an incomplete application back. Which channel should I use?',topic:'Return channel',reason:'missing-step',priority:1,status:'open',evidence:[{segmentId:segments[1].id,quote:passages[1]}]}],
});
await meetings.export(meeting.id);
memory.refresh();
const computer = {
  statusCache:{message:'Documentation demo — no computer is connected.'},
  status:async()=>({message:'Documentation demo — no computer is connected.'}),
  lastScene:null,
};
const context = {status:async()=>({accessibilityAvailable:false}),restore:async()=>({available:false})};
const {app} = createApp({store,memory,meetings,computer,context,envPath:join(temporary,'absent.env'),provider:async()=>{throw Error('Inference is disabled in the documentation fixture.');}});
app.get('/',(_req,res)=>res.type('html').send(readFileSync(resolve('dist/index.html'),'utf8')));
app.use(express.static(resolve('dist')));
let browser, server;
try {
  server = await new Promise(done=>{const listener=app.listen(0,'127.0.0.1',()=>done(listener));});
  const origin='http://127.0.0.1:'+server.address().port;
  browser=await chromium.launch({headless:true,channel:process.env.SENTINEL_DOCS_BROWSER||undefined});
  const session=await browser.newContext({viewport:{width:1440,height:1100},deviceScaleFactor:1,locale:'en-US',timezoneId:'America/Kentucky/Louisville',reducedMotion:'reduce'});
  await session.route('**/*',route=>route.request().url().startsWith(origin+'/')?route.continue():route.abort());
  const page=await session.newPage();
  const errors=[];page.on('pageerror',error=>errors.push(error.message));
  await page.goto(origin);await page.getByRole('heading',{name:'Sentinel',exact:true,level:1}).waitFor();
  async function capture(name){await page.screenshot({path:join(output,name+'.png'),animations:'disabled'});}
  await capture('talk-desktop');
  await page.getByRole('navigation',{name:'Main navigation'}).getByRole('button',{name:'My Sentinel',exact:true}).click();
  await page.getByRole('heading',{name:'Bring it back'}).waitFor();await capture('my-sentinel');
  await page.getByRole('navigation',{name:'Main navigation'}).getByRole('button',{name:'Brain',exact:true}).click();
  await page.getByRole('heading',{name:/Brain/}).first().waitFor();
  await page.waitForTimeout(1200);await capture('brain');
  await page.getByRole('navigation',{name:'Main navigation'}).getByRole('button',{name:'Meetings',exact:true}).click();
  await page.getByRole('button',{name:/Training demonstration/}).click();
  await page.getByRole('heading',{name:'My questions',exact:false}).waitFor();
  await page.getByText('You mentioned earlier that I should send an incomplete application back. Which channel should I use?',{exact:true}).first().waitFor();
  await page.getByRole('heading',{name:'Training demonstration',exact:true}).evaluate(el=>el.closest('section').scrollIntoView({block:'start',behavior:'instant'}));
  await capture('meetings');
  await page.getByRole('navigation',{name:'Main navigation'}).getByRole('button',{name:'Computer',exact:true}).click();
  await page.getByRole('heading',{name:'Sentinel’s computer'}).waitFor();await capture('computer');
  await page.getByRole('button',{name:/Settings.*Connect your agent/}).click();
  await page.getByRole('combobox',{name:'Task processing',exact:true}).selectOption('hosted');
  await page.getByRole('heading',{name:'Connection readiness',exact:true}).waitFor();
  await page.getByRole('heading',{name:'Settings',exact:true,level:1}).evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}));
  await capture('settings-byok');
  await page.getByRole('navigation',{name:'Main navigation'}).getByRole('button',{name:'Skills',exact:true}).click();
  await page.getByRole('heading',{name:'Skills',exact:true,level:1}).waitFor();
  await page.getByRole('heading',{name:'Skills',exact:true,level:1}).evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}));
  await capture('skills');
  const mobile=await session.newPage();await mobile.setViewportSize({width:390,height:844});
  await mobile.goto(origin);await mobile.getByRole('heading',{name:'Sentinel',exact:true,level:1}).waitFor();
  await mobile.locator('.chat-scroll').evaluate(el=>el.scrollTo({top:0,behavior:'instant'}));
  await mobile.screenshot({path:join(output,'talk-mobile.png'),animations:'disabled'});
  if(errors.length)throw Error('UI errors: '+errors.join('; '));
  console.log('Captured eight real UI screenshots with synthetic data. No page errors.');
} finally {
  await browser?.close();
  if(server)await new Promise(done=>server.close(done));
  meetings.close();memory.close();store.close();
  rmSync(temporary,{recursive:true,force:true});
}
