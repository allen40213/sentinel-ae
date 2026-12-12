import {useEffect,useRef,useState} from 'react';
import {Pcm16Resampler} from './audio.mjs';
import {MeetingSegmenter,meetingCommand} from './meeting-audio.mjs';
export async function meetingApi(path='',body,method=body?'POST':'GET'){
 const r=await fetch('/api/meetings'+path,{method,headers:{'Content-Type':'application/json','X-Sentinel-Client':'1'},...(body?{body:JSON.stringify(body)}:{})});const data=await r.json();if(!r.ok)throw Error(data.error||'Meeting request failed.');return data;
}
export default function useMeetingCapture({onActive,onCommand}){
 const [model,setModel]=useState('idle'),[capturing,setCapturing]=useState(false),[backlog,setBacklog]=useState(0),[error,setError]=useState(''),[speakerPreparing,setSpeakerPreparing]=useState(false),[speakerReady,setSpeakerReady]=useState(false),[speakerError,setSpeakerError]=useState('');
 const r=useRef({queue:[],pending:[],busy:null,stream:null,worker:null,id:null,offset:0,stopping:false});const callbacks=useRef({onActive,onCommand});callbacks.current={onActive,onCommand};
 function release(){const s=r.current;s.stream?.getTracks().forEach(t=>t.stop());s.stream=null;s.node?.disconnect();s.source?.disconnect();void s.context?.close().catch(()=>{});s.context=null;setCapturing(false);callbacks.current.onActive(false);}
 function fail(message){setError(message);release();if(r.current.id)void meetingApi('/'+r.current.id+'/control',{action:'pause'}).catch(()=>{});}
 async function deliver(){const s=r.current;while(s.pending.length){const entry=s.pending[0];try{await meetingApi('/'+entry.meetingId+'/segments',entry.segment);}catch(e){if(!entry.segment.speakerTurnId||!e.message.includes('attribution expired'))throw e;const {speakerTurnId,...unidentified}=entry.segment;await meetingApi('/'+entry.meetingId+'/segments',{...unidentified,speakerState:'unavailable'});setSpeakerError('A speaker label expired after a restart. The passage was saved as unidentified.');}s.pending.shift();}}
 async function pump(){const s=r.current;if(s.busy||!s.queue.length)return;const entry=s.queue.shift();s.busy=entry;setBacklog(s.queue.length+1);s.worker.postMessage({type:'audio',id:entry.clientId,samples:entry.samples,meetingId:entry.meetingId,startMs:entry.startMs,speakerTracking:s.speakerTracking},[entry.samples.buffer]);s.timeout=setTimeout(()=>{s.worker?.terminate();s.worker=null;setModel('error');s.pending.push({meetingId:entry.meetingId,segment:{clientId:entry.clientId,text:'Transcription timed out; this audio passage was not recovered.',startMs:entry.startMs,endMs:entry.endMs,quality:'gap'}});for(const queued of s.queue)s.pending.push({meetingId:queued.meetingId,segment:{clientId:queued.clientId,text:'Transcription stopped before this passage could be processed.',startMs:queued.startMs,endMs:queued.endMs,quality:'gap'}});s.busy=null;s.queue=[];setBacklog(0);fail('Transcription stopped. Capture gaps are flagged; prepare the speech model again to resume.');void deliver().catch(()=>{});},120000);}
 async function prepareSpeakers(){if(speakerPreparing)return;setSpeakerPreparing(true);setSpeakerError('');try{await meetingApi('/speaker-engine/prepare',{});setSpeakerReady(true);}catch{setSpeakerReady(false);setSpeakerError('Local voice tracking is unavailable. Retry preparation, or turn off voice tracking to continue with unidentified speakers.');}finally{setSpeakerPreparing(false);}}
 function prepare(){void prepareSpeakers();const s=r.current;if(s.worker)return;setModel('loading');setError('');s.worker=new Worker(new URL('./meeting-worker.js',import.meta.url),{type:'module'});s.worker.onmessage=async({data})=>{
   if(data.type==='ready'){setModel('ready');return;}
   const entry=s.busy;if(!entry){setModel('error');s.worker?.terminate();s.worker=null;setError('Local speech could not be prepared. Retry preparation; if it continues, rerun the local speech setup.');return;}
   clearTimeout(s.timeout);
   const commands=[];const passages=data.type==='error'?[{text:'',startMs:entry.startMs,endMs:entry.endMs}]:data.passages||[];
   for(let i=0;i<passages.length;i++){const passage=passages[i],command=s.commands?meetingCommand(passage.text):null;if(command){commands.push(command);continue;}
    s.pending.push({meetingId:entry.meetingId,segment:{...passage,clientId:entry.clientId+'-'+i,text:passage.text?.trim()||'This audible passage could not be transcribed.',quality:passage.text?.trim()?entry.quality:'gap'}});}
   if(data.speakerUnavailable)setSpeakerError('Voice tracking was unavailable for a passage. Its transcript is retained with an unidentified speaker.');
   try{await deliver();}catch{fail('Transcript delivery stopped. Keep this page open and retry saving; captured text is still held here.');}
   s.busy=null;setBacklog(s.queue.length);for(const command of commands)callbacks.current.onCommand(command);if(data.type==='error')fail('A passage could not be transcribed. Listening paused; the gap is flagged.');void pump();
 };s.worker.onerror=()=>{fail('Local transcription stopped unexpectedly. Prepare the model again.');setModel('error');s.worker?.terminate();s.worker=null;};s.worker.postMessage({type:'load'});}
 async function start(options,existing,commands=false){const s=r.current;if(model!=='ready')throw Error('Prepare the local speech model first.');if(s.busy||s.queue.length||s.pending.length)throw Error('Wait for captured speech to finish and retry saving first.');setError('');s.stopping=false;callbacks.current.onActive(true);
   try{
     // The chooser must be called directly from this user gesture.
     const stream=options.source==='tab'?await navigator.mediaDevices.getDisplayMedia({video:true,audio:true}):await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true},video:false});s.stream=stream;
     if(!stream.getAudioTracks().length)throw Error('This source did not provide audio. Select a tab with Share audio enabled, or use the microphone.');
     const meeting=existing?await meetingApi('/'+existing.id+'/control',{action:'resume'}):await meetingApi('',options);s.id=meeting.id;s.speakerTracking=meeting.speakerTracking&&speakerReady;s.commands=commands&&options.source==='microphone';
     s.offset=existing?Math.max(0,...(existing.segments||[]).map(x=>x.endMs)):0;
     const context=new AudioContext();s.context=context;await context.resume();await context.audioWorklet.addModule('/meeting-audio-capture.js');
     const resampler=new Pcm16Resampler(context.sampleRate);s.segmenter=new MeetingSegmenter(segment=>{const item={...segment,startMs:segment.startMs+s.offset,endMs:segment.endMs+s.offset,clientId:crypto.randomUUID(),meetingId:s.id};s.queue.push(item);setBacklog(s.queue.length+(s.busy?1:0));void pump();if(s.queue.length>=4)fail('Transcription fell behind. Listening paused so the captured passages can finish. Resume when ready.');},{maxSeconds:10});
     s.node=new AudioWorkletNode(context,'meeting-capture');s.source=context.createMediaStreamSource(new MediaStream(stream.getAudioTracks()));s.source.connect(s.node);s.node.connect(context.destination);
     s.node.port.onmessage=({data})=>{if(!s.stream)return;const bytes=resampler.encode(data),view=new DataView(bytes.buffer),audio=new Float32Array(bytes.length/2);for(let i=0;i<audio.length;i++)audio[i]=view.getInt16(i*2,true)/32768;s.segmenter.push(audio);};
     stream.getTracks().forEach(track=>track.onended=()=>{if(s.stream){s.segmenter.flush();fail('The selected audio source ended. Your captured passages remain available.');}});setCapturing(true);return meeting;
   }catch(e){release();if(s.id)await meetingApi('/'+s.id+'/control',{action:'pause'}).catch(()=>{});throw e;}
 }
 async function pause(){const s=r.current;s.segmenter?.flush();release();if(s.id)await meetingApi('/'+s.id+'/control',{action:'pause'});}
 async function drain(){const s=r.current;while(s.busy||s.queue.length)await new Promise(resolve=>setTimeout(resolve,100));await deliver();}
 async function stop(){const s=r.current;s.segmenter?.flush();release();await drain();return meetingApi('/'+s.id+'/finish',{});}
 useEffect(()=>{const interval=setInterval(()=>{const s=r.current;if(!s.stream||!s.id)return;void meetingApi('/'+s.id+'/control',{action:'heartbeat'}).then(m=>{if(m.status!=='listening'){s.segmenter?.flush();fail('The meeting was paused by the server. Resume explicitly.');}}).catch(()=>fail('Connection lost. Listening paused; captured speech will finish locally.'));},10000);
 const leave=()=>{const s=r.current;s.stream?.getTracks().forEach(t=>t.stop());if(s.id)void fetch('/api/meetings/'+s.id+'/control',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','X-Sentinel-Client':'1'},body:JSON.stringify({action:'pause'})});};window.addEventListener('pagehide',leave);return()=>{clearInterval(interval);window.removeEventListener('pagehide',leave);leave();clearTimeout(r.current.timeout);r.current.worker?.terminate();void r.current.context?.close().catch(()=>{});};},[]);
 return {model,prepare,prepareSpeakers,speakerPreparing,speakerReady,speakerError,capturing,backlog,error,start,pause,stop,drain};
}
