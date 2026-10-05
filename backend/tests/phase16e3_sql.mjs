import {readFile} from 'node:fs/promises';
const root=new URL('../../',import.meta.url);
let source=await readFile(new URL('phase16e2b_sql.mjs',import.meta.url),'utf8');
source=source.replace("new URL('../../', import.meta.url)",`new URL(${JSON.stringify(root.href)})`).replaceAll('phase16e2b-sql-evidence.json','phase16e3-sql-evidence.json');
await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
