// Disposable, synthetic-audio browser verification. Never uses the real microphone or vault.
import express from 'express';
import {mkdtempSync,mkdirSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
import {createApp} from '../server/index.mjs';
import {openStore} from '../server/store.mjs';
import {MemoryService} from '../server/memory.mjs';
const dir=mkdtempSync(join(tmpdir(),'sentinel-meeting-ui-')),vault=join(dir,'Vault');mkdirSync(vault);
if(process.argv.includes('--speakers')){
 const lines=[['Samantha (English (US))',"Hi, I'm Michelle. Save the draft before closing the window."],['Daniel (English (UK))',"My name is David. Where should I send the incomplete application?"],['Samantha (English (US))','Send it back to the applicant by email. Are there any questions?'],['Daniel (English (UK))','Thank you. I will send the application to the applicant.']];
 const args=['-loglevel','error'];for(let i=0;i<lines.length;i++){execFileSync('/usr/bin/say',['-v',lines[i][0],'-r','160','-o',join(dir,i+'.aiff'),lines[i][1]]);args.push('-i',join(dir,i+'.aiff'));}
 args.push('-filter_complex',lines.map((_,i)=>`[${i}:a]aresample=16000,apad=pad_dur=1[a${i}]`).join(';')+';'+lines.map((_,i)=>`[a${i}]`).join('')+'concat=n=4:v=0:a=1[out]','-map','[out]','-ac','1',join(dir,'synthetic.wav'));execFileSync('/opt/homebrew/bin/ffmpeg',args);
}else{
execFileSync('/usr/bin/say',['-r','140','-o',join(dir,'synthetic.aiff'),'If an application is missing a document, send it back. Save the draft before closing the window. Are there any questions?']);execFileSync('/opt/homebrew/bin/ffmpeg',['-loglevel','error','-i',join(dir,'synthetic.aiff'),'-ar','16000','-ac','1',join(dir,'synthetic.wav')]);
}
const store=openStore(join(dir,'test.sqlite')),memory=new MemoryService(store);memory.connect({path:vault,folders:['.'],writeFolder:'Sentinel',shareWithAgent:false});
const {app,meetings}=createApp({store,memory,envPath:join(dir,'empty.env')});
app.get('/synthetic.wav',(_req,res)=>res.sendFile(join(dir,'synthetic.wav')));
const html=readFileSync(resolve('dist/index.html'),'utf8').replace('<head>',`<head><script>
// Test-only replacement: an audio buffer feeds a MediaStream; no system microphone access.
let fixtureContext;
navigator.mediaDevices.getUserMedia=async()=>{fixtureContext=new AudioContext();await fixtureContext.resume();const response=await fetch('/synthetic.wav');const audio=await fixtureContext.decodeAudioData(await response.arrayBuffer());const source=fixtureContext.createBufferSource();source.buffer=audio;const sink=fixtureContext.createMediaStreamDestination();source.connect(sink);source.start(fixtureContext.currentTime+2);for(const track of sink.stream.getTracks()){const stop=track.stop.bind(track);track.stop=()=>{stop();source.stop();void fixtureContext.close();};}return sink.stream;};
</script>`).replace('<title>','<title>TEST FIXTURE — ');
app.get('/',(_req,res)=>res.type('html').send(html));app.use(express.static(resolve('dist')));
const server=app.listen(4318,'127.0.0.1',()=>console.log('Disposable synthetic-audio fixture ready at http://127.0.0.1:4318/'));meetings.start();
let stopping=false;function close(){if(stopping)return;stopping=true;meetings.close();memory.close();server.close(()=>{store.close();rmSync(dir,{recursive:true,force:true});process.exit(0);});}process.on('SIGINT',close);process.on('SIGTERM',close);
