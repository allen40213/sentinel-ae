// Opt-in live integration check. Uses the existing hosted voice credential,
// synthetic conversation data, no microphone, and no personal vault.
import { EventEmitter } from 'node:events';
import { mkdtempSync,rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { openStore } from '../server/store.mjs';
import { MemoryService } from '../server/memory.mjs';
import { serveVoice,connectLive } from '../server/voice.mjs';

const apiKey=process.env.GEMINI_API_KEY||process.env.GOOGLE_API_KEY;
if(!apiKey)throw Error('The existing voice configuration is required.');
const directory=mkdtempSync(join(tmpdir(),'sentinel-memory-voice-')),store=openStore(join(directory,'test.sqlite')),memory=new MemoryService(store);
store.save('messages',{chatId:'earlier',role:'user',content:'The violet training workflow starts with the review checklist.'});
class Socket extends EventEmitter{readyState=1;send(){}close(){this.readyState=3;}}
const socket=new Socket();let session,toolVerified=false,audioBytes=0,finish;
const completed=new Promise(resolve=>{finish=resolve;});
const timer=setTimeout(()=>finish(false),45000);
try{
  session=serveVoice(socket,{store,memory,chatId:'main',getConfig:()=>({apiKey,voice:'calm'}),connect:async options=>{
    const original=options.callbacks.onmessage;
    const remote=await connectLive({...options,callbacks:{...options.callbacks,onmessage:async message=>{
      for(const part of message.serverContent?.modelTurn?.parts||[])if(part.inlineData?.data)audioBytes+=Buffer.from(part.inlineData.data,'base64').length;
      await original(message);
      if(message.serverContent?.turnComplete&&toolVerified&&audioBytes>0)finish(true);
    }}});
    return {close:()=>remote.close(),sendToolResponse:message=>{
      if(message.functionResponses.some(r=>r.name==='recall_conversations'&&r.response.result.results?.some(s=>s.excerpt.includes('violet training'))))toolVerified=true;
      remote.sendToolResponse(message);
    },sendClientContent:()=>remote.sendClientContent({turns:[{role:'user',parts:[{text:'Please use recall_conversations to find what I previously said about the violet training workflow. Then briefly tell me the first step from the retrieved source.'}]}],turnComplete:true})};
  }});
  await session.ready;const passed=await completed;
  console.log(JSON.stringify({passed,recallToolVerified:toolVerified,audioBytes,syntheticDataOnly:true}));if(!passed)process.exitCode=1;
}finally{clearTimeout(timer);session?.stop();memory.close();store.close();rmSync(directory,{recursive:true,force:true});}
