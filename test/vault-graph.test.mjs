import test from 'node:test';
import assert from 'node:assert/strict';
import { describeNote,buildVaultGraph } from '../server/vault-graph.mjs';
import { graphSubset } from '../src/brain-graph.js';
import { layoutGraph } from '../src/brain-layout.js';
import { MemoryService } from '../server/memory.mjs';
import { openStore } from '../server/store.mjs';
import { executeMemoryTool } from '../server/memory-tools.mjs';
import { mkdtempSync,mkdirSync,writeFileSync,rmSync,symlinkSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';

const note=(path,content)=>describeNote({path,content,title:path.replace(/\.md$/,''),modifiedAt:'2026-12-12T10:00:00Z'});
test('graph resolves real wiki, alias, heading, embedded and encoded Markdown links without inventing edges',()=>{
  const graph=buildVaultGraph([
    note('Home.md','[[Work/Procedure#Steps|Start]] ![[Work/Procedure]] [Notes](Work/More%20notes.md) [[Missing note]] [[#Local heading]] [External](https://example.com) ![Image](image.png)'),
    note('Work/Procedure.md','[[More notes]] [Home](../Home.md)'),
    note('Work/More notes.md','A standalone note.'),
  ]);
  const edges=graph.edges.map(e=>[e.source,e.target]);
  assert.deepEqual(edges,[['note:Home.md','note:Work/Procedure.md'],['note:Home.md','missing:missing note'],['note:Home.md','note:Work/More notes.md'],['note:Work/Procedure.md','note:Work/More notes.md'],['note:Work/Procedure.md','note:Home.md']]);
  assert.equal(graph.counts.notes,3);assert.equal(graph.counts.unresolved,1);assert.equal(graph.nodes.find(n=>n.id==='note:Work/Procedure.md').incoming,1);
});
test('code, comments, escapes, hidden syntax and ambiguous duplicate names do not create false resolved connections',()=>{
  const graph=buildVaultGraph([note('Home.md','```md\n[[Fake]]\n```\n`[[Inline]]`\n%% [[Comment]] %%\n<!-- [[HTML]] -->\n\\[[Escaped]]\n[[Duplicate]]'),note('A/Duplicate.md',''),note('B/Duplicate.md','')]);
  assert.equal(graph.edges.length,1);const target=graph.nodes.find(n=>n.kind==='unresolved');assert.equal(target.label,'Duplicate');assert.equal(target.ambiguous,true);
});
test('tags include common frontmatter and inline forms and are distinct from note links',()=>{
  const graph=buildVaultGraph([note('One.md','---\ntags: [accessibility, "training"]\n---\n# Heading\n#workflow/notes #123\n'),note('Two.md','---\ntags:\n  - accessibility\n  - work\n---\nBody')]);
  assert.equal(graph.counts.tags,4);assert.equal(graph.edges.filter(e=>e.type==='link').length,0);
  assert.equal(graph.nodes.find(n=>n.id==='tag:accessibility').incoming,2);
});
test('graph filters, local depth and deterministic worker layout remain navigable',()=>{
  const graph=buildVaultGraph([note('A.md','[[B]] #topic'),note('B.md','[[C]]'),note('C.md','[[D]]'),note('D.md',''),note('Other.md','')]);
  let subset=graphSubset(graph,{focus:'note:A.md',depth:1});assert.deepEqual(new Set(subset.nodes.map(n=>n.id)),new Set(['note:A.md','note:B.md']));
  subset=graphSubset(graph,{focus:'note:A.md',depth:2});assert.ok(subset.nodes.some(n=>n.id==='note:C.md'));assert.equal(subset.nodes.some(n=>n.id==='note:D.md'),false);
  assert.equal(graphSubset(graph,{query:'other'}).nodes.length,1);assert.equal(graphSubset(graph,{orphans:false}).nodes.some(n=>n.id==='note:Other.md'),false);
  const first=layoutGraph(subset.nodes,subset.edges),second=layoutGraph(subset.nodes,subset.edges);assert.deepEqual(first,second);assert.ok(first.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)));
  const capped=graphSubset(graph,{limit:2,selected:'note:Other.md'});assert.equal(capped.nodes.length,2);assert.ok(capped.nodes.some(n=>n.id==='note:Other.md'));
});
test('graph scope, edits, disconnect and hosted privacy follow the vault connection',t=>{
  const dir=mkdtempSync(join(tmpdir(),'sentinel-graph-')),vault=join(dir,'Vault');mkdirSync(vault);mkdirSync(join(vault,'Allowed'));mkdirSync(join(vault,'Private'));
  writeFileSync(join(vault,'Allowed','Home.md'),'[[Neighbor]] [[Private/Hidden]]');writeFileSync(join(vault,'Allowed','Neighbor.md'),'# Neighbor');writeFileSync(join(vault,'Private','Hidden.md'),'# Confidential title');symlinkSync(join(vault,'Private','Hidden.md'),join(vault,'Allowed','Linked.md'));
  const store=openStore(join(dir,'test.sqlite')),memory=new MemoryService(store);t.after(()=>{memory.close();store.close();rmSync(dir,{recursive:true,force:true});});
  const config={path:vault,folders:['Allowed'],writeFolder:'Sentinel',shareWithAgent:false};memory.connect(config);
  let graph=memory.graph();assert.equal(graph.counts.notes,2);assert.equal(JSON.stringify(graph).includes('Confidential title'),false);assert.equal(graph.counts.unresolved,1);
  assert.equal(executeMemoryTool(memory,store,'main','vault_connections',{note:'Neighbor'}).available,false);
  memory.connect({...config,shareWithAgent:true});const result=executeMemoryTool(memory,store,'main','vault_connections',{note:'Neighbor'});assert.equal(result.connections[0].direction,'backlink');
  writeFileSync(join(vault,'Allowed','Home.md'),'No links now.');graph=memory.graph();assert.equal(graph.edges.length,0);
  memory.disconnect();assert.equal(memory.graph().nodes.length,0);
});
test('graph limits report omitted connections and do not create dangling edges',()=>{
  const graph=buildVaultGraph([note('A.md','[[B]] [[C]] [[D]]')],{maxNodes:2,maxEdges:1});assert.equal(graph.nodes.length,2);assert.equal(graph.edges.length,1);assert.ok(graph.warnings.length);const ids=new Set(graph.nodes.map(n=>n.id));assert.ok(graph.edges.every(e=>ids.has(e.source)&&ids.has(e.target)));
});
