
import { chromium } from 'playwright-core';
const b = await chromium.launch({ executablePath:'/usr/bin/google-chrome', args:['--no-sandbox'] });
const p = await (await b.newContext({viewport:{width:360,height:640}})).newPage();
await p.goto('http://127.0.0.1:8080/home-a-historia.html',{waitUntil:'networkidle'}); await p.waitForTimeout(500);
console.log(await p.evaluate(()=>{const s=document.querySelector('.step'); const cs=getComputedStyle(s); return JSON.stringify({stick:getComputedStyle(document.documentElement).getPropertyValue('--stick'), pt:cs.paddingTop, align:cs.alignItems, stepTop:s.getBoundingClientRect().top, scrollY});}));
await b.close();
