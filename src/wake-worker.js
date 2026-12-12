import { pipeline,env } from '@huggingface/transformers';
import { isWakePhrase,voiceCommand } from './wake-phrase.mjs';

env.allowLocalModels=true;env.allowRemoteModels=false;env.localModelPath='/models/';
env.backends.onnx.wasm.numThreads=1;env.backends.onnx.wasm.proxy=false;env.backends.onnx.wasm.wasmPaths='/ort/';
let recognizer;
self.onmessage=async event=>{
  try{
    if(event.data.type==='load'){
      recognizer=await pipeline('automatic-speech-recognition','wake',{dtype:'q8',device:'wasm',local_files_only:true});
      self.postMessage({type:'ready'});
    }else if(event.data.type==='audio'&&recognizer){
      const result=await recognizer(event.data.samples,{max_new_tokens:32,return_timestamps:false});
      // Discard ambient transcripts; only the wake-match boolean leaves this worker.
      self.postMessage({type:'result',detected:isWakePhrase(result.text),pause:voiceCommand(result.text)==='pause'});
    }
  }catch{self.postMessage({type:'error',message:'On-device listening could not start. Try again, or use the call button.'});}
};
