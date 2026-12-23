import {chromium} from 'playwright';
import {setTimeout as wait} from 'node:timers/promises';

// Never attach the user's personal profile or expose a debugging server on the host.
export async function launchSearchBrowser(){
  return chromium.launch({
    headless:false,
    args:['--start-fullscreen','--force-renderer-accessibility','--no-default-browser-check'],
    timeout:15000
  });
}

export async function showWindow(page){
  await page.bringToFront();
  const session=await page.context().newCDPSession(page);
  try{
    const {windowId,bounds}=await session.send('Browser.getWindowForTarget');
    if(bounds.windowState==='fullscreen')return true;
    if(bounds.windowState!=='normal'){
      await session.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'normal'}});
    }
    await session.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'fullscreen'}});
    for(let i=0;i<10;i++){
      const check=await session.send('Browser.getWindowBounds',{windowId});
      if(check.bounds.windowState==='fullscreen')return true;
      await wait(100);
    }
    return false;
  }catch{return false;}finally{await session.detach().catch(()=>{});}
}

// These pages contain only fixed UI and plain text. No private app connection,
// page scripts or local API links are embedded in a public browsing context.
export async function searchCard(page,message,results=[]){
  const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  const rows=results.map(r=>'<li><a rel="noreferrer" href="'+escape(r.url)+'">'+escape(r.title)+'</a><p>'+escape(r.snippet)+'</p></li>').join('');
  const html='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="referrer" content="no-referrer"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sentinel • Web search</title>'+
    '<style>body{background:#0b1018;color:#f3f8ff;font:1.3rem/1.6 system-ui;margin:7vh auto;padding:1.5rem;max-width:44rem;overflow-wrap:anywhere}strong,a{color:#99f0dc}strong{letter-spacing:.14em}h1{font-size:2rem;line-height:1.2}a:focus{outline:4px solid gold;outline-offset:4px}li{margin:1.6rem 0}p{margin:.5rem 0}</style><main><strong>SENTINEL AE</strong><h1>'+escape(message)+'</h1><ol>'+rows+'</ol></main></html>';
  await page.goto('data:text/html;charset=utf-8,'+encodeURIComponent(html),{waitUntil:'domcontentloaded',timeout:5000});
}

export class SearchWindow{
  constructor({launch=launchSearchBrowser,guard}){
    this.launch=launch;
    this.guard=guard;
  }
  async begin(chatId,keepPrevious,signal){
    if(!this.browser?.isConnected()){
      const browser=await this.launch();
      try{
        const context=await browser.newContext({viewport:null,acceptDownloads:false,serviceWorkers:'block'});
        await context.route('**/*',this.guard);
        this.browser=browser;
        this.context=context;
      }catch(error){await browser.close().catch(()=>{});throw error;}
    }
    signal.throwIfAborted();
    const previous=this.searchPage;
    const page=await this.context.newPage();
    page.setDefaultTimeout(5000);
    try{
      await searchCard(page,'Searching the web…');
      const fullscreen=await showWindow(page);
      signal.throwIfAborted();
      if(previous&&!previous.isClosed()&&this.chatId===chatId&&!keepPrevious())await previous.close().catch(()=>{});
      this.chatId=chatId;
      this.searchPage=page;
      return {page,chatId,fullscreen};
    }catch(error){await page.close().catch(()=>{});throw error;}
  }
  async close(){await this.browser?.close();}
}
