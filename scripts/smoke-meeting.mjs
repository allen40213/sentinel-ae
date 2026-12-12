import {mkdtempSync,mkdirSync,rmSync,readFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
import {pipeline,env} from '@huggingface/transformers';
import {openStore} from '../server/store.mjs';
import {MemoryService} from '../server/memory.mjs';
import {MeetingManager} from '../server/meetings.mjs';
import assert from 'node:assert/strict';
const dir=mkdtempSync(join(tmpdir(),'sentinel-meeting-smoke-'));let store,memory,manager;
try{
 const spoken='If an application is missing a document, send it back. Save the draft before closing the window. Are there any questions?';
 execFileSync('/usr/bin/say',['-r','145','-o',join(dir,'synthetic.aiff'),spoken]);execFileSync('/opt/homebrew/bin/ffmpeg',['-loglevel','error','-i',join(dir,'synthetic.aiff'),'-ar','16000','-ac','1','-f','f32le',join(dir,'synthetic.raw')]);
 env.allowRemoteModels=false;env.localModelPath=resolve('public/models')+'/';
 const asr=await pipeline('automatic-speech-recognition','meeting',{dtype:'q8',device:'cpu',local_files_only:true});const raw=readFileSync(join(dir,'synthetic.raw')),audio=new Float32Array(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength));const result=await asr(audio,{max_new_tokens:192});await asr.dispose();assert.match(result.text,/application/i);assert.match(result.text,/draft/i);console.log('Local speech recognition:',result.text);
 const vault=join(dir,'Vault');mkdirSync(vault);store=openStore(join(dir,'store.sqlite'));memory=new MemoryService(store);memory.connect({path:vault,folders:['.'],writeFolder:'Sentinel',shareWithAgent:false});manager=new MeetingManager(store,memory,{debounceMs:60000});const meeting=manager.create({title:'Synthetic meeting smoke test',source:'transcript'});
 manager.ingest(meeting.id,{clientId:'first',text:result.text,startMs:0,endMs:12000});await manager.run(meeting.id);let m=manager.get(meeting.id);assert.equal(m.analysisState,'idle',m.analysisError);assert.ok(m.notes.length>0,'Expected notes from real local model');assert.ok(m.questions.length>0,'Expected first-person clarification question');console.log('Local analysis:',JSON.stringify({notes:m.notes.map(n=>n.text),questions:m.questions.map(q=>q.question)}));
 manager.ingest(meeting.id,{clientId:'second',text:'To clarify, send the incomplete application back to the applicant by email. Use the email address in the application record. Are there any questions?',startMs:12000,endMs:24000});await manager.run(meeting.id);m=manager.get(meeting.id);assert.equal(m.analysisState,'idle',m.analysisError);assert.equal(m.opportunities.length,2);assert.ok(m.questions.some(q=>q.status==='answer_found'),'Expected later answer to be found');await manager.finish(meeting.id);assert.equal(manager.get(meeting.id).exportState,'saved');assert.ok(memory.graph().edges.length>=2);console.log('PASS: real local ASR and analysis, later answer, question invitation and linked Brain export. All synthetic artifacts removed.');
}finally{manager?.close();memory?.close();store?.close();rmSync(dir,{recursive:true,force:true});}
