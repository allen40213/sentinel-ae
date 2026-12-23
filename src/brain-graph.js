export function graphSubset(graph,{query='',folder='',tags=false,unresolved=true,orphans=true,focus='',depth=1,selected='',limit=600}){
  let nodes=graph.nodes.filter(n=>(tags||n.kind!=='tag')&&(unresolved||n.kind!=='unresolved')&&(orphans||n.degree>0)&&(!folder||n.group===folder));
  if(focus){const neighborhood=new Set([focus]);for(let i=0;i<depth;i++){const next=new Set(neighborhood);for(const e of graph.edges)if(neighborhood.has(e.source))next.add(e.target);else if(neighborhood.has(e.target))next.add(e.source);for(const id of next)neighborhood.add(id);}nodes=nodes.filter(n=>neighborhood.has(n.id));}
  if(query.trim()){const needle=query.trim().toLocaleLowerCase();nodes=nodes.filter(n=>(n.label+' '+(n.path||'')+' '+n.tags.join(' ')).toLocaleLowerCase().includes(needle));}
  nodes.sort((a,b)=>b.degree-a.degree||a.label.localeCompare(b.label));
  const total=nodes.length,chosen=nodes.find(n=>n.id===selected);nodes=nodes.slice(0,limit);if(chosen&&!nodes.some(n=>n.id===selected))nodes=[...nodes.slice(0,limit-1),chosen];const ids=new Set(nodes.map(n=>n.id));
  return {nodes,edges:graph.edges.filter(e=>ids.has(e.source)&&ids.has(e.target)),total};
}

