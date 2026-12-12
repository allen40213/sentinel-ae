import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { openStore } from '../server/store.mjs';

const store=openStore(fileURLToPath(new URL('../data/sentinel.sqlite',import.meta.url)));
try{
  const id='sentinel-planning-2026-12-12';
  if(!store.get('contextNotes',id))store.save('contextNotes',{id,title:'Sentinel AE — agreed product direction',sourceLabel:'User-authorized planning summary · December 12, 2026 · not a full transcript',content:readFileSync(new URL('../work/planning-memory.md',import.meta.url),'utf8'),archived:false});
  console.log('Planning summary is available for local recall. No personal vault was accessed.');
}finally{store.close();}
