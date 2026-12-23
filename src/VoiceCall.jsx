import React,{useEffect,useRef,useState} from 'react';
import { Mic,MicOff,PhoneOff,Phone,Square,LoaderCircle,ShieldCheck,Check,X,Minus,Maximize2 } from 'lucide-react';
import SentinelOrb from './SentinelOrb.jsx';
import { Pcm16Resampler,base64Audio,VoicePlayback } from './audio.mjs';

const micError=error=>error.name==='NotAllowedError'?'Microphone access was not allowed. Allow this site to use your microphone, then call again.':error.name==='NotFoundError'?'No microphone was found. Connect one and try again.':error.name==='NotReadableError'?'Your microphone is in use or unavailable. Check your audio device and try again.':'Your microphone could not start. Try calling from an up-to-date browser.';

export default function VoiceCall({chatId,topic='',name='Sentinel',onEnd,onUpdate,onPauseHandsFree,approvals=[],onDecision}){
  const [minimized,setMinimized]=useState(false),[contextStatus,setContextStatus]=useState(''),[energy,setEnergy]=useState(0);
  const [status,setStatus]=useState('connecting'),[error,setError]=useState(''),[muted,setMuted]=useState(false),[speaking,setSpeaking]=useState(false),[caption,setCaption]=useState({user:'',assistant:''}),[elapsed,setElapsed]=useState(0),[attempt,setAttempt]=useState(0),[action,setAction]=useState('');
  const dialog=useRef(),resources=useRef(null),mutedRef=useRef(false),updateRef=useRef(onUpdate);
  updateRef.current=onUpdate;
  useEffect(()=>{dialog.current.showModal();return()=>dialog.current?.close();},[]);
  useEffect(()=>{
    let disposed=false;
    const r={closed:false,ready:false,stream:null,context:null,socket:null,source:null,capture:null,silence:null,playback:null};resources.current=r;
    mutedRef.current=false;setMuted(false);setSpeaking(false);setError('');setStatus('connecting');setAction('');setCaption({user:'',assistant:''});setElapsed(0);
    function release(){
      if(r.closed)return;r.closed=true;r.ready=false;
      r.stream?.getTracks().forEach(track=>track.stop());
      if(r.capture){r.capture.port.onmessage=null;r.capture.disconnect();}
      r.source?.disconnect();r.silence?.disconnect();r.playback?.close();
      if(r.context&&r.context.state!=='closed')void r.context.close();
      if(r.socket?.readyState===WebSocket.OPEN)r.socket.send(JSON.stringify({type:'end'}));
      r.socket?.close();
    }
    r.release=release;
    function fail(message){if(disposed||r.closed)return;setError(message);setStatus('error');setSpeaking(false);release();updateRef.current?.();}
    const pageHidden=()=>release();window.addEventListener('pagehide',pageHidden);
    (async()=>{
      if(!navigator.mediaDevices?.getUserMedia||!window.AudioContext){fail('Voice needs microphone support. Open Sentinel in a current browser and call again.');return;}
      try{
        r.context=new AudioContext();await r.context.resume();
        if(disposed||r.closed)return;
        if(!r.context.audioWorklet){fail('This browser does not support live audio. Try another current browser.');return;}
        try{r.stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true},video:false});}catch(e){fail(micError(e));return;}
        if(disposed||r.closed){r.stream.getTracks().forEach(track=>track.stop());return;}
        await r.context.audioWorklet.addModule('/audio-capture.js');
        if(disposed||r.closed)return;
        const encoder=new Pcm16Resampler(r.context.sampleRate);
        r.playback=new VoicePlayback(r.context,value=>{if(!disposed&&!r.closed)setSpeaking(value);});
        r.source=r.context.createMediaStreamSource(r.stream);
        r.capture=new AudioWorkletNode(r.context,'sentinel-capture');
        r.silence=r.context.createGain();r.silence.gain.value=0;
        r.source.connect(r.capture);r.capture.connect(r.silence);r.silence.connect(r.context.destination);
        const scheme=location.protocol==='https:'?'wss:':'ws:';
        r.socket=new WebSocket(`${scheme}//${location.host}/api/voice?chatId=${encodeURIComponent(chatId)}&topic=${encodeURIComponent(topic.slice(0,1000))}`);
        r.capture.port.onmessage=event=>{
          if(!r.ready||r.closed||mutedRef.current||r.socket.readyState!==WebSocket.OPEN)return;
          if(r.socket.bufferedAmount>256000){fail('The connection is too slow for a live call. Try calling again.');return;}
          const now=performance.now();if(now-(r.meterAt||0)>100){r.meterAt=now;const samples=event.data;let sum=0;for(const value of samples)sum+=value*value;setEnergy(Math.min(1,Math.sqrt(sum/samples.length)*8));}const bytes=encoder.encode(event.data);if(bytes.length)r.socket.send(JSON.stringify({type:'audio',data:base64Audio(bytes)}));
        };
        r.socket.onmessage=event=>{
          if(disposed||r.closed)return;
          try{
            const message=JSON.parse(event.data);
            if(message.type==='control'&&message.action==='mute')mute();
            if(message.type==='context_status')setContextStatus(message.message);
            if(message.type==='ready'){r.ready=true;setStatus('connected');dialog.current?.close();setMinimized(true);void fetch('/api/context/restore',{method:'POST',headers:{'X-Sentinel-Client':'1'}}).then(r=>r.json()).then(result=>setContextStatus(result.message)).catch(()=>setContextStatus('Call connected. Previous application context is unavailable.'));}
            if(message.type==='audio')r.playback.play(message.data,message.mimeType);
            if(message.type==='transcript')setCaption(old=>({...old,[message.role]:message.text}));
            if(message.type==='interrupted'){r.playback.stop();setCaption(old=>({...old,assistant:''}));}
            if(message.type==='tool'){if(message.ok&&['check_access_barriers','prepare_barrier_feedback'].includes(message.name))window.dispatchEvent(new Event('sentinel-access-result'));setAction(message.ok?({prepare_barrier_feedback:'Local report prepared. Open Access help to review.',check_access_barriers:'Check complete. Open Access help for local details.',create_goal:'Goal created',update_goal:'Goal updated',propose_memory:'Memory awaiting your approval',save_document:'Document saved',schedule_reminder:'Reminder set',search_web:'Opening search in Sentinel’s browser',open_search_result:'Opening the selected result',start_computer_task:'Computer task started',get_task_status:'Task status checked',recall_conversations:'Earlier conversations retrieved',search_vault:'Vault recall checked',my_sentinel:'Preferences checked',propose_access_preference:'Preference awaiting review',propose_vault_note:'Note awaiting review',computer_status:'Computer connection checked',stop_computer_task:'Task stopped'})[message.name]||'Action completed':'Action needs attention');updateRef.current?.();}if(message.type==='turn_complete'||message.type==='task_update')updateRef.current?.();if(message.type==='handsfree_pause')onPauseHandsFree?.();
            if(message.type==='task_update'){
              const task=message.task;
              setAction(task.error||task.progress||(task.status==='done'?'Task complete and checked':'Task updated'));
            }
            if(message.type==='error')fail(message.message);
            if(message.type==='ended'&&message.userRequested){release();onEnd();return;}if(message.type==='ended'){setError(message.reason||'The call ended. Call again whenever you’re ready.');setStatus('ended');release();updateRef.current?.();}
          }catch{fail('A voice response could not be played. Please call again.');}
        };
        r.socket.onerror=()=>fail('The voice connection could not start. Please call again.');
        r.socket.onclose=()=>{if(!r.closed)fail('The voice connection ended. You can call again.');};
      }catch{fail('Voice could not start. Check your audio device and try again.');}
    })();
    return()=>{disposed=true;window.removeEventListener('pagehide',pageHidden);release();};
  },[chatId,topic,attempt]);
  useEffect(()=>{if(status!=='connected')return;const timer=setInterval(()=>setElapsed(s=>s+1),1000);return()=>clearInterval(timer);},[status]);
  useEffect(()=>{if(status!=='connected')return;void fetch('/api/context/orb',{method:'POST',headers:{'Content-Type':'application/json','X-Sentinel-Client':'1'},body:JSON.stringify({mode:muted?'Muted':speaking?'Speaking':'Listening',muted})}).catch(()=>{});},[status,speaking,muted]);
  function end(){resources.current?.release?.();onEnd();}
  function expand(){setMinimized(false);dialog.current?.showModal();}
  function minimize(){dialog.current?.close();setMinimized(true);}
  async function stopTasks(){await fetch('/api/computer/stop',{method:'POST',headers:{'X-Sentinel-Client':'1'}});updateRef.current?.();}
  function mute(){const next=!mutedRef.current;mutedRef.current=next;setMuted(next);resources.current?.stream?.getAudioTracks().forEach(t=>{t.enabled=!next;});if(next&&resources.current?.socket?.readyState===WebSocket.OPEN)resources.current.socket.send(JSON.stringify({type:'mute'}));}
  function interrupt(){resources.current?.playback?.stop();if(resources.current?.socket?.readyState===WebSocket.OPEN)resources.current.socket.send(JSON.stringify({type:'interrupt'}));}
  async function decide(id,decision){await onDecision(id,decision);if(resources.current?.socket?.readyState===WebSocket.OPEN)resources.current.socket.send(JSON.stringify({type:'refresh_context'}));}
  const label=status==='connecting'?'Connecting…':status==='error'?'Let’s reconnect':status==='ended'?'Call ended':muted?'Microphone muted':speaking?`${name} is speaking`:'Listening to you';
  return <>{minimized&&<section className="call-dock" aria-label={`Active voice call with ${name}`}><SentinelOrb mini speaking={speaking} energy={energy}/><div><strong role="status">{label}</strong>{contextStatus&&<p>{contextStatus}</p>}{error&&<p role="alert">{error}</p>}</div><button aria-label="Show voice call" onClick={expand}><Maximize2 size={20}/></button><button aria-label="Stop computer tasks" onClick={()=>void stopTasks()}><Square size={20}/></button><button aria-label={muted?'Unmute microphone':'Mute microphone'} aria-pressed={muted} onClick={mute}>{muted?<MicOff size={20}/>:<Mic size={20}/>}</button><button className="hangup" aria-label="End voice call" onClick={end}><PhoneOff size={20}/></button></section>}<dialog ref={dialog} className="voice-dialog" aria-label={`Voice call with ${name}`} onCancel={e=>{e.preventDefault();end();}}>
    <button className="voice-minimize" onClick={minimize} aria-label="Minimize call and return to your work"><Minus size={22}/></button>
    <div className="voice-top"><span className="eyebrow">A CONVERSATION WITH {name.toUpperCase()}</span><span className="call-time">{Math.floor(elapsed/60).toString().padStart(2,'0')}:{(elapsed%60).toString().padStart(2,'0')}</span></div>
    <SentinelOrb speaking={speaking} energy={energy}/>
    <h2>{name}</h2><p className="voice-status" role="status">{status==='connecting'&&<LoaderCircle className="spin" size={14}/>}<span>{label}</span></p>
    {error?<p className="voice-error" role="alert">{error}</p>:<p className="voice-hint">Just speak naturally. You can interrupt me at any time.</p>}
    <div className="voice-captions" aria-label="Live conversation captions">{caption.user&&<div><small>You</small><p>{caption.user}</p></div>}{caption.assistant&&<div><small>{name}</small><p>{caption.assistant}</p></div>}</div>
    {approvals.map(item=><div className="voice-approval" key={item.id}><span className="eyebrow">{item.type==='vault_write'?'REVIEW NOTE: '+item.path:'MAY I REMEMBER THIS?'}</span><p>{item.content}</p><div className="row"><button onClick={()=>decide(item.id,'approved').catch(()=>{})}><Check size={15}/> {item.type==='vault_write'?'Save note':item.type==='access_preference'?'Save preference':'Remember'}</button><button onClick={()=>decide(item.id,'rejected').catch(()=>{})}><X size={15}/> No thanks</button></div></div>)}
    {action&&<p className="voice-action-result" role="status"><Check size={17}/>{action}</p>}
    <p className="spoken-controls">Say “end call” to hang up.</p>
    <div className="call-controls">{['error','ended'].includes(status)?<button className="call-control retry" onClick={()=>setAttempt(a=>a+1)}><Phone size={23}/><span>Call again</span></button>:<><button className={'call-control '+(muted?'active':'')} disabled={status!=='connected'} onClick={mute} aria-pressed={muted} aria-label={muted?'Unmute microphone':'Mute microphone'}>{muted?<MicOff size={23}/>:<Mic size={23}/>}<span>{muted?'Unmute':'Mute'}</span></button><button className="call-control" disabled={status!=='connected'} onClick={interrupt} aria-label="Interrupt Sentinel"><Square size={21}/><span>Interrupt</span></button></>}<button className="call-control hangup" onClick={end} aria-label="End voice call"><PhoneOff size={23}/><span>End call</span></button></div>
    <p className="voice-privacy"><ShieldCheck size={12}/> Audio streams only during this call. Text transcripts stay in this chat.</p>
  </dialog></>;
}
