
import { chromium } from 'playwright-core';
const b = await chromium.launch({ executablePath:'/usr/bin/google-chrome', args:['--no-sandbox'] });
const p = await (await b.newContext({viewport:{width:1440,height:900}})).newPage();
await p.goto('http://127.0.0.1:8080/home-b-mapa.html',{waitUntil:'networkidle'}); await p.click('[data-v=sankey]'); await p.waitForTimeout(800);
console.log(await p.evaluate(()=>{const c=echarts.getInstanceByDom(document.getElementById('sankey')); const o=c.getOption().series[0]; return JSON.stringify({nodes:o.data.map(n=>n.name), links:o.links.filter(l=>!o.data.some(n=>n.name===l.target)).length, tipos:o.links.filter(l=>l.target.includes('Sal')).slice(0,3)});}));
await b.close();
