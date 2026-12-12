import {spawn} from 'node:child_process';
const child=spawn(process.execPath,['--env-file-if-exists=.env.local','server/index.mjs'],{stdio:'inherit',env:{...process.env,NODE_ENV:'production'}});
child.once('error',()=>{console.error('Sentinel could not start. Check the Node.js installation.');process.exitCode=1;});
child.once('exit',code=>{process.exitCode=code??1;});
for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>child.kill(signal));
