// Run after npm run build. No provider, user workspace, microphone, or network delivery.
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
import express from 'express';
import {createApp} from '../server/index.mjs';
import {openStore} from '../server/store.mjs';
import {ReportBroker} from '../server/access-reports.mjs';

const browser=await chromium.launch();
const site=await browser.newPage();
const fixture='<html lang="en"><title>Test</title><h1>Training</h1><p>Return it to the Review queue.</p><button id="private-selector"></button><input type=password value="private-value"><div role="alert">Choose a destination</div></html>';
await site.goto('data:text/html,'+encodeURIComponent(fixture));
const store=openStore(':memory:');
let posts=0;
const broker=new ReportBroker({targets:'fixture/project',token:'synthetic',request:async(url,init)=>{
  assert.equal(url,'https://api.github.com/repos/fixture/project/issues');posts++;
  return Response.json({...JSON.parse(init.body),number:7,html_url:'https://github.com/fixture/project/issues/7'},{status:201});
}});
const {app,barriers}=createApp({store,computer:{page:site,exclusive:fn=>fn()},reportBroker:broker});
app.use(express.static('dist'));const server=app.listen(0,'127.0.0.1');await new Promise(r=>server.once('listening',r));
try{
  const reply=await barriers.agent();assert.ok(reply.summary.length);assert.doesNotMatch(JSON.stringify(reply),/private-|Review queue/);
  const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(4500);
  const base='http://127.0.0.1:'+server.address().port;
  await page.route('**/*',route=>route.request().url().startsWith(base+'/')?route.continue():route.abort());
  await page.goto(base);
  const click=name=>page.getByRole('button',{name,exact:true}).first().click();
  await click('Check this Sentinel screen for access barriers');
  await page.getByText(/Sentinel · Talk/).waitFor();
  await click('Return to Talk');
  await click('Get access help');
  await page.getByText('Button without a clear name',{exact:true}).first().waitFor();
  await click('Check Sentinel’s browser');
  await page.getByText('Return it to the Review queue.').first().waitFor();
  assert.doesNotMatch(await page.locator('.access-help').innerText(),/private-value/);
  await page.getByLabel('Show first').selectOption('Errors and updates');
  await page.getByText('Choose a destination',{exact:true}).waitFor();
  await click('Prepare developer report');
  assert.doesNotMatch(await page.getByLabel('Report and proposed repair').inputValue(),/private-selector|Review queue|private-value/);
  await page.getByLabel('Delivery').selectOption('github');await page.getByLabel('Configured repository').selectOption('fixture/project');
  await click('Review report');await click('Edit');assert.equal(posts,0);
  await page.getByLabel('Subject',{exact:true}).fill('Feedback on control names');
  await click('Review report');await click('Cancel report');assert.equal(posts,0);
  await click('Prepare developer report');await page.getByLabel('Delivery').selectOption('github');await page.getByLabel('Configured repository').selectOption('fixture/project');
  await click('Review report');await click('Approve and post issue');
  await page.getByText('GitHub confirmed your issue.',{exact:false}).waitFor();assert.equal(posts,1);
  await click('Done');
  await site.locator('button').evaluate(b=>b.textContent='Return instructions');await click('Check again');
  await page.getByText(/was not detected this time/).waitFor();
  for(const width of [390,320,1200]){
    await page.setViewportSize({width,height:860});
    assert.ok(await page.locator('.access-help').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    if(width<=390)assert.ok(await page.locator('.mobile-nav button').evaluateAll(list=>list.length===10&&list.every(el=>el.getBoundingClientRect().bottom<=innerHeight+1)));
    if(process.env.ACCESS_SCREENSHOTS)await page.screenshot({path:'../access-'+width+'.png'});
  }
  await click('Describe another barrier');await page.getByLabel('GitHub owner/repository').fill('fixture/project');await click('Review report');
  await click('Approve draft handoff');assert.equal(posts,1);
  const link=await page.getByText('Open approved GitHub draft').getAttribute('href');assert.match(link,/^https:\/\/github.com\/fixture\/project\/issues\/new/);
  assert.deepEqual(errors,[]);
  console.log('PASS Chromium',browser.version(),'real page audit, agent privacy, reading order, recheck, review, cancellation, simulated delivery, draft and responsive layout');
}finally{server.close();store.close();await browser.close();}
