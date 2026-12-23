import { z } from 'zod';

const short=z.string().trim().min(1).max(4000);
const tools={
  search_web:{description:'Search the public web and open the best matching result in a dedicated full-screen browser. Only put public search terms in query. If the user asked to interact with the page or read it, include those additional instructions in goal. Returns a task ID immediately. Wait for the verified task update.',schema:z.object({query:short,goal:short.optional()}),required:['query'],properties:{query:{type:'string'},goal:{type:'string'}}},
  open_search_result:{description:'Open a numbered result from the most recent search in this chat. Use 1 for first, 2 for second, etc. Include optional next steps requested by the user in goal. Wait for task completion.',schema:z.object({position:z.number().int().min(1).max(8),goal:short.optional()}),required:['position'],properties:{position:{type:'integer'},goal:{type:'string'}}},
  start_computer_task:{description:'Act on the current page or desktop through the configured specialist. Use workspace search to inspect or interact with the open full-screen search page. Use desktop for Linux apps or an explicit request about a bound Mac work window. Returns a task ID. Wait for observed outcomes and user approval when requested.',schema:z.object({goal:short,workspace:z.enum(['current','desktop','search']).optional()}),required:['goal'],properties:{goal:{type:'string'},workspace:{type:'string',enum:['current','desktop','search']}}},
  get_task_status:{description:'Read the actual status/result of a web or computer task. A queued or running task is not complete.',schema:z.object({task_id:short}),properties:{task_id:{type:'string'}}},
  stop_computer_task:{description:'Immediately stop a web/computer task and cancel its pending actions; does not ask a model to stop.',schema:z.object({task_id:short}),properties:{task_id:{type:'string'}}},
  computer_status:{description:'Check whether Sentinel’s dedicated computer and browser are connected, and list recent delegated tasks.',schema:z.object({}),properties:{}},
};
export const computerToolDeclarations=Object.entries(tools).map(([name,tool])=>({type:'function',name,description:tool.description,parameters:{type:'object',properties:tool.properties,required:tool.required??Object.keys(tool.properties),additionalProperties:false}}));
export async function executeComputerTool(runtime,chatId,name,args){
  if(!tools[name])throw Error('Unknown tool');
  if(!runtime)throw Error('Computer and search tools are not connected to this server.');
  const input=tools[name].schema.parse(args);
  if(name==='computer_status')return runtime.status(chatId);
  if(name==='search_web')return runtime.startSearch(chatId,input.query,input.goal);
  if(name==='open_search_result')return runtime.openResult(chatId,input.position,undefined,input.goal);
  if(name==='start_computer_task')return runtime.start(chatId,input.goal,input.workspace);
  const task=runtime.task(input.task_id);if(!task||task.chatId!==chatId)throw Error('Task not found in this conversation.');
  if(name==='get_task_status')return task;
  if(name==='stop_computer_task')return runtime.stop(input.task_id);
}
