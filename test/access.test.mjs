import test from 'node:test';
import assert from 'node:assert/strict';
import {createApp} from '../server/index.mjs';
import {openStore} from '../server/store.mjs';
import {BarrierService,inspectMac,advice} from '../server/barriers.mjs';
import {ReportBroker} from '../server/access-reports.mjs';
import {executeAgentTool} from '../server/agent.mjs';
import {liveTools} from '../server/voice.mjs';

const payload={destination:'group/product',method:'github',title:'Access check',body:'A button needs a clear name.'};
const options={token:'synthetic',targets:'group/product',request:()=>{throw Error('Unexpected network');}};
const approve=(broker,review)=>broker.approve({...review,decision:'approve'});
test('reports require a fresh exact review, reject replay and bind the configured destination',async()=>{
  let time=0,calls=0;
  const broker=new ReportBroker({...options,now:()=>time,request:async(url,args)=>{
    calls++;assert.equal(url,'https://api.github.com/repos/group/product/issues');assert.equal(args.redirect,'error');
    assert.deepEqual(JSON.parse(args.body),{title:payload.title,body:payload.body});
    return Response.json({number:4,html_url:'https://github.com/group/product/issues/4',title:payload.title,body:payload.body},{status:201});
  }});
  assert.throws(()=>broker.review({...payload,destination:'other/repo'}));
  for(const change of [{title:'Other'},{body:'changed'},{destination:'other/repo'},{method:'email'}]){
    const r=broker.review(payload);await assert.rejects(approve(broker,{...r,payload:{...payload,...change}}));await assert.rejects(approve(broker,r));
  }
  const canceled=broker.review(payload);broker.cancel(canceled.id);await assert.rejects(approve(broker,canceled));
  const expired=broker.review(payload);time=120000;await assert.rejects(approve(broker,expired));
  const pending=broker.review(payload);assert.equal(calls,0);
  const sent=approve(broker,pending);await assert.rejects(approve(broker,pending));assert.equal((await sent).sent,true);assert.equal(calls,1);
  assert.throws(()=>broker.review(payload));
});
test('unknown delivery is never mistaken for success or blindly retried',async()=>{
  for(const request of [async()=>{throw Error('timeout');},async()=>Response.json({number:2,html_url:'https://example.org'},{status:201})]){
    const b=new ReportBroker({...options,request});
    const result=await approve(b,b.review(payload));assert.equal(result.sent,false);assert.match(result.message,/uncertain/);assert.throws(()=>b.review(payload));
  }
});
test('email and GitHub drafts require approval and never post automatically',async()=>{
  const broker=new ReportBroker({...options,token:''});
  assert.throws(()=>broker.review(payload));assert.throws(()=>broker.review({...payload,method:'compose',destination:'../settings'}));
  assert.throws(()=>broker.review({...payload,method:'compose',body:'password=example'}));
  assert.throws(()=>broker.review({...payload,method:'email',destination:'feedback@example.com?cc=elsewhere'}));
  for(const [method,destination] of [['compose','group/product'],['email','access@example.com']]){
    const r=broker.review({...payload,method,destination});assert.equal(r.draft,undefined);
    const url=new URL((await approve(broker,r)).draft);
    assert.equal(url.protocol,method==='email'?'mailto:':'https:');assert.equal(url.searchParams.get('body'),payload.body);
  }
});
test('Mac evidence is local, partial and kept out of the suggested repair',async()=>{
  assert.throws(()=>inspectMac({available:false}));
  const context={available:true,nodes:[{role:'AXButton',name:'',ref:'local-sensitive'},{role:'AXStaticText',name:'local-sensitive'}]};
  const service=new BarrierService(null,{context:async()=>context});
  const check=await service.scan('mac');assert.equal(check.limited,true);assert.match(check.issues[0].evidence,/Possible/);
  assert.equal(check.items[0].text,'local-sensitive');assert.doesNotMatch(check.issues[0].report,/local-sensitive/);
});
test('voice and chat expose help only, with no report authorization tool',async()=>{
  assert.ok(liveTools.some(t=>t.name==='check_access_barriers'));
  assert.ok(!liveTools.some(t=>/approve|submit|send_report/.test(t.name)));
  const service=new BarrierService();service.scan=async()=>({at:Date.now(),items:[{text:'private'}],issues:[{...advice('button-name'),places:['private']}]});
  const result=await executeAgentTool(null,'main','check_access_barriers',{}, {barriers:service});
  assert.doesNotMatch(JSON.stringify(result),/private/);assert.equal(result.summary.length,1);
  const draft=await executeAgentTool(null,'main','prepare_barrier_feedback',{finding:1},{barriers:service});
  assert.equal(service.recent().draftIndex,0);assert.doesNotMatch(JSON.stringify(draft),/private/);
  assert.ok(service.prepare(3).error);
});
test('report routes require local client header and same origin, without leaking credentials into state',async t=>{
  const store=openStore(':memory:');const {app}=createApp({store,reportBroker:new ReportBroker({...options,token:'synthetic-report-token'})});
  const server=app.listen(0,'127.0.0.1');await new Promise(r=>server.once('listening',r));t.after(()=>{server.close();store.close();});
  const base='http://127.0.0.1:'+server.address().port+'/api/';
  for(const headers of [{},{'X-Sentinel-Client':'1',Origin:'https://example.org'}]){
    const res=await fetch(base+'access/review',{method:'POST',headers});assert.equal(res.status,403);
  }
  assert.doesNotMatch(await (await fetch(base+'state')).text(),/synthetic-report-token/);
});
