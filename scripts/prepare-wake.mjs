import { mkdir,readFile,writeFile,rename,copyFile,stat } from 'node:fs/promises';
import { resolve,dirname } from 'node:path';

// Pinned, quantized speech-recognition assets; audio inference stays local.
const revision='79fb389fc764e7c395bd330e9531d9d32ada7049';
const files=['README.md','config.json','generation_config.json','preprocessor_config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','added_tokens.json','normalizer.json','vocab.json','merges.txt','onnx/encoder_model_quantized.onnx','onnx/decoder_model_merged_quantized.onnx'];
const root=resolve('public/models/wake');
await mkdir(root,{recursive:true});
await Promise.all(files.map(async file=>{
  const target=resolve(root,file);try{if((await stat(target)).size>0)return;}catch{}
  await mkdir(dirname(target),{recursive:true});
  const response=await fetch(`https://huggingface.co/Xenova/whisper-tiny.en/resolve/${revision}/${file}`,{signal:AbortSignal.timeout(180000)});
  if(!response.ok)throw Error(`Wake asset ${file} could not be downloaded (${response.status}).`);
  const bytes=new Uint8Array(await response.arrayBuffer());await writeFile(target+'.partial',bytes);await rename(target+'.partial',target);
  console.log(`Prepared ${file} (${Math.round(bytes.length/1024)} KB)`);
}));
await mkdir('public/ort',{recursive:true});
for(const file of ['ort-wasm-simd-threaded.asyncify.mjs','ort-wasm-simd-threaded.asyncify.wasm','ort-wasm-simd-threaded.wasm','ort-wasm-simd-threaded.mjs','ort-wasm-simd-threaded.jsep.wasm','ort-wasm-simd-threaded.jsep.mjs'])await copyFile(resolve('node_modules/onnxruntime-web/dist',file),resolve('public/ort',file));
await writeFile(resolve(root,'ASSET-INFO.txt'),`On-device wake recognition\nSource: https://huggingface.co/Xenova/whisper-tiny.en\nRevision: ${revision}\nSee README.md for model attribution.\n`);
console.log('Local hands-free assets are ready.');
