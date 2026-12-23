import React,{useEffect,useRef,useState} from 'react';
import {ShieldCheck,Phone,Volume2} from 'lucide-react';
import './access-help.css';

function download(text){
  const url=URL.createObjectURL(new Blob([text],{type:'text/plain'}));
  const a=document.createElement('a');a.href=url;a.download='access-feedback.txt';a.click();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
}

function Report({issue,targets,api,close,read,own}){
  const [form,setForm]=useState({method:'compose',destination:own?'allen40213/sentinel-ae':'',title:'Accessibility feedback — '+issue.name,body:issue.report});
  const [review,setReview]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[result,setResult]=useState(null);
  const active=useRef(null), heading=useRef(), mounted=useRef(false);
  const cancel=id=>api('/access/cancel',{id}).catch(()=>{});
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;if(active.current)void cancel(active.current);};},[]);
  useEffect(()=>{heading.current?.focus();if(!review)return;
    const timer=setTimeout(()=>{if(!active.current)return;edit();setError('Review expired. Review again before sharing.');},Math.max(0,review.expires-Date.now()));
    return()=>clearTimeout(timer);
  },[review,result]);
  function edit(){
    if(active.current)void cancel(active.current);
    active.current=null;setReview(null);setError('');window.speechSynthesis?.cancel();
  }
  const field=name=>({required:true,value:form[name],onChange:e=>setForm({...form,[name]:e.target.value})});
  async function preview(e){
    e.preventDefault();if(busy)return;setBusy(true);setError('');
    try{const r=await api('/access/review',form);
      if(!mounted.current){void cancel(r.id);return;}
      active.current=r.id;setReview(r);
    }catch(e){setError(e.message);}finally{setBusy(false);}
  }
  async function approve(){
    if(!review||!active.current||busy)return;
    active.current=null;setBusy(true);window.speechSynthesis?.cancel();
    try{setResult(await api('/access/approve',{id:review.id,payload:review.payload,decision:'approve'}));}
    catch(e){setResult({message:review.payload.method==='github'?'Unable to verify delivery. Check the repository before trying again.':e.message});}
    finally{setReview(null);setBusy(false);}
  }
  const exact=review?.payload;
  const channel=form.method==='email'?'Email draft':form.method==='github'?'Post directly on GitHub':'GitHub draft';
  return <section className="ah-card" aria-label="Developer feedback">
    <h2 ref={heading} tabIndex={-1}>{result?'Report status':review?'Check before sharing':'Report a barrier'}</h2>
    {result?<>{result.sent?<p>GitHub confirmed your issue. <a href={result.url} target="_blank" rel="noreferrer">View the receipt</a></p>:result.draft?<><p>The draft is ready. Open it and submit separately. Sentinel cannot verify delivery from another app.</p>
      <a className="ah-button" href={result.draft} target="_blank" rel="noreferrer">Open approved {form.method==='email'?'email':'GitHub'} draft</a></>:<p role="alert">{result.message}</p>}
      <button onClick={()=>download(form.title+'\n\n'+form.body)}>Save a copy</button> <button onClick={close}>Done</button></>:
    review?<><p><strong>{channel} for {exact.destination}</strong></p>
      <p>{exact.method==='github'?'This posts immediately using the configured GitHub account. Treat the issue as public.':exact.method==='compose'?'Opening the resulting link shares the contents with GitHub. The text may appear in browser history. Submit separately on GitHub.':'Opening the resulting link transfers the text to your email app. You choose whether to send it there.'} No attachments. Review expires in two minutes.</p>
      <h3>{exact.title}</h3><p className="ah-copy">{exact.body}</p>
      <button onClick={()=>read([channel,exact.destination,exact.title,exact.body].join('. '))}>Read exact report</button>
      <div><button disabled={busy} onClick={edit}>Edit</button> <button disabled={busy} onClick={()=>{edit();close();}}>Cancel report</button>
      <button className="ah-primary" disabled={busy} onClick={approve}>{busy?'Checking…':exact.method==='github'?'Approve and post issue':'Approve draft handoff'}</button></div></>:
    <form onSubmit={preview}>
      <p>Only the text you review will be shared. Add the step that blocked you and a fictional example. Leave out work data, account details and private links. No page text or selectors are copied automatically.</p>
      <label>Delivery<select disabled={busy} value={form.method} onChange={e=>setForm({...form,method:e.target.value,destination:''})}>
        <option value="compose">GitHub draft · submit on GitHub</option><option value="email">Email draft · send in my email app</option>
        {targets.length>0&&<option value="github">Direct GitHub issue · post after approval</option>}
      </select></label>
      <p>Confirm the developer’s official channel independently. Use allen40213/sentinel-ae only for Sentinel itself. GitHub issues may be public.</p>
      {form.method==='github'?<label>Configured repository<select disabled={busy} {...field('destination')}><option value="">Choose a repository</option>{targets.map(t=><option key={t}>{t}</option>)}</select></label>:
        <label>{form.method==='email'?'Developer email':'GitHub owner/repository'}<input disabled={busy} {...field('destination')} autoComplete="off" maxLength={160}/></label>}
      <label>Subject<input disabled={busy} {...field('title')} maxLength={140}/></label>
      <label>Report and proposed repair<textarea rows={11} disabled={busy} maxLength={4000} spellCheck={false} {...field('body')}/></label>
      <button disabled={busy} type="button" onClick={()=>download(form.title+'\n\n'+form.body)}>Save privately</button>
      <button disabled={busy} type="button" onClick={close}>Discard</button>
      <button disabled={busy} className="ah-primary" type="submit">Review report</button>
    </form>}
    {error&&<p role="alert">{error}</p>}
  </section>;
}

export default function AccessHelp({api,onVoice,calling,localScan,go}){
  useEffect(()=>{if(calling)window.speechSynthesis?.cancel();},[calling]);
  const [options,setOptions]=useState({targets:[],manual:[]}),[scan,setScan]=useState(localScan),[busy,setBusy]=useState(false);
  const [notice,setNotice]=useState(''),[issue,setIssue]=useState(null),[index,setIndex]=useState(0);
  const [filter,setFilter]=useState(''),[kind,setKind]=useState('All'),[zoom,setZoom]=useState(false);
  const [comparison,setComparison]=useState('');
  const results=useRef(null),report=useRef(null),run=useRef(0),opener=useRef();
  const seen=useRef(''),editing=useRef(false);
  editing.current=!!issue;
  useEffect(()=>{
    let alive=true;
    async function load(event){
      try{
        const data=await api('/access/options',{});
        if(!alive)return;
        setOptions(data);
        const recent=data.recent;
        if(!recent||recent.id===seen.current||editing.current||(!event&&(localScan||run.current)))return;
        seen.current=recent.id;
        setScan(recent);setIndex(recent.draftIndex??0);setFilter('');setKind('All');setComparison('');
        if(recent.draftIndex!==undefined)setIssue(recent.issues[recent.draftIndex]);
      }catch{if(alive)setNotice('Cannot load access help. Check the local server.');}
    }
    void load();
    window.addEventListener('sentinel-access-result',load);
    return()=>{alive=false;run.current++;window.removeEventListener('sentinel-access-result',load);window.speechSynthesis?.cancel();};
  },[]);
  useEffect(()=>{if(scan&&!issue)results.current?.focus();},[scan,index]);
  function read(text){
    const speech=window.speechSynthesis;
    const voice=speech?.getVoices().find(v=>v.localService&&/^en/i.test(v.lang));
    if(calling||!voice){setNotice(calling?'End the call before reading local content aloud.':'No local English voice is ready. Use your screen reader or try again.');return;}
    speech.cancel();const line=new SpeechSynthesisUtterance(text);line.voice=voice;speech.speak(line);
  }
  async function inspect(source){
    const id=++run.current;setBusy(true);setNotice('Checking locally…');setComparison('');
    try{
      const next=await api('/access/scan',{source});if(id!==run.current)return;
      if(scan?.source===source){
        const prior=scan.issues[index];
        if(prior)setComparison(prior.name+(next.issues.some(i=>i.rule===prior.rule)?' still appears in this check.':' was not detected this time. Retry the task before considering it fixed.'));
      }
      setScan(next);setKind('All');setIndex(0);setFilter('');setNotice('');
    }catch(e){if(id===run.current){setScan(null);setNotice(e.message);}}
    finally{if(id===run.current)setBusy(false);}
  }
  function draft(e,item){opener.current=e.currentTarget;setIssue(item);}
  const current=scan?.issues[index];
  const matches=scan?.items.filter(i=>(kind==='All'||i.kind===kind)&&i.text.toLowerCase().includes(filter.trim().toLowerCase()))||[];
  return <div className="access-help">
    <div className="ah-label"><ShieldCheck aria-hidden="true"/> ACCESS HELP</div>
    <h1>What’s blocking you?</h1>
    <p>Check the current page in Sentinel’s browser or the Mac window bound during a call. These checks read available information locally. They don’t press controls or send reports.</p>
    <div className="ah-actions">
      <button className="ah-primary" disabled={busy||!!issue} onClick={()=>inspect('browser')}>Check Sentinel’s browser</button>
      <button disabled={busy||!!issue} onClick={()=>inspect('mac')}>Check Mac window</button>
      {!calling&&!issue&&<button onClick={()=>onVoice('Check the current page in your dedicated browser for accessibility barriers. Give me one workaround first.')}><Phone aria-hidden="true" size={17}/> Ask by voice</button>}
      <button onClick={()=>window.speechSynthesis?.cancel()}>Stop reading</button>
      {busy&&<button onClick={()=>{run.current++;setBusy(false);setNotice('Check dismissed.');}}>Dismiss check</button>}
    </div>
    <p className="ah-note">Voice calls use your hosted provider. The browser check tool returns general findings and guidance only. Keep private details out of calls.</p>
    <div role="status">{notice}</div>
    {issue&&<Report own={scan?.source==='sentinel'} key={issue.rule} issue={issue} targets={options.targets} api={api} read={read} close={()=>{window.speechSynthesis?.cancel();setIssue(null);requestAnimationFrame(()=>opener.current?.focus());}}/>}
    <div hidden={!!issue}>
    {scan&&<><section className="ah-card">
      <p className="ah-label">{scan.source==='mac'?'Mac window':scan.source==='sentinel'?'Sentinel · '+scan.view:'Sentinel browser'} · {new Date(scan.at).toLocaleTimeString()}</p>
      <h2 tabIndex={-1} ref={results}>{current?current.name:'No flagged items in this check'}</h2>
      {comparison&&<p role="status">{comparison}</p>}
      {current&&<>
        <p><strong>Try this first</strong></p><p>{current.help}</p>
        <button onClick={()=>read(current.name+'. '+current.help)}><Volume2 size={17} aria-hidden="true"/> Read workaround</button>
        <p>{current.evidence} · {current.count} possible {current.count===1?'instance':'instances'} · Finding {index+1} of {scan.issues.length}</p>
        <details><summary>Location and suggested repair</summary>
          <p>Local references from the page or window. Treat them as unverified.</p>
          <ul>{current.places.map((p,i)=><li key={i}><code>{p}</code></li>)}</ul><p>{current.fix}</p><p>Review WCAG {current.criterion} where applicable.</p></details>
        {scan.issues.length>1&&<button onClick={()=>setIndex((index+1)%scan.issues.length)}>Next finding</button>}
        <button onClick={e=>draft(e,current)}>Prepare developer report</button>
      </>}
      {scan.source==='sentinel'?<button onClick={()=>go(scan.view)}>Return to {scan.view}</button>:<button disabled={busy} onClick={()=>inspect(scan.source)}>Check again</button>}
      <p className="ah-note">{scan.source==='mac'?'Partial accessibility tree. Remote applications may expose very little.':'Main web document only. Embedded frames and unexposed content may be missed.'} This does not establish compliance.</p>
    </section>
    <section className="ah-card"><h2>Reading view</h2><p>Choose what to read first. This is a snapshot. Check again after a change.</p>
      <label>Show first<select value={kind} onChange={e=>setKind(e.target.value)}>{['All','Errors and updates','Headings','Controls','Text'].map(k=><option key={k}>{k}</option>)}</select></label>
      <label>Find words in this snapshot<input type="search" value={filter} onChange={e=>setFilter(e.target.value)} spellCheck={false}/></label>
      <button aria-pressed={zoom} onClick={()=>setZoom(!zoom)}>Large text</button>
      <button disabled={!matches.length} onClick={()=>read(matches.slice(0,5).map(i=>i.text).join('. '))}>Read first five</button>
      <p role="status">{matches.length} matching passages{scan.limited?' · partial view':''}</p>
      <ol className={zoom?'ah-large':''}>{matches.map((item,i)=><li key={i}><small>{item.kind}</small><div dir="auto">{item.text}</div></li>)}</ol>
    </section></>}
    <section className="ah-card"><h2>Still stuck?</h2><p>You can report a problem even when no automated check finds it. Try a named alternative or ask, “How can I complete this step with my access method?”</p>
      {options.manual.map(m=><button disabled={busy} key={m.rule} onClick={e=>draft(e,m)}>{m.rule==='keyboard'?'Report keyboard trouble':'Describe another barrier'}</button>)}
    </section>
    </div>
  </div>;
}
