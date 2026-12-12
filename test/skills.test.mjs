import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,mkdir,writeFile,readFile,rm,realpath} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {SkillCatalog,executeSkillTool} from '../server/skills.mjs';
import {openStore} from '../server/store.mjs';
import {parseSearchFeed} from '../server/computer.mjs';

const commit='a'.repeat(40),instructions='---\nname: demo\ndescription: Practice\n---\n# Demo\nUse existing tools and verify the result.\n';
async function fixture(t,{alterInstall=false,privateRepo=false}={}){
  const directory=await mkdtemp(join(tmpdir(),'sentinel-skills-test-')),store=openStore(join(directory,'test.sqlite'));let disposed=0,installs=0;
  const catalog=new SkillCatalog(store,{
    directory:join(directory,'skills'),
    search:async(query,options)=>{assert.equal(options.config.telemetry,false);return {skills:[{name:'demo',source:'example/project@demo',installs:123,url:'https://skills.sh/example/project/demo'},{name:'bad',source:'file:///tmp/unsafe@bad'}]};},
    fetcher:async url=>{
      if(url.startsWith('https://raw.githubusercontent.com/'))return new Response(instructions);
      if(url.endsWith('/license'))return {ok:true,json:async()=>({content:Buffer.from('Copyright Example authors\nMIT license fixture').toString('base64'),encoding:'base64',license:{spdx_id:'MIT'}})};
      if(url.includes('/commits/'))return {ok:true,json:async()=>({sha:commit})};
      return {ok:true,json:async()=>({private:privateRepo,default_branch:'main',stargazers_count:200})};
    },
    resolveSource:async(repo,options)=>{assert.equal(repo,'example/project');assert.equal(options.ref,commit);return {source:{commit},skills:[{name:'demo',description:'Practice',path:'skills/demo'}],dispose:async()=>{disposed++;}};},
    install:async(source,options)=>{
      installs++;assert.equal(options.telemetry,false);assert.equal(options.mode,'copy');assert.equal(options.symlinks,'reject');assert.deepEqual(options.agents,['universal']);
      const path=join(options.cwd,'.agents/skills/demo');await mkdir(path,{recursive:true});await writeFile(join(path,'SKILL.md'),alterInstall?'Changed after review':instructions);
      return {failed:[],installed:[{skill:'demo',path}],skipped:[]};
    },
  });
  t.after(async()=>{await catalog.close();store.close();await rm(directory,{recursive:true,force:true});});
  return {catalog,store,directory,counts:()=>({disposed,installs})};
}
test('Vercel discovery returns candidates; preview preserves original author, pinned source and license',async t=>{
  const {catalog,counts}=await fixture(t);const result=await catalog.search('practice');assert.equal(result.skills.length,1);assert.match(result.credit,/Vercel/);
  const preview=await catalog.preview('example/project','demo');assert.equal(preview.commit,commit);assert.equal(preview.instructions,instructions);assert.match(preview.licenseText,/Example authors/);assert.equal(counts().installs,0);await catalog.discard(preview.id);assert.equal(counts().disposed,1);
});
test('skill installation requires a current exact review, stays app scoped and remains controllable',async t=>{
  const {catalog,directory,counts}=await fixture(t);await assert.rejects(catalog.install('unreviewed'),/expired/);
  const preview=await catalog.preview('example/project','demo');const installed=await catalog.install(preview.id);assert.equal(counts().installs,1);assert.equal(counts().disposed,1);
  const read=await executeSkillTool(catalog,'read_skill',{id:installed.id});assert.equal(read.instructions,instructions);assert.match(read.boundary,/no new permissions/);
  const profile=catalog.store.get('agentSkills',installed.id);assert.ok(profile.file.startsWith(await realpath(directory)));assert.equal(await readFile(join(profile.file.split('/.agents/')[0],'UPSTREAM-LICENSE.txt'),'utf8'),preview.licenseText);
  await assert.rejects(catalog.install(preview.id),/expired/);catalog.setEnabled(installed.id,false);await assert.rejects(catalog.read(installed.id),/not enabled/);
  catalog.setEnabled(installed.id,true);await writeFile(profile.file,'Modified');await assert.rejects(catalog.read(installed.id),/changed after review/);
});
test('changed installed instructions and private/local source requests cannot enable a skill',async t=>{
  const {catalog}=await fixture(t,{alterInstall:true});
  await assert.rejects(catalog.preview('file:///tmp/source','demo'),/public GitHub/);
  const review=await catalog.preview('example/project','demo');await assert.rejects(catalog.install(review.id),/differ/);assert.equal(catalog.list().length,0);
  const privateFixture=await fixture(t,{privateRepo:true});await assert.rejects(privateFixture.catalog.preview('example/project','demo'),/Only public/);
});
test('public RSS parsing returns source metadata without executing markup or accepting non-web URLs',()=>{
  const result=parseSearchFeed('<rss><item><title>W3C &amp; access</title><link>https://www.w3.org/WAI/</link><description><![CDATA[<b>Official</b> guidance]]></description></item><item><title>Unsafe</title><link>javascript:alert(1)</link></item></rss>');
  assert.equal(result.length,1);assert.equal(result[0].title,'W3C & access');assert.equal(result[0].snippet,'Official guidance');
});
