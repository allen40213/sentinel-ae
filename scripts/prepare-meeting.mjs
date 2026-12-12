import { mkdir,stat,writeFile,rename,copyFile } from 'node:fs/promises';
import { resolve,dirname } from 'node:path';
const revision='95bf40a508535962c6483ead40270b2e32267508';
const files=['README.md','config.json','generation_config.json','preprocessor_config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','added_tokens.json','normalizer.json','vocab.json','merges.txt','onnx/encoder_model_quantized.onnx','onnx/decoder_model_merged_quantized.onnx'];
for(const file of files){const target=resolve('public/models/meeting',file);try{if((await stat(target)).size>0)continue;}catch{}await mkdir(dirname(target),{recursive:true});const r=await fetch(`https://huggingface.co/Xenova/whisper-base.en/resolve/${revision}/${file}`,{signal:AbortSignal.timeout(180000)});if(!r.ok)throw Error('Meeting speech assets could not download: '+file);await writeFile(target+'.partial',new Uint8Array(await r.arrayBuffer()));await rename(target+'.partial',target);console.log('Prepared meeting speech asset: '+file);}
await writeFile('public/models/meeting/ASSET-INFO.txt',`Local meeting transcription. Whisper base English, quantized.\nhttps://huggingface.co/Xenova/whisper-base.en\nPinned revision: ${revision}\nSee README.md for attribution.\n`);

await mkdir('public/ort',{recursive:true});
for(const file of ['ort-wasm-simd-threaded.asyncify.mjs','ort-wasm-simd-threaded.asyncify.wasm'])await copyFile(resolve('node_modules/onnxruntime-web/dist',file),resolve('public/ort',file));
