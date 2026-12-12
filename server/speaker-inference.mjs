import {AutoProcessor,AutoModelForAudioFrameClassification,AutoModelForXVector,env} from '@huggingface/transformers';
import {fileURLToPath} from 'node:url';
env.allowRemoteModels=false;env.localModelPath=fileURLToPath(new URL('../data/models/',import.meta.url));
let ready;
export function prepareSpeakerModels(){return ready ||= (async()=>{
 const segmenter=await AutoModelForAudioFrameClassification.from_pretrained('speaker-segmentation',{dtype:'fp32',device:'cpu',local_files_only:true});
 const segmentProcessor=await AutoProcessor.from_pretrained('speaker-segmentation',{local_files_only:true});
 const encoder=await AutoModelForXVector.from_pretrained('speaker-embedding',{dtype:'q8',device:'cpu',local_files_only:true});
 const processor=await AutoProcessor.from_pretrained('speaker-embedding',{local_files_only:true});return {segmenter,segmentProcessor,encoder,processor};
 })().catch(e=>{ready=null;throw e;});}
export function normalizeVector(input){const n=Math.sqrt(input.reduce((sum,x)=>sum+x*x,0));if(!n||!Number.isFinite(n))throw Error('Invalid speaker embedding');return Array.from(input,x=>x/n);}
export async function encodeVoice(audio){const {encoder,processor}=await prepareSpeakerModels();const output=await encoder(await processor(audio));return normalizeVector(output.embeddings.data);}
export function partitionTurns(regions,duration){
 const active=[];
 for(const r of regions){if(!r.id||r.end-r.start<.12)continue;const key=r.id>=4?'overlap':r.confidence<.55?'uncertain':String(r.id);const start=Math.max(0,Math.min(duration,r.start)),end=Math.max(start,Math.min(duration,r.end));if(end<=start)continue;
 const previous=active.at(-1);if(previous?.key===key&&start-previous.end<.5)previous.end=end;else active.push({key,start,end});}
 if(!active.length||active.length>16)return [{key:'uncertain',start:0,end:duration}];
 // Cover the full chunk, including turn boundaries; never silently discard words between regions.
 return active.map((r,i)=>({...r,start:i?r.start:0,end:i+1<active.length?active[i+1].start:duration})).filter(r=>r.end>r.start);
}
export async function inferSpeakers(audio){
 if(audio.length<1600)return {turns:[{startMs:0,endMs:audio.length/16,kind:'uncertain',localId:null}],voices:[]};
 const {segmenter,segmentProcessor}=await prepareSpeakerModels();const {logits}=await segmenter(await segmentProcessor(audio));const regions=segmentProcessor.post_process_speaker_diarization(logits,audio.length)[0];
 const voices=[];for(const id of [1,2,3]){const clean=regions.filter(r=>r.id===id&&r.confidence>=.65&&r.end-r.start>=.3);const pieces=clean.map(r=>audio.slice(Math.round(r.start*16000),Math.min(audio.length,Math.round(r.end*16000))));const count=Math.min(128000,pieces.reduce((n,p)=>n+p.length,0));if(count<24000)continue;const samples=new Float32Array(count);let at=0;for(const p of pieces){const part=p.subarray(0,count-at);samples.set(part,at);at+=part.length;if(at>=count)break;}voices.push({localId:String(id),embedding:await encodeVoice(samples),seconds:count/16000});}
 const turns=partitionTurns(regions,audio.length/16000).map(r=>({startMs:Math.round(r.start*1000),endMs:Math.round(r.end*1000),kind:r.key==='overlap'?'overlap':voices.some(v=>v.localId===r.key)?'single':'uncertain',localId:/^[123]$/.test(r.key)?r.key:null}));
 return {turns,voices};
}
