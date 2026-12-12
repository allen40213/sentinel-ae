import { DatabaseSync } from 'node:sqlite';
import { randomUUID } from 'node:crypto';
import { mkdirSync,chmodSync,existsSync } from 'node:fs';
import { dirname } from 'node:path';

export function openStore(path) {
  mkdirSync(dirname(path), { recursive: true, mode: 0o700 });
  const db = new DatabaseSync(path);
  db.exec('PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS records (kind TEXT NOT NULL, id TEXT PRIMARY KEY, data TEXT NOT NULL);');
  if(path!==':memory:')for(const file of [path,path+'-wal',path+'-shm'])if(existsSync(file))chmodSync(file,0o600);
  const all = db.prepare('SELECT data FROM records WHERE kind=?');
  const one = db.prepare('SELECT data FROM records WHERE kind=? AND id=?');
  const put = db.prepare('INSERT INTO records(kind,id,data) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data');
  let changes=0;
  const store = {
    revision:()=>`${db.prepare('PRAGMA data_version').get().data_version}:${changes}`,
    list: kind => all.all(kind).map(r => JSON.parse(r.data)).sort((a,b) => a.createdAt.localeCompare(b.createdAt)),
    get: (kind,id) => { const r=one.get(kind,id); return r ? JSON.parse(r.data) : null; },
    save: (kind,data) => { const value={id:randomUUID(),createdAt:new Date().toISOString(),...data,updatedAt:new Date().toISOString()}; put.run(kind,value.id,JSON.stringify(value)); changes++; return value; },
    patch: (kind,id,patch) => { const old=store.get(kind,id); if(!old) throw Object.assign(new Error('Item not found'),{status:404}); return store.save(kind,{...old,...patch,id:old.id,createdAt:old.createdAt}); },
    close: () => db.close(),
  };
  if(!store.get('chats','main')) store.save('chats',{id:'main',title:'Main conversation'});
  return store;
}
