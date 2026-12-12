import { z } from 'zod';

const short=z.string().trim().min(1).max(4000);
const tools={
  search_web:{description:'Start a real public-web search with source links. Returns immediately with a task ID; the result arrives asynchronously. Do not claim it is finished while queued or running.',schema:z.object({query:short}),properties:{query:{type:'string'}}},
  start_computer_task:{description:'Delegate work to your LOCAL specialist in Sentinel’s dedicated Linux computer and Chromium browser. It can inspect screen context, browse public sites, operate controls, use native desktop input with approval, and create files in its own workspace. Returns immediately. This is separate from the user’s Mac; Citrix compatibility is not yet verified. Raw screenshots stay local.',schema:z.object({goal:short}),properties:{goal:{type:'string'}}},
  get_task_status:{description:'Read the actual status/result of a web or computer task. A queued or running task is not complete.',schema:z.object({task_id:short}),properties:{task_id:{type:'string'}}},
  stop_computer_task:{description:'Immediately stop a web/computer task and cancel its pending actions; does not ask a model to stop.',schema:z.object({task_id:short}),properties:{task_id:{type:'string'}}},
  computer_status:{description:'Check whether Sentinel’s dedicated computer and browser are connected, and list recent delegated tasks.',schema:z.object({}),properties:{}},
};
export const computerToolDeclarations=Object.entries(tools).map(([name,tool])=>({type:'function',name,description:tool.description,parameters:{type:'object',properties:tool.properties,required:Object.keys(tool.properties),additionalProperties:false}}));
export async function executeComputerTool(runtime,chatId,name,args){
  if(!tools[name])throw Error('Unknown tool');
  if(!runtime)throw Error('Computer and search tools are not connected to this server.');
  const input=tools[name].schema.parse(args);
  if(name==='computer_status')return runtime.status();
  if(name==='search_web')return runtime.startSearch(chatId,input.query);
  if(name==='start_computer_task')return runtime.start(chatId,input.goal);
  const task=runtime.task(input.task_id);if(!task||task.chatId!==chatId)throw Error('Task not found in this conversation.');
  if(name==='get_task_status')return task;
  if(name==='stop_computer_task')return runtime.stop(input.task_id);
}
