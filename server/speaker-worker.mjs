import {parentPort} from 'node:worker_threads';
import {prepareSpeakerModels,inferSpeakers} from './speaker-inference.mjs';
let chain=Promise.resolve();
parentPort.on('message',job=>{chain=chain.then(async()=>{try{const result=job.type==='prepare'?(await prepareSpeakerModels(),{ready:true}):await inferSpeakers(new Float32Array(job.samples));parentPort.postMessage({id:job.id,result});}catch{parentPort.postMessage({id:job.id,error:'Local speaker analysis is unavailable. Prepare the speaker models and try again.'});}});});
