import React,{useEffect,useState} from 'react';
import { Monitor,Phone,Square,Check,X } from 'lucide-react';
import Markdown from 'react-markdown';

export default function ComputerPanel({chatId,specialistMode,computer,approvals,onDecision,onVoice,onRefresh}){
  const [scene,setScene]=useState(null),[screen,setScreen]=useState(false),[stamp,setStamp]=useState(0),[error,setError]=useState('');
  const [checking,setChecking]=useState('');
  const [query,setQuery]=useState(''),[opening,setOpening]=useState(false);
  async function browse(action,body){
    if(opening||active)return;
    setOpening(true);setError('');
    try{
      const response=await fetch('/api/computer/'+action,{
        method:'POST',headers:{'Content-Type':'application/json','X-Sentinel-Client':'1'},
        body:JSON.stringify({chatId,...body})
      });
      const result=await response.json();
      if(!response.ok){setError(result.error||'Could not open the browser.');return;}
      if(action==='search')setQuery('');
      await onRefresh();
    }catch{setError('Cannot reach the Sentinel server. Check task progress before trying again.');}
    finally{setOpening(false);}
  }
  async function checkConnection(reconnect=false){
    if(checking)return;
    setChecking(reconnect?'Connecting to the Linux desktop…':'Checking the browser and desktop…');
    setError('');
    try{
      const response=await fetch(reconnect?'/api/computer/reconnect':'/api/computer',reconnect?{
        method:'POST',headers:{'Content-Type':'application/json','X-Sentinel-Client':'1'},body:JSON.stringify({action:'connect-desktop'})
      }:{});
      const result=await response.json();
      if(!response.ok)setError(result.error||'Connection check failed.');
      if(reconnect&&result.connected)setScene(null);
      await onRefresh();
    }catch{setError('Cannot reach the Sentinel server. Check that the local app is running.');}
    finally{setChecking('');}
  }
  const [workContext,setWorkContext]=useState(null);
  useEffect(()=>{
    void checkConnection();
    void fetch('/api/context/status').then(r=>r.json()).then(setWorkContext).catch(()=>{});
    const read=()=>fetch('/api/computer/scene').then(r=>r.json()).then(setScene).catch(()=>{});
    void read();const timer=setInterval(()=>{void read();setStamp(Date.now());},2500);return()=>clearInterval(timer);
  },[]);
  async function stop(){try{const response=await fetch('/api/computer/stop',{method:'POST',headers:{'X-Sentinel-Client':'1'}});if(!response.ok)throw Error();await onRefresh();}catch{setError('The stop request could not reach the server.');}}
  const tasks=computer?.tasks||[],active=tasks.some(t=>['queued','running','awaiting_approval'].includes(t.status));
  const regions=Object.groupBy(scene?.nodes||[],node=>node.region||'page');
  async function decide(id,decision){try{await onDecision(id,decision);setError('');}catch(e){setError(e.message);}}
  return <div className="computer-panel">
    <div className="computer-heading"><div><h1><Monitor aria-hidden="true"/> Sentinel’s computer</h1><p role="status">{checking||computer?.message||'Checking the local computer…'}</p></div><button className="button secondary" onClick={stop} disabled={!active}><Square size={17}/> Stop tasks</button></div>
    <div className="computer-voice-actions">
      <button className="button secondary" disabled={!!checking} onClick={()=>checkConnection()}>Check connection</button>
      {computer?.canReconnect&&<button className="button" aria-describedby="desktop-connect-info" disabled={active||!!checking} onClick={()=>checkConnection(true)}>Connect desktop</button>}
    </div>
    {computer?.canReconnect&&<p id="desktop-connect-info" className="computer-boundary">Connect desktop starts Docker Desktop on this Mac if needed and reconnects to your existing Linux workspace. Its browser has its own tabs. {active?'Finish or stop your tasks first.':''}</p>}
    <p className="computer-boundary">A dedicated browser, with an optional Linux desktop. It uses a separate browser session from your personal browser. {specialistMode==='hosted'?'Relevant screen observations and screenshots use your connected API service.':'Screen interpretation uses your local model.'} Citrix access has not been verified.</p>
    <section className="computer-scene" aria-labelledby="web-title">
      <h2 id="web-title">Search the web</h2>
      <p id="web-hint">Say “Search the web for…” during a call. Sentinel opens a result full screen on this computer. Then try “Open result two” or “Read the headings on this page.”</p>
      <form className="web-search" role="search" aria-label="Public web" onSubmit={e=>{e.preventDefault();void browse('search',{query});}}>
        <label htmlFor="web-query">Public search terms</label>
        <input type="search" id="web-query" aria-describedby="web-hint" value={query} maxLength={4000} onChange={e=>setQuery(e.target.value)}/>
        <button className="button" disabled={active||opening||!query.trim()}>Search and open</button>
      </form>
    </section>
    <section className="computer-scene"><h2>Your work window</h2><p>{workContext?.accessibilityAvailable?'Local Accessibility access is available.':'The Mac companion needs Accessibility permission to read controls in your work application.'} {workContext?.boundApp?`Current application: ${workContext.boundApp}.`:'No work application is currently bound.'}</p><p>During a call, switch to your work and say “use this window.”</p>{!workContext?.accessibilityAvailable&&<details><summary>Set up local work-window access</summary><p>In System Settings → Privacy &amp; Security → Accessibility, add and enable Sentinel Context. Its location is:</p><p className="computer-url">data/SentinelContext.app (inside your Sentinel project folder)</p><p>This lets the local companion read interface labels and relationships. It does not establish Citrix compatibility.</p></details>}</section>
    <div className="computer-voice-actions"><button className="button" onClick={()=>onVoice('Inspect your computer now. Describe the current screen by regions, focus, selection and spatial relationships. Use your computer specialist; do not guess.')}><Phone size={18}/> Ask what’s on screen</button><button className="button secondary" onClick={()=>onVoice('Help me do a task in your own browser or computer. Ask what I want to accomplish, then use your tools.')}><Phone size={18}/> Give Sentinel a task</button></div>
    {error&&<p role="alert">{error}</p>}
    {approvals.filter(a=>a.type==='computer_action'&&a.status==='pending').map(a=><section className="computer-approval" key={a.id} aria-label="Computer action awaiting your approval"><h2>Review this action</h2><p>{a.content}</p><p>Say “approve action” or “reject action” in a call after Sentinel reads the action. Approval expires after two minutes or when its target changes.</p><div className="row"><button className="button" onClick={()=>decide(a.id,'approved')}><Check size={17}/> Approve action</button><button className="button secondary" onClick={()=>decide(a.id,'rejected')}><X size={17}/> Reject action</button></div></section>)}
    <section className="computer-scene" aria-label="Accessible screen overview"><h2>Current interface</h2>{scene?.title?<><p><strong>{scene.title}</strong></p><p className="computer-url">{scene.url}</p>{scene.selection&&<p>Selected text: {scene.selection}</p>}<p>Observed {new Date(scene.capturedAt).toLocaleTimeString()}. {scene.coverage}. Source: {scene.source}.</p><nav aria-label="Screen regions">{Object.entries(regions).map(([region,nodes])=><details key={region}><summary>{region} · {nodes.length} controls and headings</summary><ul>{nodes.map(node=><li key={node.ref}><strong>{node.name||'Unlabelled '+node.role}</strong> — {node.role}{node.focused?', focused':''}{node.disabled?', unavailable':''}. Position {node.bounds.x}, {node.bounds.y}.<button className="text-button" onClick={()=>onVoice(`Inspect the current interface. Explain the ${JSON.stringify(node.name||node.role)} item in the ${region} region and its relationship to nearby controls. Ask what I want to do with it.`)}>Discuss this item</button></li>)}</ul></details>)}</nav></>:<p>Ask Sentinel to inspect its computer or open a website. Observed regions and controls will appear here.</p>}</section>
    <section className="computer-tasks"><h2>Task progress</h2>{tasks.length?tasks.map(task=><article key={task.id}><h3>{task.goal}</h3><p role="status">{task.status.replaceAll('_',' ')}{task.progress&&!task.error?' · '+task.progress:''}</p>{task.result&&(task.sources?.length?<details><summary>Search and page details</summary><p style={{whiteSpace:'pre-wrap'}}>{task.result}</p></details>:<Markdown>{task.result}</Markdown>)}{task.error&&<p>{/SpacesdNotAvailable|cua-spacesd is not available/i.test(task.error)?'The Linux desktop was offline when this task ran. Check the current connection above. The task was not retried.':task.error}</p>}{task.chatId===chatId&&task.sources?.length>0&&<details className="web-results"><summary>{task.sources.length} results · Open in Sentinel’s browser</summary><ol>{task.sources.map((source,i)=><li key={i}><button className="text-button" disabled={active||opening} onClick={()=>browse('result',{searchId:task.id,position:i+1})}>Open result {i+1} · {source.title}</button></li>)}</ol></details>}</article>):<p>No delegated tasks yet. Speak to Sentinel to begin.</p>}</section>
    <button className="button secondary" aria-expanded={screen} onClick={()=>setScreen(v=>!v)}><Monitor size={17}/>{screen?'Hide computer screen':'Show computer screen'}</button>{screen&&<img className="computer-screen" src={'/api/computer/screen?t='+stamp} alt={`Sentinel’s workspace. ${scene?.title||'Use the interface overview above for accessible navigation.'}`}/>}
  </div>;
}
