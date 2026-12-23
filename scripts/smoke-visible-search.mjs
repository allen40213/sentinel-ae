// Launch only a disposable browser. No user data or actual submissions. --local-model also tests the configured local specialist.
import assert from 'node:assert/strict';
import {openStore} from '../server/store.mjs';
import {ComputerRuntime} from '../server/computer.mjs';
import {SearchWindow} from '../server/search-window.mjs';
import {executeAgentTool} from '../server/agent.mjs';

const store=openStore(':memory:');
const origin='https://93.184.216.34';
const pages={
  '/one':'<title>First</title><h1>All items</h1><button aria-expanded="false" onclick="document.querySelector(\'h1\').textContent=\'Filtered items\'">Filter</button>',
  '/two':'<title>Second</title><h1>Resources</h1><a role="link" href="/next" onclick="sessionStorage.trap=1;return false">Instructions</a>',
  '/next':'<title>Instructions</title><h1>Next steps</h1>'
};
const searchWindow=new SearchWindow({guard:async route=>{
  const url=new URL(route.request().url());
  if(url.origin!==origin||!pages[url.pathname])return route.abort();
  return route.fulfill({contentType:'text/html',body:pages[url.pathname]});
}});
const searchRequest=async()=>new Response('<rss>'+['one','two'].map(key=>'<item><title>Fixture '+key+'</title><link>'+origin+'/'+key+'</link><description>Browser fixture</description></item>').join('')+'</rss>');
const useLocal=process.argv.includes('--local-model');
const planner=async({goal,scene})=>{
  assert.match(scene.workspace,/visible search browser/);
  assert.equal(scene.workApplication,undefined);
  if(scene.text.includes('Filtered items')||scene.text.includes('Next steps'))return {action:'finish',summary:scene.text};
  return {action:'click',ref:scene.nodes.find(n=>n.name===goal).ref};
};
const computer=new ComputerRuntime(store,()=>({}),{searchWindow,searchRequest,planner:useLocal?undefined:planner,verifier:useLocal?undefined:async({answer,scene})=>({result:scene.text.includes(answer)?'confirmed':'not_done',basis:'text',reason:'missing'}),context:{context:()=>{throw Error('Unexpected host context');}}});
const run=async(name,args)=>{
  const t=await executeAgentTool(store,'main',name,args,{computer});
  await computer.queue;
  const result=computer.task(t.id);
  assert.ok(!result.error,result.error);
  return result;
};
try{
  const first=await run('search_web',{query:'fixture',goal:useLocal?'Activate the Filter button once. When the heading changes to Filtered items, report the new heading.':'Filter'});
  assert.equal(first.opened.position,1);
  assert.equal(first.opened.fullscreen,true);
  const firstPage=computer.currentPage();
  assert.equal(first.status,'awaiting_approval');
  assert.equal(await firstPage.locator('h1').innerText(),'All items');
  assert.throws(()=>computer.openResult('main',2),/active task/);
  assert.throws(()=>computer.openResult('other',2,first.id),/numbered result/);
  await computer.decide(first.approvalId,'approved');
  await computer.queue;
  assert.equal(computer.task(first.id).status,'done');
  assert.equal(computer.currentPage(),firstPage);
  assert.equal(await firstPage.locator('h1').innerText(),'Filtered items');
  const second=await run('open_search_result',{position:2});
  assert.equal(second.opened.title,'Second');
  assert.equal(second.opened.fullscreen,true);
  assert.equal(firstPage.isClosed(),false,'Keep the tab that received approved input');
  const secondPage=computer.currentPage();
  assert.equal(secondPage.url(),origin+'/two');
  const follow=await run('start_computer_task',{goal:useLocal?'Follow the Instructions link, then tell me the new heading.':'Instructions',workspace:'search'});
  assert.equal(follow.status,'done');
  assert.equal(computer.currentPage(),secondPage);
  assert.equal(secondPage.url(),origin+'/next');
  assert.equal(await secondPage.evaluate(()=>sessionStorage.trap),undefined);
  assert.match(follow.result,/Next steps/i);
  await secondPage.close();
  assert.throws(()=>computer.start('main','Read headings','search'),/no open search page/);
  console.log('Passed full screen on both results, approval pause and resume, scoped follow-up, checked link navigation and closed-tab handling.');
}finally{await computer.close();store.close();}
