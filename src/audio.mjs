// Stateful averaging keeps 44.1/48 kHz microphone chunks aligned at 16 kHz.
export class Pcm16Resampler {
  constructor(sampleRate){this.ratio=sampleRate/16000;this.filled=0;this.sum=0;}
  encode(samples){
    const output=[];
    for(const raw of samples){
      const value=Number.isFinite(raw)?Math.max(-1,Math.min(1,raw)):0;
      let remaining=1;
      while(remaining>1e-8){
        const take=Math.min(remaining,this.ratio-this.filled);
        this.sum+=value*take;this.filled+=take;remaining-=take;
        if(this.filled>=this.ratio-1e-8){const average=this.sum/this.ratio;output.push(Math.round(average*(average<0?32768:32767)));this.filled=0;this.sum=0;}
      }
    }
    const buffer=new ArrayBuffer(output.length*2),view=new DataView(buffer);
    output.forEach((sample,i)=>view.setInt16(i*2,sample,true));
    return new Uint8Array(buffer);
  }
}
export function base64Audio(bytes){let binary='';for(const byte of bytes)binary+=String.fromCharCode(byte);return btoa(binary);}
export function decodeAudio(encoded){const binary=atob(encoded),bytes=Uint8Array.from(binary,c=>c.charCodeAt(0));const view=new DataView(bytes.buffer),samples=new Float32Array(Math.floor(bytes.length/2));for(let i=0;i<samples.length;i++)samples[i]=view.getInt16(i*2,true)/32768;return samples;}

export class VoicePlayback {
  constructor(context,onSpeaking){this.context=context;this.onSpeaking=onSpeaking;this.nodes=new Set();this.nextTime=0;this.gain=context.createGain();this.gain.connect(context.destination);}
  play(encoded,mimeType='audio/pcm;rate=24000'){
    const samples=decodeAudio(encoded);if(!samples.length)return;
    const rate=Number(mimeType.match(/rate=(\d+)/)?.[1]||24000);
    if(![16000,22050,24000,44100,48000].includes(rate))throw Error('Unsupported voice audio rate.');
    if(this.nextTime-this.context.currentTime>60)throw Error('Voice playback fell behind. Please call again.');
    const buffer=this.context.createBuffer(1,samples.length,rate);buffer.copyToChannel(samples,0);
    const node=this.context.createBufferSource();node.buffer=buffer;node.connect(this.gain);
    this.nodes.add(node);this.onSpeaking(true);
    node.onended=()=>{this.nodes.delete(node);node.disconnect();if(!this.nodes.size)this.onSpeaking(false);};
    const when=Math.max(this.context.currentTime+0.02,this.nextTime);node.start(when);this.nextTime=when+buffer.duration;
  }
  stop(){for(const node of this.nodes){node.onended=null;try{node.stop();}catch{}node.disconnect();}this.nodes.clear();this.nextTime=0;this.onSpeaking(false);}
  close(){this.stop();this.gain.disconnect();}
}
