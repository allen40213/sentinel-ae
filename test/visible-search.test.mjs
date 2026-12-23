import test from 'node:test';
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {openStore} from '../server/store.mjs';
import {ComputerRuntime,matchingSources} from '../server/computer.mjs';
import {createApp} from '../server/index.mjs';
import {liveTools} from '../server/voice.mjs';
import {executeAgentTool} from '../server/agent.mjs';

const origin='https://93.184.216.34';
const sources=['Alpha','Beta'].map(title=>({title:'Fixture '+title,url:origin+'/'+title,snippet:'A synthetic fixture'}));
function setup(t){
  const store=openStore(':memory:');
  const visits=[],goals=[];
  const page=new EventEmitter();
  let url='about:blank';
  Object.assign(page,{
    url:()=>url,title:async()=>'Fixture page',isClosed:()=>false,
    goto:async value=>{url=value;if(value.startsWith('https:'))visits.push(value);}
  });
  const searchWindow={begin:async chatId=>({page,fullscreen:true,chatId}),close:async()=>{}};
  const searchRequest=async()=>new Response('<rss>'+sources.map(s=>'<item><title>'+s.title+'</title><link>'+s.url+'</link></item>').join('')+'</rss>');
  const computer=new ComputerRuntime(store,()=>({}),{searchWindow,searchRequest,
    planner:async({goal,scene})=>{goals.push({goal,url:scene.url});return {action:'finish',summary:'Read page.'};},
    verifier:async()=>({result:'confirmed',basis:'text',evidence:['Fixture page']}),
    context:{context:async()=>{throw Error('Should not read the work window');}}
  });
  computer.observe=async()=>({title:'Fixture page',url:page.url(),nodes:[]});
  const run=async(name,args)=>{
    const task=await executeAgentTool(store,'main',name,args,{computer});
    await computer.queue;
    return computer.task(task.id);
  };
  t.after(async()=>{await computer.queue;await computer.close();store.close();});
  return {store,computer,visits,goals,run,page};
}

test('voice tools open a result, then inspect that exact page in the same conversation',async t=>{
  const {run,computer,goals,visits,page}=setup(t);
  for(const [name,arg] of [['search_web','query'],['open_search_result','position'],['start_computer_task','goal']])
    assert.deepEqual(liveTools.find(tool=>tool.name===name).parametersJsonSchema.required,[arg]);
  const first=await run('search_web',{query:'fixture',goal:'Read the first heading'});
  assert.equal(first.status,'done');assert.equal(first.opened.fullscreen,true);assert.equal(first.opened.position,1);
  assert.equal(goals[0].url,sources[0].url);
  assert.throws(()=>computer.openResult('other',1,first.id),/numbered/);
  assert.throws(()=>computer.openResult('main',3),/numbered/);
  const next=await run('open_search_result',{position:2});
  assert.equal(next.opened.position,2);
  await run('start_computer_task',{goal:'Read the title',workspace:'search'});
  assert.equal(goals[1].url,sources[1].url);
  assert.deepEqual(visits,sources.map(s=>s.url));
  assert.throws(()=>computer.start('other','Read','search'),/no open/);
  page.emit('close');
  assert.throws(()=>computer.start('main','Read','search'),/no open/);
});

test('unavailable visible window returns sources without claiming navigation or running a goal',async t=>{
  const {computer,run,visits,goals}=setup(t);
  computer.searchWindow.begin=async()=>{throw Error('no display');};
  const result=await run('search_web',{query:'fixture',goal:'Read the heading'});
  assert.equal(result.status,'failed');assert.equal(result.opened,null);
  assert.match(result.error,/visible browser is unavailable/);
  assert.equal(result.sources.length,2);assert.deepEqual(visits,[]);assert.deepEqual(goals,[]);
});

test('weak matches and account actions are excluded from automatic result selection',()=>{
  const candidate={title:'Web Accessibility Initiative',url:origin+'/accessibility',snippet:'W3C guidance'};
  assert.deepEqual(matchingSources('W3C Web Accessibility Initiative',[
    {...candidate,title:'AdBlock support',snippet:'Web browser'},
    {...candidate,url:origin+'/logout'}, {...candidate,url:'javascript:void(0)'},candidate
  ]),[candidate]);
});

test('stopping a search prevents delayed sources from opening a page',async t=>{
  const {computer,visits}=setup(t);
  let resolve,started;
  const active=new Promise(r=>{started=r;});
  computer.searchRequest=()=>{started();return new Promise(r=>{resolve=r;});};
  const task=computer.startSearch('main','fixture');
  await active;computer.stop(task.id);resolve(new Response('<rss/>'));await computer.queue;
  assert.equal(computer.task(task.id).status,'cancelled');assert.deepEqual(visits,[]);
});

test('numbered results API accepts only stored choices from that chat and blocks displacement of pending work',async t=>{
  const {computer,store,visits}=setup(t);
  const {app}=createApp({store,computer});
  const server=app.listen(0,'127.0.0.1');await new Promise(resolve=>server.once('listening',resolve));
  t.after(()=>server.close());
  const post=(path,body,client='1')=>fetch('http://127.0.0.1:'+server.address().port+'/api/computer/'+path,{
    method:'POST',headers:{'X-Sentinel-Client':client,'Content-Type':'application/json'},body:JSON.stringify(body)
  });
  const query={chatId:'main',query:'fixture'};
  assert.equal((await post('search',query,'')).status,403);
  const search=await post('search',query);assert.equal(search.status,202);
  const input={chatId:'main',searchId:(await search.json()).id,position:2};
  await computer.queue;
  assert.equal((await post('result',{...input,url:'https://example.com'})).status,400);
  store.save('chats',{id:'other',title:'Other'});
  assert.equal((await post('result',{...input,chatId:'other'})).status,409);
  assert.equal((await post('result',input)).status,202);await computer.queue;
  store.save('computerTasks',{kind:'computer',status:'awaiting_approval',chatId:'main'});
  assert.equal((await post('search',query)).status,409);
  assert.equal((await post('result',input)).status,409);
  assert.deepEqual(visits,sources.map(s=>s.url));
});
