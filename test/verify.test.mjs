import test from 'node:test';
import assert from 'node:assert/strict';
import {openStore} from '../server/store.mjs';
import {ComputerRuntime} from '../server/computer.mjs';
import {quoted,sceneText,settle,verifyOutcome} from '../server/verify.mjs';

const yes=(quote,extra={})=>({verdict:'confirmed',checks:[{part:'the change',met:true,source:'text',quote,...extra}]});

test('a quote counts only when it is really on the screen, as whole words',()=>{
  assert.equal(quoted('Draft  SAVED','Status: draft saved.'),true);
  assert.equal(quoted('It’s saved',"it's saved"),true);
  assert.equal(quoted('1','Total 12'),false);
  assert.equal(quoted('save','Saved'),false);
  for(const empty of ['','  ','...'])assert.equal(quoted(empty,'anything ... here'),false);
});

test('a confident verdict without real evidence is not confirmed',()=>{
  const evidence='Page text:\nDraft not saved';
  assert.equal(settle(yes('Draft not saved'),{evidence}).result,'confirmed');
  assert.equal(settle(yes('Your draft was saved'),{evidence}).result,'unclear');
  assert.equal(settle(yes('Green tick',{source:'screenshot'}),{evidence}).result,'unclear');
  assert.equal(settle(yes('Green tick',{source:'screenshot'}),{evidence,image:true}).basis,'screenshot');
  assert.equal(settle({verdict:'confirmed',checks:[]},{evidence}).result,'unclear');
  assert.equal(settle(yes('Draft not saved',{met:false}),{evidence}).result,'not_done');
  for(const bad of [null,'done',{},{verdict:'DONE',checks:[]}])assert.equal(settle(bad,{evidence}).result,'unclear');
});

test('the checker gets the goal and screens, and passwords or steps are not included',async()=>{
  let sent;
  const request=async(url,options)=>{sent={url,body:JSON.parse(options.body)};return Response.json({message:{content:JSON.stringify(yes('Dark mode'))}});};
  const scene={url:'https://fixture.example/',title:'Settings',text:'Dark mode',nodes:[{role:'input',name:'Dark mode',state:'checked'}],image:'cGl4'};
  assert.match(sceneText(scene),/input "Dark mode" checked/);
  const result=await verifyOutcome({goal:'Turn on dark mode',answer:'Done.',before:'Dark mode off',scene,facts:['fact'],request});
  assert.equal(result.result,'confirmed');
  const user=JSON.parse(sent.body.messages[1].content);
  assert.deepEqual(Object.keys(user).sort(),['BEFORE','FACTS','NOW','goal','unprovenAnswer']);
  assert.deepEqual(sent.body.messages[1].images,['cGl4']);
});

function setup(t,{planner,verifier}){
  const store=openStore(':memory:');
  let text='Draft not saved';
  const runtime=new ComputerRuntime(store,()=>({}),{planner,verifier});
  const page={url:()=>'https://fixture.example/',mouse:{wheel:async()=>{}},isClosed:()=>false};
  runtime.browser=async()=>page;
  runtime.observe=async()=>({url:page.url(),title:'Form',text,nodes:[],revision:1});
  t.after(async()=>{await runtime.queue;await runtime.close();store.close();});
  const run=async()=>{const task=runtime.start('main','Save the draft');await runtime.queue;return runtime.task(task.id);};
  return {store,runtime,run,show:value=>{text=value;}};
}
const finish=async()=>({action:'finish',summary:'The draft is saved.'});

test('a false claim is sent back to work, then reported as not finished and never as done',async t=>{
  const histories=[],statuses=[];let checks=0;
  const f=setup(t,{planner:async({history})=>{histories.push(structuredClone(history));return finish();},verifier:async()=>{checks++;return {result:'not_done',reason:'The page still says the draft is not saved.'};}});
  f.runtime.on('task',task=>statuses.push(task.status));
  const task=await f.run();
  assert.equal(task.status,'unconfirmed');assert.equal(checks,3);
  assert.equal(histories[1].at(-1).result.accepted,false);
  assert.match(task.result,/^This is not finished\. The page still says/);
  assert.match(task.result,/reported, not confirmed: The draft is saved/);
  assert.equal(statuses.includes('done'),false);
  assert.equal(f.store.list('messages').at(-1).content,task.result);
});

test('work that is fixed after the first check becomes done, using a fresh look at the screen',async t=>{
  let f,plans=0;
  f=setup(t,{planner:async()=>{if(++plans===2)f.show('Draft saved');return finish();},verifier:async({scene})=>settle(scene.text==='Draft saved'?yes('Draft saved'):{verdict:'not_done',checks:[],missing:'Not saved.'},{evidence:sceneText(scene)})});
  const task=await f.run();
  assert.equal(task.status,'done');assert.equal(task.verification.result,'confirmed');assert.equal(task.result,'The draft is saved.');
});

test('an unavailable check never becomes done, and an honest failure is not retried',async t=>{
  const down=setup(t,{planner:finish,verifier:async()=>{throw Error('offline');}});
  const task=await down.run();
  assert.equal(task.status,'unconfirmed');assert.match(task.result,/^I could not confirm that this worked/);
  let checks=0;
  const honest=setup(t,{planner:async()=>({action:'finish',summary:'The site is down.',completed:false}),verifier:async()=>{checks++;}});
  assert.equal((await honest.run()).status,'unconfirmed');assert.equal(checks,0);
});

test('stopping during the check cancels the task and leaves no result',async t=>{
  let release,started;const waiting=new Promise(resolve=>{started=resolve;});
  const f=setup(t,{planner:finish,verifier:()=>{started();return new Promise(resolve=>{release=resolve;});}});
  const task=f.runtime.start('main','Save the draft');await waiting;f.runtime.stop(task.id);
  release({result:'confirmed',basis:'text'});await f.runtime.queue;
  assert.equal(f.runtime.task(task.id).status,'cancelled');assert.equal(f.store.list('messages').length,0);
  assert.equal(f.runtime.evidence.size,0);
});

test('the planner is told when a scroll changed nothing',async t=>{
  const seen=[];
  const f=setup(t,{planner:async({history})=>{seen.push(structuredClone(history));return history.length?finish():{action:'scroll',direction:'down'};},verifier:async()=>({result:'confirmed',basis:'text'})});
  await f.run();
  assert.equal(seen[1][0].result.screenChanged,false);
});
