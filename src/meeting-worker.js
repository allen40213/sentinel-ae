import { pipeline,env } from '@huggingface/transformers';
env.allowLocalModels=true;env.allowRemoteModels=false;env.localModelPath='/models/';
env.backends.onnx.wasm.numThreads=1;env.backends.onnx.wasm.proxy=false;env.backends.onnx.wasm.wasmPaths='/ort/';
let recognizer;
self.onmessage=async({data})=>{try{
 if(data.type==='load'){recognizer=await pipeline('automatic-speech-recognition','meeting',{dtype:'q8',device:'wasm',local_files_only:true});self.postMessage({type:'ready'});return;}
 if(data.type!=='audio'||!recognizer)return;
 let turns=[{startMs:data.startMs,endMs:data.startMs+Math.round(data.samples.length/16)}],speakerUnavailable=false;
 if(data.speakerTracking){try{const bytes=new ArrayBuffer(data.samples.length*2),view=new DataView(bytes);for(let i=0;i<data.samples.length;i++)view.setInt16(i*2,Math.max(-32768,Math.min(32767,Math.round(data.samples[i]*32768))),true);
  const response=await fetch('/api/meetings/'+encodeURIComponent(data.meetingId)+'/speaker-audio?clientId='+encodeURIComponent(data.id)+'&startMs='+data.startMs,{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Sentinel-Client':'1'},body:bytes,signal:AbortSignal.timeout(45000)});if(!response.ok)throw Error();const result=await response.json();if(result.turns?.length)turns=result.turns;else throw Error();
 }catch{speakerUnavailable=true;}}
 const passages=[];for(let i=0;i<turns.length;i++){const turn=turns[i],start=Math.max(0,Math.round((turn.startMs-data.startMs)*16)),end=Math.min(data.samples.length,Math.round((turn.endMs-data.startMs)*16));const samples=data.samples.slice(start,end);if(!samples.length)continue;
  const output=await recognizer(samples,{max_new_tokens:192,return_timestamps:false});passages.push({text:output.text,startMs:turn.startMs,endMs:turn.endMs,...(turn.id?{speakerTurnId:turn.id}:{}),...(speakerUnavailable?{speakerState:'unavailable'}:{})});}
 self.postMessage({type:'transcript',id:data.id,passages,speakerUnavailable});
}catch(error){if(data.type==='load')console.error('Meeting speech model startup:',String(error));self.postMessage({type:'error',id:data.id,message:'Local transcription could not complete.'});}};
