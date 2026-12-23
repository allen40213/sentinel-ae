import test from 'node:test';
import assert from 'node:assert/strict';
import {openStore} from '../server/store.mjs';
import {ComputerRuntime} from '../server/computer.mjs';
import {executeComputerTool} from '../server/computer-tools.mjs';
import {evidenceUnits,quoted,resultDigest,sceneText,settle,verifyOutcome} from '../server/verify.mjs';

const yes=(quote,extra={})=>({verdict:'confirmed',checks:[{part:'the change',met:true,source:'text',quote,...extra}]});
const page=text=>evidenceUnits({title:'Form',url:'https://fixture.example/',text,nodes:[{role:'input',name:'Dark mode',state:'checked'},{role:'button',name:'Save request'}]},['The field "Name" now contains "Sam Lee".']);

test('a quote counts only as a whole line, sentence, control name or fact',()=>{
  const units=page('Status: draft saved.\nTotal 12\nIt’s saved. Thanks!');
  assert.equal(quoted('Status:  DRAFT saved',units),true);
  assert.equal(quoted("It's saved",units),true);
  assert.equal(quoted('Dark mode (checked)',units),true);
  assert.equal(quoted('The field "Name" now contains "Sam Lee".',units),true);
  for(const fragment of ['saved','draft saved','12','Sam Lee','save','',' ...'])assert.equal(quoted(fragment,units),false,fragment);
  assert.equal(quoted('saved',page('Draft not saved')),false);
});

test('a confident verdict without real evidence is not confirmed',()=>{
  const units=page('Draft not saved');
  assert.equal(settle(yes('Draft not saved'),{units}).result,'unclear');
  assert.equal(settle(yes('Draft not saved'),{units,goal:'Is the draft not saved yet?'}).result,'confirmed');
  assert.equal(settle(yes('Draft not saved'),{units,goal:'Save this draft, do not send it'}).result,'unclear');
  assert.equal(settle(yes('Draft not saved'),{units,goal:'Save if not saved'}).result,'unclear');
  assert.equal(settle(yes('Nothing saved yet'),{units:page('Nothing saved yet'),goal:'Save the request'}).result,'unclear');
  assert.equal(settle(yes('Changes haven’t been saved.'),{units:page('Changes haven’t been saved.'),goal:'Save the draft'}).result,'unclear');
  assert.equal(settle(yes('Pending transfer.'),{units:page('Pending transfer.'),goal:'Confirm the pending transfer'}).result,'unclear');
  assert.equal(settle({verdict:'not_done',checks:[],missing:'Order AC-7JXKYPQZ was not saved.'},{units}).reason,'Order [private detail] was not saved.');
  assert.equal(settle({verdict:'not_done',checks:[],missing:'Order AC-7J4K9P2Z was not saved.'},{units}).reason,'Order [private detail] was not saved.');
  assert.equal(settle({verdict:'not_done',checks:[],missing:'Payment failed for account AC-12345678, sam@example.com.'},{units}).reason,'Payment failed for account [private detail], [private detail]');
  assert.doesNotMatch(settle(yes('Draft not saved'),{units}).reason,/Draft not saved/);
  assert.equal(settle(yes('Draft saved'),{units:page('Draft saved')}).result,'confirmed');
  assert.equal(settle(yes('saved'),{units}).result,'unclear');
  assert.equal(settle(yes('Your draft was saved'),{units}).result,'unclear');
  assert.equal(settle({...yes('Draft not saved'),missing:'It was not saved.'},{units}).result,'unclear');
  assert.equal(settle(yes('A green tick',{source:'screenshot'}),{units}).result,'unclear');
  assert.equal(settle({verdict:'confirmed',checks:[]},{units}).result,'unclear');
  assert.equal(settle(yes('Draft not saved',{met:false}),{units}).result,'not_done');
});

test('quote matching stays fast on a very long page',()=>{
  const units=evidenceUnits({text:Array.from({length:3000},(_,i)=>`Line ${i}.`).join(' ')+' Draft saved.',nodes:[]});
  const started=performance.now();
  assert.equal(quoted('Draft saved',units),true);assert.equal(quoted('Line 5. Line 6.',units),true);assert.equal(quoted('ine 5',units),false);
  assert.ok(performance.now()-started<100);
  for(const bad of [null,'done',{},{verdict:'DONE',checks:[]}])assert.equal(settle(bad,{units}).result,'unclear');
});

test('the checker gets the goal and screens, but not the work window unless asked',async()=>{
  let sent;
  const request=async(url,options)=>{sent=JSON.parse(options.body);return Response.json({message:{content:JSON.stringify(yes('Dark mode (checked)'))}});};
  const scene={url:'https://fixture.example/',title:'Settings',text:'Settings',nodes:[{role:'input',name:'Dark mode',state:'checked'}],workApplication:{app:'Synthetic Mail',text:'private synthetic note'},image:'cGl4'};
  const result=await verifyOutcome({goal:'Turn on dark mode',answer:'Done.',before:'Dark mode off',scene,facts:['fact'],request});
  assert.equal(result.result,'confirmed');
  const user=JSON.parse(sent.messages[1].content);
  assert.deepEqual(Object.keys(user).sort(),['BEFORE','FACTS','NOW','goal','unprovenAnswer']);
  assert.doesNotMatch(sent.messages[1].content,/private synthetic note/);
  await verifyOutcome({goal:'What is in my mail window?',answer:'A note.',scene,workWindow:true,request});
  assert.match(sent.messages[1].content,/private synthetic note/);
  assert.match(sceneText(scene),/- input: Dark mode \(checked\)/);
});

function setup(t,{planner,verifier,workspace,chatId='main'}){
  const store=t.store||openStore(':memory:');
  let text='Draft not saved',looks=0,after;
  const runtime=new ComputerRuntime(store,()=>({}),{planner,verifier,context:{context:async()=>({app:'Synthetic Mail',text:'private synthetic note'})}});
  const tab={url:()=>'https://fixture.example/',mouse:{wheel:async()=>{}},isClosed:()=>false};
  runtime.browser=async()=>tab;
  runtime.observe=async()=>{looks++;if(after&&looks===after.at)text=after.text;return {url:tab.url(),title:'Form',text,nodes:[],revision:looks};};
  t.after(async()=>{await runtime.queue;await runtime.close();});
  const run=async goal=>{const task=runtime.start(chatId,goal||'Save the draft',workspace);await runtime.queue;return runtime.task(task.id);};
  return {store,runtime,run,show:value=>{text=value;},changeOnLook:(at,value)=>{after={at,text:value};},looks:()=>looks};
}
const finish=async()=>({action:'finish',summary:'The draft is saved.'});
const judge=quote=>async({scene})=>settle(scene.text===quote?yes(quote):{verdict:'not_done',checks:[],missing:'Not saved.'},{units:evidenceUnits(scene)});

test('a false claim is sent back to work, then reported as not finished, without repeating the claim',async t=>{
  const histories=[],statuses=[];let checks=0;
  const f=setup(t,{planner:async({history})=>{histories.push(structuredClone(history));return finish();},verifier:async()=>{checks++;return {result:'not_done',reason:'The page still says the draft is not saved.'};}});
  f.runtime.on('task',task=>statuses.push(task.status));
  const task=await f.run();
  assert.equal(task.status,'unconfirmed');assert.equal(checks,3);
  assert.equal(histories[1].at(-1).result.accepted,false);
  assert.equal(task.result,'This is not finished. The page still says the draft is not saved. You can ask me to look at the screen again.');
  assert.doesNotMatch(task.result,/The draft is saved/);
  assert.equal(statuses.includes('done'),false);
  assert.equal(f.store.list('messages').at(-1).content,task.result);
});

test('work that is fixed after the first check becomes done, with no screen quotes stored',async t=>{
  let f,plans=0;
  f=setup(t,{planner:async()=>{if(++plans===2)f.show('Draft saved');return finish();},verifier:judge('Draft saved')});
  const task=await f.run();
  assert.equal(task.status,'done');assert.equal(task.result,'The draft is saved.');
  assert.deepEqual(Object.keys(task.verification).sort(),['basis','checkedAt','result']);
});

test('a result that changes while it is being checked is not confirmed',async t=>{
  const f=setup(t,{planner:async()=>{f.show('Draft saved');return finish();},verifier:judge('Draft saved')});
  // Looks: 1 planning, 2 checking, 3 after the verdict.
  f.changeOnLook(3,'Save failed');
  const task=await f.run();
  assert.equal(task.status,'unconfirmed');assert.match(task.result,/changed while the result was being checked/);
});

test('an unchanged work window counts as unchanged, though each reading has a new id',()=>{
  const reading=n=>({url:'u',text:'t',nodes:[],workApplication:{app:'Synthetic Mail',scope:'window',id:'r'+n,capturedAt:'2026-12-23T00:00:0'+n}});
  assert.equal(resultDigest(reading(1)),resultDigest(reading(2)));
  assert.notEqual(resultDigest(reading(1),['Sam']),resultDigest(reading(1),['Bob']));
});

test('the work window goes to the checker only for tasks about it',async t=>{
  const seen=[];
  const verifier=async({scene,workWindow})=>{seen.push({workWindow,sent:workWindow?scene.workApplication:undefined});return {result:'confirmed',basis:'text'};};
  await setup(t,{planner:finish,verifier}).run();
  await setup(t,{planner:finish,verifier,workspace:'desktop'}).run('What is in my work window?');
  await setup(t,{planner:finish,verifier,workspace:'desktop'}).run('Open the Linux files app');
  await setup(t,{planner:finish,verifier,workspace:'desktop'}).run('Find the folder called Mac backups');
  await setup(t,{planner:finish,verifier,workspace:'desktop'}).run('Open the folder My Mac Backups');
  assert.deepEqual(seen.map(s=>s.workWindow),[false,true,false,false,false]);
  assert.equal(seen[0].sent,undefined);assert.equal(seen[1].sent.app,'Synthetic Mail');
});

test('an unavailable check never becomes done, and an honest failure is not retried',async t=>{
  const task=await setup(t,{planner:finish,verifier:async()=>{throw Error('offline');}}).run();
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

test('stop after approval but before the desktop click sends no click',async t=>{
  const store=openStore(':memory:');t.after(()=>store.close());
  const runtime=new ComputerRuntime(store,()=>({}));let clicks=0,controller;
  runtime.browser=async()=>({url:()=>'about:blank'});runtime.client={screenshot:async()=>{controller.abort();return {width:800,height:600};},click:async()=>{clicks++;}};
  controller=new AbortController();
  await assert.rejects(runtime.perform({action:'desktop_click',x:5,y:5},{taskId:'x',signal:controller.signal,approved:true}));
  assert.equal(clicks,0);
});

test('the planner is told when a scroll changed nothing',async t=>{
  const seen=[];
  const f=setup(t,{planner:async({history})=>{seen.push(structuredClone(history));return history.length?finish():{action:'scroll',direction:'down'};},verifier:async()=>({result:'confirmed',basis:'text'})});
  await f.run();
  assert.equal(seen[1][0].result.screenChanged,false);
});

test('computer status shows only the asking conversation’s tasks',async t=>{
  const store=openStore(':memory:');t.after(()=>store.close());
  store.save('computerTasks',{chatId:'other',kind:'computer',goal:'Private other task',status:'done',result:'Other result'});
  store.save('computerTasks',{chatId:'main',kind:'computer',goal:'My task',status:'done'});
  const runtime={status:chatId=>new ComputerRuntime(store,()=>({})).status.call({store,backgroundBrowser:async()=>{throw Error('offline');},desktopConfigured:()=>false},chatId)};
  const status=await executeComputerTool(runtime,'main','computer_status',{});
  assert.deepEqual(status.tasks.map(task=>task.goal),['My task']);
});

test('stopping during the last field check stays cancelled',async t=>{
  let f,reads=0;
  f=setup(t,{planner:async()=>{
    const id=f.store.list('computerTasks').at(-1).id;
    f.runtime.evidenceFor(id).fields=[{name:'Name',text:'Sam',handle:{inputValue:async()=>{if(++reads===2)f.runtime.stop(id);return 'Sam';}}}];
    return finish();
  },verifier:async()=>({result:'confirmed',basis:'text'})});
  const task=await f.run();
  assert.equal(reads,2);assert.equal(task.status,'cancelled');assert.equal(f.store.list('messages').length,0);
});

test('two fields with the same name are both remembered',async t=>{
  const f=setup(t,{planner:finish,verifier:async()=>({result:'unclear',reason:'x'})});
  const field=el=>({node:{name:'Name'},handle:{el,evaluate:async(fn,other)=>fn(el,other.el)}}),one=field({}),two=field({});
  await f.runtime.rememberField('x',one,'Sam');await f.runtime.rememberField('x',two,'Lee');await f.runtime.rememberField('x',one,'Bob');
  assert.deepEqual(f.runtime.evidenceFor('x').fields.map(v=>v.text),['Lee','Bob']);
});

test('a saved file that disappears during the check is not reported as done',async t=>{
  for(const [goneAt,status] of [[2,'unconfirmed'],[9,'done']]){
    let f,reads=0,facts;
    f=setup(t,{planner:async()=>{
      const id=f.store.list('computerTasks').at(-1).id;
      f.runtime.evidenceFor(id).files=[{path:'/synthetic/note.txt',text:'hello',read:async()=>{if(++reads>=goneAt)throw Error('missing');return 'hello';}}];
      return finish();
    },verifier:async input=>{facts=input.facts;return {result:'confirmed',basis:'text'};}});
    assert.equal((await f.run()).status,status);assert.match(facts.join(),/Saved and read back/);
  }
});

test('measured files and fields outrank a confident verdict',async t=>{
  const outcome=async evidence=>{
    let f;
    f=setup(t,{planner:async()=>{Object.assign(f.runtime.evidenceFor(f.store.list('computerTasks').at(-1).id),evidence);return finish();},verifier:async()=>({result:'confirmed',basis:'text'})});
    return (await f.run()).status;
  };
  const field=(value,pressed)=>({fields:[{name:'Name',text:'Sam',pressed,handle:{inputValue:async()=>value}}]});
  assert.equal(await outcome({files:[{path:'/synthetic/a.txt',text:'hello',read:async()=>{throw Error('missing');}}]}),'unconfirmed');
  assert.equal(await outcome(field('Bob')),'unconfirmed');
  assert.equal(await outcome(field('Sam')),'done');assert.equal(await outcome(field('')),'unconfirmed');assert.equal(await outcome(field('',true)),'done');
});

test('pressing a key after typing is remembered for that field',async t=>{
  const f=setup(t,{planner:finish,verifier:async()=>({result:'unclear',reason:'x'})});
  f.runtime.browser=async()=>({url:()=>'u',keyboard:{press:async()=>{}}});
  f.runtime.evidenceFor('x').fields=[{name:'Name',text:'Sam'}];
  await f.runtime.perform({action:'scroll',direction:'down'},{taskId:'x',approved:true}).catch(()=>{});
  assert.equal(f.runtime.evidenceFor('x').fields[0].pressed,undefined);
  // Following a plain link opens an address and presses nothing.
  f.runtime.target=async()=>({node:{tag:'a',href:'http://127.0.0.1/'},handle:{getAttribute:async()=>null}});
  await assert.rejects(f.runtime.perform({action:'click',ref:'1:1'},{taskId:'x',approved:true}),/public|Private/);
  assert.equal(f.runtime.evidenceFor('x').fields[0].pressed,undefined);
  await f.runtime.perform({action:'key',key:'Enter'},{taskId:'x',approved:true});
  assert.equal(f.runtime.evidenceFor('x').fields[0].pressed,true);
});
