import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
const SHOTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'shots');
mkdirSync(SHOTS, { recursive: true });
const U=process.argv[2];
const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
for (const [t,w,h] of [['mobile',390,844],['desktop',1440,900]]){
 const p=await (await b.newContext({viewport:{width:w,height:h},deviceScaleFactor:2,isMobile:w<500})).newPage();
 const e=[];p.on('pageerror',x=>e.push(x.message));p.on('console',m=>{if(m.type()==='error')e.push(m.text())});
 await p.goto(U,{waitUntil:'networkidle',timeout:60000});await p.waitForTimeout(1500);
 await p.screenshot({path:path.join(SHOTS, `raiz-${t}.png`)});console.log(t,'errors',e.length,e.slice(0,3));
}
await b.close();
