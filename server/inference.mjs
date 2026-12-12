import {createHash} from 'node:crypto';
import {MODELS,providerError} from './models.mjs';

const api='https://generativelanguage.googleapis.com/v1beta';
const pixel='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=';
const modelId=value=>String(value||'').replace(/^models\//,'');
const valid=value=>/^gemini-[a-zA-Z0-9._-]+$/.test(value);
const unique=values=>[...new Set(values.map(modelId).filter(valid))];

export async function hostedJson({apiKey,model,messages,signal,fetcher=fetch}) {
  if(!apiKey)throw Error('Add your own API key in Settings.');
  if(!valid(model))throw Error('No supported task model is configured. Run Test connection.');
  const system=messages.filter(m=>m.role==='system').map(m=>m.content).join('\n');
  const contents=messages.filter(m=>m.role!=='system').map(m=>({role:m.role==='assistant'?'model':'user',parts:[{text:m.content},...(m.images||[]).map(data=>({inlineData:{mimeType:'image/png',data}}))]}));
  const response=await fetcher(`${api}/models/${model}:generateContent`,{method:'POST',headers:{'Content-Type':'application/json','x-goog-api-key':apiKey},signal:signal?AbortSignal.any([signal,AbortSignal.timeout(45000)]):AbortSignal.timeout(45000),body:JSON.stringify({systemInstruction:{parts:[{text:system}]},contents,generationConfig:{responseMimeType:'application/json',temperature:0}})});
  if(!response.ok)throw providerError(response.status);
  const body=await response.json();
  const text=(body.candidates?.[0]?.content?.parts||[]).filter(p=>!p.thought).map(p=>p.text||'').join('');
  try{return JSON.parse(text);}catch{throw Error('The task service returned no valid structured answer.');}
}

// Explicit processing choice. There is never a silent local-to-cloud fallback.
export function specialistRequest(getConfig,{local=fetch,json=hostedJson}={}) {
  return async(url,options)=>{
    const config=getConfig();
    if(config.specialistMode!=='hosted')return local(url,options);
    const body=JSON.parse(options.body);
    const value=await json({apiKey:config.apiKey,model:config.models?.specialist||config.models?.reasoning||MODELS.reasoning,messages:body.messages,signal:options.signal});
    return {ok:true,json:async()=>({message:{content:JSON.stringify(value)}})};
  };
}

export class ModelAccess {
  constructor(getKey,{textProbe,voiceProbe,list, json=hostedJson,cache,onCheck=()=>{}}={}) {
    this.getKey=getKey;this.textProbe=textProbe;this.voiceProbe=voiceProbe;this.list=list||listModels;this.json=json;this.generation=0;this.onCheck=onCheck;this.reset();
    if(this.getKey()&&cache?.fingerprint===this.fingerprint()&&cache.report?.checkedAt&&Object.values(cache.models||{}).every(valid)){
      this.models={...this.models,...cache.models};this.report=cache.report;
    }
  }
  reset(){this.generation++;this.models={...MODELS,specialist:MODELS.reasoning};this.report={status:'unchecked',message:'Test connection to check model access for your key.',checks:{}};this.pending=null;}
  fingerprint(){return createHash('sha256').update(this.getKey()||'').digest('hex');}
  snapshot(){return structuredClone(this.report);}
  check(){
    if(this.pending)return this.pending;
    const generation=this.generation,key=this.getKey();
    if(!key)return Promise.resolve({status:'missing-key',message:'Add your own API key first.',checks:{}});
    this.report={status:'checking',message:'Checking text, voice and task models with your key…',checks:{}};
    const pending=this.run(key,generation).then(result=>{if(generation===this.generation){this.models=result.models;this.report=result.report;this.onCheck({fingerprint:this.fingerprint(),models:this.models,report:this.report});}return this.snapshot();}).catch(()=>{if(generation===this.generation)this.report={status:'error',message:'Model access could not be checked. Check your account access or try again.',checks:{}};return this.snapshot();}).finally(()=>{if(this.pending===pending)this.pending=null;});
    this.pending=pending;return pending;
  }
  async run(apiKey,generation=this.generation){
    let advertised=[];try{advertised=await this.list(apiKey);}catch{/* Probe configured candidates when listing is unavailable. */}
    const ids=unique(advertised.map(m=>m.name));
    const text=ids.filter(id=>!/(live|audio|tts|image|robot|embedding|computer-use)/i.test(id));
    const fast=text.filter(id=>/flash|lite/i.test(id));
    const deep=text.filter(id=>/pro|hydrogen|reason/i.test(id));
    const models={...MODELS,specialist:MODELS.reasoning},checks={};
    const probe=async(role,candidates,fn)=>{
      if(generation===this.generation)this.report={...this.report,message:'Checking '+role+' access…',checks:{...checks}};
      for(const model of unique(candidates).slice(0,4)){
        try{await fn(model);checks[role]={ready:true,model};if(generation===this.generation)this.report.checks={...checks};return model;}
        catch(e){if([401,429].includes(e.providerStatus))break;}
      }
      checks[role]={ready:false,message:`${role} access was not verified. Check account permissions, quota or retry.`};return null;
    };
    const quick=await probe('conversation',[MODELS.quick,...fast,MODELS.fallback,...text],model=>this.textProbe({apiKey,model}));
    if(quick){models.quick=quick;models.fallback=quick;}
    const reasoning=quick&&await probe('reasoning',[MODELS.reasoning,...deep,quick],model=>model===quick?Promise.resolve():this.textProbe({apiKey,model}));
    if(reasoning)models.reasoning=reasoning;
    const specialist=await probe('screen and notes',[reasoning||MODELS.reasoning,quick||MODELS.quick,...fast],async model=>{
      const value=await this.json({apiKey,model,messages:[{role:'system',content:'This is a synthetic setup check. Return JSON {"ready":true}.'},{role:'user',content:'Check structured output with this synthetic image. No user data is present.',images:[pixel]}]});
      if(value.ready!==true)throw Error('Invalid structured output');
    });
    if(specialist)models.specialist=specialist;
    const voice=await probe('voice',[MODELS.voice,...ids.filter(id=>/live/i.test(id))],model=>this.voiceProbe({apiKey,model}));
    if(voice)models.voice=voice;
    const ready=!!(quick&&reasoning&&specialist&&voice);
    return {models,report:{status:ready?'ready':'partial',message:ready?'Voice, conversation and hosted task models are ready.':'Some model capabilities need attention. See the checks below.',checkedAt:new Date().toISOString(),checks}};
  }
}

async function listModels(apiKey){
  const result=[];let token='';
  for(let page=0;page<5;page++){
    const response=await fetch(`${api}/models?pageSize=100${token?'&pageToken='+encodeURIComponent(token):''}`,{headers:{'x-goog-api-key':apiKey},signal:AbortSignal.timeout(15000)});
    if(!response.ok)throw providerError(response.status);
    const data=await response.json();result.push(...(data.models||[]));token=data.nextPageToken;if(!token)break;
  }
  return result;
}
