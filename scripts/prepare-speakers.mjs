import {mkdir,stat,writeFile,rename} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
export const speakerModels=[
 {name:'onnx-community/pyannote-segmentation-3.0',revision:'733a93b6473d019a773298e08cefa686894b1854',local:'speaker-segmentation',weight:'model.onnx'},
 {name:'Xenova/wavlm-base-plus-sv',revision:'e61029603001bd11295c36d878698708bf59190f',local:'speaker-embedding',weight:'model_quantized.onnx'}
];
for(const model of speakerModels){for(const file of ['README.md','config.json','preprocessor_config.json','onnx/'+model.weight]){const target=resolve('data/models',model.local,file);try{if((await stat(target)).size>0)continue;}catch{}await mkdir(dirname(target),{recursive:true});const r=await fetch(`https://huggingface.co/${model.name}/resolve/${model.revision}/${file}`,{signal:AbortSignal.timeout(180000)});if(!r.ok)throw Error(`Could not prepare ${model.local}/${file} (${r.status})`);await writeFile(target+'.partial',new Uint8Array(await r.arrayBuffer()));await rename(target+'.partial',target);console.log('Prepared '+model.local+'/'+file);}await writeFile(resolve('data/models',model.local,'ASSET-INFO.txt'),`Source: https://huggingface.co/${model.name}\nRevision: ${model.revision}\nLocal-only meeting speaker inference. See README.md for attribution.\n`);}
