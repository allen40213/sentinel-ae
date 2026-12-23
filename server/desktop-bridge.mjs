import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {setTimeout as wait} from 'node:timers/promises';
import {fileURLToPath} from 'node:url';

const run=promisify(execFile);
const name='sentinel-ae-computer';
const bridge=fileURLToPath(new URL('../scripts/browser-bridge.py',import.meta.url));
const docker=(...args)=>run('docker',args,{timeout:12000,maxBuffer:65536});

// Only operate on the installation created by scripts/computer-start.mjs.
// Never accept a container name, executable or Docker arguments from a page or model.
export function managedDesktop(config){
  return config?.name===name && config.url==='http://127.0.0.1:9321' && config.browserUrl==='http://127.0.0.1:9323';
}
async function bridgeReady(config){
  try{
    const response=await fetch(config.browserUrl+'/json/version',{redirect:'error',signal:AbortSignal.timeout(900)});
    return response.ok && Boolean((await response.json()).webSocketDebuggerUrl);
  }catch{return false;}
}
async function inspect(){
  const {stdout}=await docker('inspect','--format','{{index .Config.Labels "ai.sentinel.owner"}} {{.State.Running}} {{.Id}}',name);
  const [owner,state,id]=stdout.trim().split(' ');
  if(owner!=='sentinel-ae'||!id)throw Error('The desktop is not owned by Sentinel.');
  return {id,running:state==='true'};
}
async function startEngine(){
  try{await docker('info','--format','{{.ServerVersion}}');return;}catch{}
  if(process.platform!=='darwin')throw Error('Start Docker before reconnecting.');
  await run('/usr/bin/open',['-gj','-a','Docker'],{timeout:6000});
  for(let i=0;i<30;i++){
    await wait(1000);
    try{await docker('info','--format','{{.ServerVersion}}');return;}catch{}
  }
  throw Error('Docker Desktop did not become ready.');
}

export async function ensureDesktopBridge(config,{start=false}={}){
  if(!managedDesktop(config))throw Error('This desktop is not managed by Sentinel.');
  if(start)await startEngine();
  const container=await inspect();
  if(!container.running){
    if(!start)throw Error('The desktop is stopped.');
    await docker('start',container.id);
  }
  if(await bridgeReady(config))return;
  // docker exec processes do not survive a Docker restart. Restore only the
  // bridge inside the existing guest, without replacing its profile or volume.
  await docker('cp',bridge,container.id+':/tmp/sentinel-browser-bridge.py');
  await docker('exec','-d','--user','cua','--env','DISPLAY=:1',container.id,'python3','/tmp/sentinel-browser-bridge.py');
  for(let i=0;i<20;i++){
    await wait(400);
    if(await bridgeReady(config))return;
  }
  throw Error('Sentinel’s desktop browser did not become ready.');
}
