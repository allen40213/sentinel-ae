import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { randomBytes } from 'node:crypto';
import { mkdir,readFile,writeFile,chmod } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const exec=promisify(execFile);
const directory=fileURLToPath(new URL('../data/',import.meta.url));
const configPath=directory+'computer.json';
const image='ghcr.io/trycua/linux@sha256:7e125d8af27e21ea54452a26784ce929ae290f5c13fb6ad188bb3bde7aa0d11a';
await mkdir(directory,{recursive:true,mode:0o700});
let config;
try{config=JSON.parse(await readFile(configPath,'utf8'));}catch{config={name:'sentinel-ae-computer',url:'http://127.0.0.1:9321',browserUrl:'http://127.0.0.1:9323',token:randomBytes(32).toString('hex'),image};}
await writeFile(configPath,JSON.stringify(config),{mode:0o600});await chmod(configPath,0o600);
let info;
try{info=JSON.parse((await exec('docker',['inspect',config.name])).stdout)[0];}catch{}
if(info){
  if(info.Config.Labels?.['ai.sentinel.owner']!=='sentinel-ae')throw Error('An unrelated container already uses this name.');
  if(!info.State.Running)await exec('docker',['start',config.name]);
}else{
  await exec('docker',['run','-d','--name',config.name,'--label','ai.sentinel.owner=sentinel-ae','--restart','unless-stopped','--shm-size','512m','--memory','4g','--cpus','4','--pids-limit','512','--security-opt','no-new-privileges=true','--env',`CUA_ENV_TOKEN=${config.token}`,'--publish','127.0.0.1:9321:3211','--publish','127.0.0.1:9323:9223','--volume','sentinel-ae-computer-home:/home/cua',config.image],{timeout:180000,maxBuffer:100000});
}
try{await fetch(config.browserUrl+'/json/version',{signal:AbortSignal.timeout(1000)});}catch{
  await exec('docker',['cp',fileURLToPath(new URL('./browser-bridge.py',import.meta.url)),config.name+':/tmp/sentinel-browser-bridge.py']);
  await exec('docker',['exec','-d','--user','cua','--env','DISPLAY=:1',config.name,'python3','/tmp/sentinel-browser-bridge.py']);
}
console.log('Sentinel’s dedicated Linux computer is running. Control endpoints are local-only.');
