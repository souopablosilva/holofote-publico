
import { chromium } from 'playwright-core';
const b = await chromium.launch({ executablePath:'/usr/bin/google-chrome', args:['--no-sandbox'] });
for (const [w,h] of [[390,844],[360,640],[1440,900]]) {
  const p = await (await b.newContext({viewport:{width:w,height:h}})).newPage();
  await p.goto('http://127.0.0.1:8080/home-a-historia.html',{waitUntil:'networkidle'}); await p.waitForTimeout(500);
  const steps=await p.$$('.step');
  for (const [i,s] of steps.entries()) { await p.evaluate(el=>window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 57),s); await p.waitForTimeout(600);
    const r = await p.evaluate((i)=>{const st=document.querySelector('.sticky').getBoundingClientRect(); const c=document.querySelector('.step[data-i="'+i+'"] .card').getBoundingClientRect(); return {stickyBottom:Math.round(st.bottom), cardTop:Math.round(c.top), cardBottom:Math.round(c.bottom), vh:innerHeight};}, i);
    console.log(w+'x'+h, 'passo', i+1, JSON.stringify(r), r.cardTop < r.stickyBottom-1 ? 'SOBREPOSTO' : (r.cardBottom>h-70 && w<900 ? 'corta embaixo' : 'ok')); }
}
await b.close();
