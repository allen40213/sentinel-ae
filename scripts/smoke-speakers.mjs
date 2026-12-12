import {mkdtempSync,writeFileSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
import {encodeVoice,inferSpeakers} from '../server/speaker-inference.mjs';
import {cosine,matchVoice} from '../server/speakers.mjs';
const dir=mkdtempSync(join(tmpdir(),'sentinel-speakers-smoke-'));
try{const audio=[];for(const id of ['1_1','1_2','2_1','2_2']){const r=await fetch('https://huggingface.co/datasets/Xenova/transformers.js-docs/resolve/main/sv_speaker-'+id+'.wav');if(!r.ok)throw Error('Speaker test asset unavailable');const file=join(dir,id+'.wav');writeFileSync(file,new Uint8Array(await r.arrayBuffer()));execFileSync('/opt/homebrew/bin/ffmpeg',['-loglevel','error','-i',file,'-ar','16000','-ac','1','-f','f32le',file+'.raw']);const raw=readFileSync(file+'.raw');audio.push(new Float32Array(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength)));}
const vectors=[];for(const a of audio)vectors.push(await encodeVoice(a));const sameA=cosine(vectors[0],vectors[1]),sameB=cosine(vectors[2],vectors[3]),different=cosine(vectors[0],vectors[2]);console.log({sameA,sameB,different});assert.ok(sameA>different+.1);assert.ok(sameB>different+.1);assert.equal(matchVoice(vectors[1],[{id:'A',embedding:vectors[0]},{id:'B',embedding:vectors[2]}]).match?.id,'A');assert.equal(matchVoice(vectors[3],[{id:'A',embedding:vectors[0]},{id:'B',embedding:vectors[2]}]).match?.id,'B');
const first=audio[0].slice(0,64000),second=audio[2].slice(0,64000),mixed=new Float32Array(first.length+8000+second.length);mixed.set(first);mixed.set(second,first.length+8000);const result=await inferSpeakers(mixed);console.log('Segmented turns:',result.turns);assert.ok(result.voices.length>=2,'Expected two distinguishable voices in alternating speech');assert.ok(new Set(result.turns.filter(t=>t.kind==='single').map(t=>t.localId)).size>=2);console.log('PASS: actual speaker embeddings distinguish two public sample voices and track repeat recordings; segmentation detects their alternating turns.');
}finally{rmSync(dir,{recursive:true,force:true});}
