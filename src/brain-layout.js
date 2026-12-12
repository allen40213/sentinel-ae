// A deterministic force layout runs in a worker, keeping voice/UI responsive.
export function layoutGraph(nodes,edges){
  const count=nodes.length;if(!count)return [];
  const groups=[...new Set(nodes.map(n=>n.group))].sort(),byId=new Map();
  const points=nodes.map((node,i)=>{
    const group=groups.indexOf(node.group),angle=i*2.399963229728653,spread=34*Math.sqrt(i+1);
    const p={id:node.id,x:Math.cos(angle)*spread+Math.cos(group/groups.length*Math.PI*2)*120,y:Math.sin(angle)*spread+Math.sin(group/groups.length*Math.PI*2)*120,vx:0,vy:0};byId.set(p.id,p);return p;
  });
  const links=edges.map(e=>[byId.get(e.source),byId.get(e.target)]).filter(([a,b])=>a&&b);
  for(let tick=0;tick<140;tick++){
    const cooling=1-tick/160;
    for(let i=0;i<count;i++){const a=points[i];for(let j=i+1;j<count;j++){const b=points[j];const dx=a.x-b.x,dy=a.y-b.y,d2=dx*dx+dy*dy+36;const force=210/d2*cooling;a.vx+=dx*force;a.vy+=dy*force;b.vx-=dx*force;b.vy-=dy*force;}}
    for(const [a,b] of links){const dx=b.x-a.x,dy=b.y-a.y,d=Math.max(1,Math.hypot(dx,dy)),force=(d-85)*.012*cooling;a.vx+=dx/d*force;a.vy+=dy/d*force;b.vx-=dx/d*force;b.vy-=dy/d*force;}
    for(const p of points){p.vx=(p.vx-p.x*.0018)*.72;p.vy=(p.vy-p.y*.0018)*.72;p.x+=Math.max(-20,Math.min(20,p.vx));p.y+=Math.max(-20,Math.min(20,p.vy));}
  }
  const minX=Math.min(...points.map(p=>p.x)),maxX=Math.max(...points.map(p=>p.x)),minY=Math.min(...points.map(p=>p.y)),maxY=Math.max(...points.map(p=>p.y));
  const scale=Math.min(840/Math.max(1,maxX-minX),540/Math.max(1,maxY-minY));
  return points.map(p=>({id:p.id,x:(p.x-(minX+maxX)/2)*scale+500,y:(p.y-(minY+maxY)/2)*scale+340}));
}
