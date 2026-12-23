import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {randomUUID} from 'node:crypto';

const axe = readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'),'utf8');
import {advice,inspect,present,rules} from '../src/access-rules.mjs';
export {advice};
export async function inspectBrowser(page){
  if(!page||page.isClosed()||page.url()==='about:blank')throw Error('Open a page in Sentinel’s dedicated browser first.');
  const session=await page.context().newCDPSession(page);
  try{
    const {frameTree:{frame}}=await session.send('Page.getFrameTree');
    const {executionContextId:contextId}=await session.send('Page.createIsolatedWorld',{frameId:frame.id,worldName:'sentinel-access'});

    const run=async(expression,awaitPromise=false)=>{
      const res=await session.send('Runtime.evaluate',{contextId,expression,returnByValue:true,awaitPromise,timeout:12000});
      if(res.exceptionDetails)throw Error('Could not check this page.');
      return res.result.value;
    };
    if(!await run('typeof globalThis.axe === "object"'))await run(axe+'\n;void 0');
    const data=await run('('+inspect.toString()+')('+JSON.stringify(rules)+')',true);
    if((await session.send('Page.getFrameTree')).frameTree.frame.loaderId!==frame.loaderId)throw Error('The page changed.');
    return data;
  }finally{await session.detach().catch(()=>{});}
}
export function inspectMac(context){
  if(!context?.available||!context.nodes?.length)throw Error('No readable Mac window.');
  const findings=[],items=[];
  const roles={AXButton:'button-name',AXLink:'link-name',AXTextField:'label',AXCheckBox:'aria-toggle-field-name',AXPopUpButton:'select-name'};
  for(const n of context.nodes.slice(0,120)){
    const rule=roles[n.role];
    if(rule&&!n.name?.trim()){
      let group=findings.find(f=>f.rule===rule);
      if(!group){group={rule,count:0,places:[],uncertain:true};findings.push(group);}
      group.count++;
      if(group.places.length<4)group.places.push(n.role+' at '+n.ref);
    }else if(n.name&&n.role!=='AXWindow'&&n.role!=='AXSecureTextField'){
      items.push({kind:rule?'Controls':n.role==='AXHeading'?'Headings':'Text',text:n.name.slice(0,200)});
    }
  }
  return {findings,items,limited:true};
}

export const barrierTool={type:'function',name:'check_access_barriers',description:'After a user asks for accessibility help, check Sentinel’s current dedicated browser for barriers. Return general guidance only. Local reading and developer review are in Access help. This tool cannot approve or send.',parameters:{type:'object',properties:{},additionalProperties:false}};
export const prepareTool={type:'function',name:'prepare_barrier_feedback',description:'When the user explicitly asks for developer feedback, stage a local report for a numbered result from the most recent browser check. Does not set a recipient, approve or send.',parameters:{type:'object',properties:{finding:{type:'integer',description:'Finding number starting at 1'}},required:['finding'],additionalProperties:false}};
export class BarrierService{
  constructor(computer,context){this.computer=computer;this.context=context;this.last=null;}
  async scan(source){
    let data;
    if(source==='mac')data=inspectMac(await this.context.context());
    else data=await this.computer.exclusive(()=>inspectBrowser(this.computer.currentPage?.()||this.computer.page));
    return present(data,source);
  }
  prepare(finding){
    const scan=this.recent();
    if(!Number.isInteger(finding)||finding<1||!scan?.issues[finding-1])return {error:'Check the browser first and choose an available finding.'};
    scan.draftIndex=finding-1;
    scan.id=randomUUID();
    return {message:'Draft ready in Access help for this scan. Confirm the developer channel and review the exact text there. Nothing sent.'};
  }
  async agent(){
    try{
      const scan=await this.scan('browser');
      this.last={...scan,id:randomUUID()};
      clearTimeout(this.clearTimer);
      this.clearTimer=setTimeout(()=>{this.last=null;},120000);
      this.clearTimer.unref();
      return {summary:scan.issues.slice(0,5).map(({name,help,fix,evidence})=>({name,help,fix,evidence})),message:'Open Access help for the local reading view and report review. A partial check cannot establish full accessibility.'};
    }catch{this.last=null;return {error:'Cannot inspect the dedicated browser yet. Open a page there first or use Access help for a manual report.'};}
  }
  recent(){if(this.last&&Date.now()-this.last.at>120000)this.last=null;return this.last;}
}
