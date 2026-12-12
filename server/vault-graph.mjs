import { posix } from 'node:path';

const clean=text=>text.replace(/\\([\[\]()|# ])/g,'$1').trim();
const key=text=>text.normalize('NFC').toLocaleLowerCase();
const noExtension=path=>path.replace(/\.md$/i,'');
const stripCode=text=>text.replace(/^(`{3,}|~{3,}).*\r?\n[\s\S]*?^\1[^\n]*$/gm,'').replace(/`+[^`\n]*`+/g,'').replace(/%%[\s\S]*?%%/g,'').replace(/<!--[\s\S]*?-->/g,'');

export function describeNote(note){
  const body=stripCode(note.content),links=[];
  for(const m of body.matchAll(/(?<!\\)\[\[([^\]\n]+)\]\]/g))links.push({target:clean(m[1].split('|')[0]),format:'wiki'});
  for(const m of body.matchAll(/(?<!!)\[[^\]\n]*\]\(\s*(<[^>\n]+>|[^\s)]+)(?:\s+"[^"]*")?\s*\)/g))links.push({target:clean(m[1].replace(/^<|>$/g,'')),format:'markdown'});
  const tags=new Set([...body.matchAll(/(?:^|\s)#([\p{L}\p{N}_/-]+)/gu)].map(m=>m[1]).filter(t=>!/^\d+$/.test(t)));
  // Common Obsidian tags property forms; arbitrary YAML is not executed or inferred.
  const front=note.content.match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/)?.[1];
  if(front){const property=front.match(/^tags:[ \t]*(?:\[([^\]\n]*)\]|([^\n]+)|\n((?:[ \t]+-[^\n]*\n?)+))/m);if(property)for(const t of (property[1]||property[2]||property[3]||'').split(/[,\n]/)){const tag=t.trim().replace(/^[-\s]+/,'').replace(/^['"]|['"]$/g,'').replace(/^#/,'');if(/^[\p{L}\p{N}_/-]+$/u.test(tag))tags.add(tag);}}
  return {path:note.path,title:note.title,modifiedAt:note.modifiedAt,links,tags:[...tags].slice(0,100)};
}

export function buildVaultGraph(notes,{maxNodes=3000,maxEdges=12000}={}){
  const nodes=[],edges=[],warnings=[];const byPath=new Map(),byName=new Map(),ids=new Set(),edgeIds=new Set();
  const addNode=n=>{if(ids.has(n.id))return true;if(nodes.length>=maxNodes){warnings.push('Graph node limit reached. Some connections are omitted.');return false;}nodes.push(n);ids.add(n.id);return true;};
  const addEdge=(source,target,type)=>{if(source===target||!ids.has(source)||!ids.has(target))return;const id=JSON.stringify([source,target,type]);if(edgeIds.has(id))return;if(edges.length>=maxEdges){warnings.push('Graph connection limit reached.');return;}edgeIds.add(id);edges.push({source,target,type});};
  for(const note of notes){const n={id:'note:'+note.path,path:note.path,label:note.title||posix.basename(note.path,'.md'),kind:'note',group:posix.dirname(note.path)==='.'?'Vault':note.path.split('/')[0],modifiedAt:note.modifiedAt,tags:note.tags};
    if(!addNode(n))break;byPath.set(key(noExtension(note.path)),n);const name=key(noExtension(posix.basename(note.path)));byName.set(name,[...(byName.get(name)||[]),n]);}
  for(const note of notes){const source='note:'+note.path;if(!ids.has(source))continue;
    for(const {target,format} of note.links){
      let raw;try{raw=decodeURIComponent(target);}catch{continue;}
      raw=raw.split('#')[0].split('?')[0].trim();
      if(!raw||/^(?:[a-z][a-z\d+.-]*:|\/\/)/i.test(raw)||raw.includes('\\'))continue;
      if(posix.extname(raw)&&!raw.toLowerCase().endsWith('.md'))continue;
      const rootPath=noExtension(posix.normalize(raw.replace(/^\//,''))),relativePath=noExtension(posix.normalize(posix.join(posix.dirname(note.path),raw)));
      if(rootPath.startsWith('../')&&relativePath.startsWith('../'))continue;
      const candidates=byName.get(key(posix.basename(rootPath)))||[];
      let resolved;
      if(raw.startsWith('./')||raw.startsWith('../'))resolved=byPath.get(key(relativePath));
      else if(format==='markdown')resolved=byPath.get(key(relativePath))||byPath.get(key(rootPath));
      else resolved=byPath.get(key(rootPath))||byPath.get(key(relativePath));
      if(!resolved&&!raw.includes('/')&&candidates.length===1)resolved=candidates[0];
      if(resolved){addEdge(source,resolved.id,'link');continue;}
      const unresolvedId='missing:'+key(raw.startsWith('.')?relativePath:rootPath);
      addNode({id:unresolvedId,label:noExtension(raw),kind:'unresolved',group:'Unresolved',ambiguous:candidates.length>1&&!raw.includes('/'),tags:[]});addEdge(source,unresolvedId,'link');
    }
    for(const tag of note.tags){const id='tag:'+key(tag);addNode({id,label:'#'+tag,kind:'tag',group:'Tags',tags:[]});addEdge(source,id,'tag');}
  }
  const counts=new Map(nodes.map(n=>[n.id,{incoming:0,outgoing:0,connections:new Set()}]));
  for(const edge of edges){counts.get(edge.source).outgoing++;counts.get(edge.target).incoming++;counts.get(edge.source).connections.add(edge.target);counts.get(edge.target).connections.add(edge.source);}
  for(const node of nodes){const c=counts.get(node.id);Object.assign(node,{incoming:c.incoming,outgoing:c.outgoing,degree:c.connections.size});}
  return {nodes,edges,warnings:[...new Set(warnings)],counts:{notes:nodes.filter(n=>n.kind==='note').length,tags:nodes.filter(n=>n.kind==='tag').length,unresolved:nodes.filter(n=>n.kind==='unresolved').length,links:edges.filter(e=>e.type==='link').length},basis:'Explicit note links and tags; layout proximity is not a semantic relationship.'};
}
