
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
const SHOTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'shots');
mkdirSync(SHOTS, { recursive: true });
const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args:['--no-sandbox'] });
// Fotografa o portal anterior, servido à parte na porta 8787. Não é este site.
const pages = [['home','/'],['areas','/areas'],['area-educacao','/areas/educacao'],['empresas','/quem-recebeu'],['pagamentos','/pagamentos'],['pagamento','/pagamentos/164744'],['contratacoes','/contratacoes'],['atencao','/atencao']];
for (const [w,tag] of [[390,'mobile'],[1440,'desktop']]) {
  const ctx = await b.newContext({ viewport:{width:w,height: w===390?844:900}, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  const errs=[]; p.on('console', m=>{ if(m.type()==='error') errs.push(m.text())});
  for (const [n,u] of pages) {
    await p.goto('http://127.0.0.1:8787'+u, {waitUntil:'networkidle'}); await p.waitForTimeout(800);
    const h = await p.evaluate(()=>document.body.scrollHeight);
    await p.screenshot({ path: path.join(SHOTS, 'atual-'+n+'-'+tag+'.png'), fullPage: true });
    const txt = await p.evaluate(()=>document.body.innerText.slice(0,1200));
    console.log('==',n,tag,'height',h, tag==='mobile'? '\n'+txt.replace(/\n+/g,' | ').slice(0,900):'');
  }
  console.log('errors', errs.slice(0,5));
}
await b.close();
