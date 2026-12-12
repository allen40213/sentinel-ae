// Segments voiced audio without discarding speech while recognition is busy.
export class MeetingSegmenter {
  constructor(onSegment,{rate=16000,maxSeconds=12,quietSeconds=.75,threshold=.008}={}){Object.assign(this,{onSegment,rate,maxSeconds,quietSeconds,threshold});this.offset=0;this.reset();}
  reset(){this.chunks=[];this.count=0;this.speech=0;this.quiet=0;this.pre=[];this.clipped=0;}
  push(audio){let power=0,clipped=0;for(const v of audio){power+=v*v;if(Math.abs(v)>.99)clipped++;}const talking=Math.sqrt(power/Math.max(1,audio.length))>this.threshold;const end=this.offset+audio.length;this.offset=end;
    if(!this.count&&!talking){this.pre.push(audio);while(this.pre.reduce((n,c)=>n+c.length,0)>this.rate*.25)this.pre.shift();return;}
    if(!this.count){this.chunks=this.pre;this.count=this.pre.reduce((n,c)=>n+c.length,0);this.pre=[];this.start=end-audio.length-this.count;}
    this.chunks.push(audio);this.count+=audio.length;this.clipped+=clipped;if(talking){this.speech+=audio.length;this.quiet=0;}else this.quiet+=audio.length;
    if(this.quiet>this.rate*this.quietSeconds||this.count>=this.rate*this.maxSeconds)this.flush();
  }
  flush(){if(this.count&&this.speech>=this.rate*.2){const samples=new Float32Array(this.count);let offset=0;for(const c of this.chunks){samples.set(c,offset);offset+=c.length;}this.onSegment({samples,startMs:Math.round(this.start/this.rate*1000),endMs:Math.round((this.start+this.count)/this.rate*1000),quality:this.clipped/this.count>.02?'uncertain':'unverified'});}this.reset();}
}
export function meetingCommand(text){const named=String(text||'').trim().match(/^sentinel[, ]+name speaker (one|two|three|four|five|six|seven|eight|nine|ten|[1-9]\d?) ([\p{L}][\p{L} ’'-]{0,79})[.!?]?$/iu);if(named){const words=['one','two','three','four','five','six','seven','eight','nine','ten'];return {type:'name',number:Number(named[1])||words.indexOf(named[1].toLowerCase())+1,name:named[2].trim()};}const normalized=text.toLowerCase().replace(/[.,!?]/g,'').trim();return ({'sentinel pause notes':'pause','sentinel stop notes':'stop','sentinel read my question':'read','sentinel next question':'next'})[normalized]||null;}
