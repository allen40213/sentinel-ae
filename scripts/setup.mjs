import {spawn} from 'node:child_process';

// No key is needed to prepare local speech and the dedicated browser.
// Downloads are resumable at the asset level in each preparation script.
const steps=[
  ['Preparing hands-free listening',process.execPath,['scripts/prepare-wake.mjs']],
  ['Preparing meeting transcription',process.execPath,['scripts/prepare-meeting.mjs']],
  ['Preparing speaker recognition',process.execPath,['scripts/prepare-speakers.mjs']],
  ['Installing Sentinel’s dedicated browser',process.execPath,['node_modules/playwright/cli.js','install','chromium']],
  ['Preparing project credits',process.execPath,['scripts/credits.mjs']],
  ['Building the interface',process.execPath,['node_modules/vite/bin/vite.js','build']],
];
for(const [label,command,args] of steps){
  console.log('\n'+label+'…');
  const code=await new Promise((resolve,reject)=>{const child=spawn(command,args,{stdio:'inherit'});child.once('error',reject);child.once('exit',resolve);});
  if(code!==0){console.error(label+' could not finish. Resolve the error above and run npm run setup again.');process.exit(1);}
}
console.log('\nSetup complete. Run npm start, open http://127.0.0.1:4317, and add your own key in Settings. Choose “Use my API key for task assistance” to run without Ollama. Docker is optional for desktop applications.');
