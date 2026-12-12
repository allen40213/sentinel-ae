import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {hostedJson,specialistRequest,ModelAccess} from '../server/inference.mjs';
import {MODELS,routeTask} from '../server/models.mjs';
import {createApp} from '../server/index.mjs';
import {openStore} from '../server/store.mjs';

test('hosted specialists require explicit mode, use only the supplied key and never silently fall back',async()=>{
  let mode='local',localCalls=0,hostedCalls=0;
  const request=specialistRequest(()=>({specialistMode:mode,apiKey:'tester-key',models:{specialist:'gemini-test'}}),{
    local:async()=>{localCalls++;return {ok:true};},
    json:async input=>{hostedCalls++;assert.equal(input.apiKey,'tester-key');assert.equal(input.model,'gemini-test');throw Error('Unavailable');},
  });
  const options={body:JSON.stringify({messages:[{role:'user',content:'Synthetic screen'}]})};
  await request('local',options);assert.equal(hostedCalls,0);
  mode='hosted';await assert.rejects(request('local',options),/Unavailable/);assert.equal(localCalls,1);assert.equal(hostedCalls,1);
});

test('structured hosted calls preserve images and cancellation and redact upstream credential material',async()=>{
  const controller=new AbortController();let captured;
  const json=await hostedJson({apiKey:'tester-key',model:'gemini-test',signal:controller.signal,messages:[{role:'system',content:'Rules'},{role:'user',content:'Screen',images:['cGl4ZWw=']}],fetcher:async(url,options)=>{
    captured=options;assert.equal(new URL(url).search,'');assert.equal(options.headers['x-goog-api-key'],'tester-key');
    const body=JSON.parse(options.body);assert.equal(body.contents[0].parts[1].inlineData.data,'cGl4ZWw=');assert.equal(body.generationConfig.responseMimeType,'application/json');
    return {ok:true,json:async()=>({candidates:[{content:{parts:[{text:'{"action":"observe"}'}]}}]})};
  }});
  assert.equal(json.action,'observe');controller.abort();assert.equal(captured.signal.aborted,true);
  await assert.rejects(hostedJson({apiKey:'tester-key',model:'gemini-test',messages:[],fetcher:async()=>({ok:false,status:403,json:()=>{throw Error('tester-key');}})}),e=>!e.message.includes('tester-key')&&e.providerStatus===403);
});

test('model access probes alternative account models and persists only models verified for that key',async()=>{
  let cached;const tested=[];
  const access=new ModelAccess(()=> 'tester-key',{
    list:async()=>[{name:'models/gemini-test-flash'},{name:'models/gemini-test-live'}],
    textProbe:async({model})=>{tested.push(model);if(!model.includes('test-flash'))throw Error('No access');},
    json:async({model})=>{assert.equal(model,'gemini-test-flash');return {ready:true};},
    voiceProbe:async({model})=>{if(!model.includes('test-live'))throw Error('No access');},onCheck:value=>cached=value,
  });
  const report=await access.check();assert.equal(report.status,'ready');assert.equal(access.models.voice,'gemini-test-live');
  assert.equal(routeTask('Design a plan',null,access.models).model,'gemini-test-flash');assert.equal(JSON.stringify(cached).includes('tester-key'),false);
  const restored=new ModelAccess(()=> 'tester-key',{cache:cached});assert.equal(restored.models.quick,'gemini-test-flash');
  const other=new ModelAccess(()=> 'different-key',{cache:cached});assert.equal(other.snapshot().status,'unchecked');assert.equal(other.models.quick,MODELS.quick);
});

test('changing keys discards an in-flight access result and never exposes a provider error',async()=>{
  let release,key='old-key',saves=0;
  const access=new ModelAccess(()=>key,{list:()=>new Promise(r=>release=r),textProbe:async()=>{throw Error('old-key');},json:async()=>{throw Error('old-key');},voiceProbe:async()=>{throw Error('old-key');},onCheck:()=>saves++});
  const pending=access.check();key='new-key';access.reset();release([]);await pending;
  assert.equal(access.snapshot().status,'unchecked');assert.equal(saves,0);assert.equal(JSON.stringify(access.snapshot()).includes('old-key'),false);
});

test('hosted meeting analysis and recall work without Ollama; vault sharing remains a separate gate',async t=>{
  const before=process.env.GEMINI_API_KEY;process.env.GEMINI_API_KEY='tester-key-not-a-real-credential';t.after(()=>{if(before===undefined)delete process.env.GEMINI_API_KEY;else process.env.GEMINI_API_KEY=before;});
  const dir=mkdtempSync(join(tmpdir(),'sentinel-hosted-test-')),store=openStore(join(dir,'test.sqlite'));
  const calls=[];
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    assert.ok(url.startsWith('https://generativelanguage.googleapis.com/'));assert.equal(options.headers['x-goog-api-key'],'tester-key-not-a-real-credential');
    const body=JSON.parse(options.body),input=JSON.parse(body.contents[0].parts[0].text);calls.push(input);
    const result=input.sources?{quotes:[{id:input.sources[0].id,text:'Save the draft before closing.'}]}:{notes:[{kind:'step',text:'Save the draft before closing.',evidence:[{segmentId:input.segments[0].id,quote:input.segments[0].text}]}],questions:[{question:'You mentioned earlier that I should send it back. Who should I send it to?',topic:'Return recipient',reason:'missing-step',priority:1,evidence:[{segmentId:input.segments[1].id,quote:input.segments[1].text}]}],resolutions:[]};
    return {ok:true,json:async()=>({candidates:[{content:{parts:[{text:JSON.stringify(result)}]}}]})};
  });
  const {memory,meetings}=createApp({store,computer:{},context:{},envPath:join(dir,'.env.local')});
  t.after(()=>{meetings.close();memory.close();store.close();rmSync(dir,{recursive:true,force:true});});
  store.save('settings',{id:'preferences',name:'Sentinel',specialistMode:'hosted'});
  writeFileSync(join(dir,'Training.md'),'# Training\n\nSave the draft before closing.');
  memory.connect({path:dir,folders:['.'],writeFolder:'Sentinel',shareWithAgent:false});
  const blocked=await memory.recall('draft');assert.equal(blocked.method,'Source passages only');assert.equal(calls.length,0);
  memory.connect({path:dir,folders:['.'],writeFolder:'Sentinel',shareWithAgent:true});
  const answer=await memory.recall('draft');assert.match(answer.answer,/Save the draft before closing/);assert.equal(calls.length,1);
  const meeting=meetings.create({title:'Synthetic training',source:'transcript',autoSave:false});
  meetings.ingest(meeting.id,{clientId:'a',startMs:0,endMs:1000,text:'Save the draft before closing.'});
  meetings.ingest(meeting.id,{clientId:'b',startMs:1000,endMs:2000,text:'Send it back.'});
  await meetings.run(meeting.id);
  assert.equal(meetings.detail(meeting.id).notes.length,1);assert.equal(meetings.detail(meeting.id).questions.length,1);assert.equal(calls.length,2);
});
