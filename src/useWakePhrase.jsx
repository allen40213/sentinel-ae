import {useEffect,useRef,useState} from 'react';
import {Pcm16Resampler} from './audio.mjs';

export default function useWakePhrase({enabled,suspended,onWake,onPause}){
  const [ready,setReady]=useState(false),[state,setState]=useState('off'),[error,setError]=useState(''),[attempt,setAttempt]=useState(0);
  const worker=useRef(null),onWakeRef=useRef(onWake),onPauseRef=useRef(onPause),suspendedRef=useRef(suspended),busy=useRef(false),lastWake=useRef(0);
  onWakeRef.current=onWake;onPauseRef.current=onPause;suspendedRef.current=suspended;
  useEffect(()=>{
    if(!enabled){setReady(false);setState('off');setError('');return;}
    setState('loading');setError('');setReady(false);busy.current=false;
    const instance=new Worker(new URL('./wake-worker.js',import.meta.url),{type:'module'});worker.current=instance;
    instance.onmessage=event=>{
      if(event.data.type==='ready'){setReady(true);return;}
      if(event.data.type==='error'){setError(event.data.message);setState('error');setReady(false);return;}
      if(event.data.type==='result'){
        busy.current=false;
        if(event.data.pause&&!suspendedRef.current){onPauseRef.current?.();return;}
        if(event.data.detected&&!suspendedRef.current&&Date.now()-lastWake.current>8000){lastWake.current=Date.now();onWakeRef.current?.();}
      }
    };
    instance.onerror=()=>{setError('Hands-free listening is unavailable in this browser. You can still use the call button.');setState('error');setReady(false);};
    instance.postMessage({type:'load'});
    return()=>{instance.terminate();worker.current=null;busy.current=false;};
  },[enabled,attempt]);
  useEffect(()=>{
    if(!enabled||!ready)return;
    if(suspended){setState('paused');return;}
    let disposed=false,stream,context,source,capture,silence;
    function release(){stream?.getTracks().forEach(t=>t.stop());source?.disconnect();if(capture){capture.port.onmessage=null;capture.disconnect();}silence?.disconnect();if(context&&context.state!=='closed')void context.close();}
    (async()=>{
      try{
        setState('permission');
        if(!navigator.mediaDevices?.getUserMedia||!window.AudioContext)throw Error();
        stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true},video:false});
        if(disposed){release();return;}
        context=new AudioContext();await context.resume();if(disposed){release();return;}
        await context.audioWorklet.addModule('/audio-capture.js');if(disposed){release();return;}
        const encoder=new Pcm16Resampler(context.sampleRate);
        source=context.createMediaStreamSource(stream);capture=new AudioWorkletNode(context,'sentinel-capture');silence=context.createGain();silence.gain.value=0;
        source.connect(capture);capture.connect(silence);silence.connect(context.destination);
        let chunks=[],samples=0,speechSamples=0,quietSamples=0,preRoll=[];
        capture.port.onmessage=event=>{
          if(disposed||suspendedRef.current||busy.current)return;
          const bytes=encoder.encode(event.data),view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),audio=new Float32Array(bytes.length/2);
          let power=0;for(let i=0;i<audio.length;i++){audio[i]=view.getInt16(i*2,true)/32768;power+=audio[i]*audio[i];}
          const talking=Math.sqrt(power/Math.max(1,audio.length))>0.012;
          if(!samples&&!talking){preRoll.push(audio);if(preRoll.length>6)preRoll.shift();return;}
          if(!samples){chunks=preRoll;preRoll=[];samples=chunks.reduce((n,c)=>n+c.length,0);}
          chunks.push(audio);samples+=audio.length;
          if(talking){speechSamples+=audio.length;quietSamples=0;}else quietSamples+=audio.length;
          if(quietSamples>8800||samples>=80000){
            if(speechSamples>=4800&&worker.current){const utterance=new Float32Array(samples);let offset=0;for(const chunk of chunks){utterance.set(chunk,offset);offset+=chunk.length;}busy.current=true;worker.current.postMessage({type:'audio',samples:utterance},[utterance.buffer]);}
            chunks=[];samples=0;speechSamples=0;quietSamples=0;preRoll=[];
          }
        };
        setState('listening');
      }catch(e){if(!disposed){setError(e.name==='NotAllowedError'?'Allow microphone access to use hands-free listening.':'Your microphone could not start for hands-free mode. Check your audio device and try again.');setState('error');release();}}
    })();
    return()=>{disposed=true;release();};
  },[enabled,ready,suspended,attempt]);
  return {state,error,retry:()=>setAttempt(a=>a+1)};
}
