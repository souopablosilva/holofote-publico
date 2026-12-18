import { boot, esc, comAno } from './lib.js';

function anoDaPagina() {
  const main = document.querySelector('main');
  if (main?.dataset.ano) return main.dataset.ano;
  const a = document.querySelector('#quem a[href*="ano="]');
  if (a) {
    try {
      const ano = new URL(a.getAttribute('href'), document.baseURI).searchParams.get('ano');
      if (ano) return ano;
    } catch (e) {}
  }
  const txt = document.getElementById('quando')?.textContent || '';
  const m = txt.match(/exerc[íi]cio de (\d{4})/i);
  return m ? m[1] : null;
}

await boot('atencao', { anoPadrao: anoDaPagina() });
document.querySelectorAll('.crumbs a[href]').forEach(a => {
  a.href = comAno(a.getAttribute('href'));
});
const og = document.querySelector('meta[property="og:title"]');
if (og && og.content) document.title = og.content;

const link = document.getElementById('link');
if (link) link.value = location.href;

function dataStatus(iso) {
  if (!iso || String(iso).length !== 10) return '';
  const s = String(iso);
  return s.slice(8, 10) + '/' + s.slice(5, 7) + '/' + s.slice(0, 4);
}

function statusDoPagamento(itens, pid) {
  const suf = '-' + String(pid);
  const chaves = Object.keys(itens || {}).filter(k => k === String(pid) || k.endsWith(suf));
  if (!chaves.length) return null;
  const peso = { confirmado: 0, prefeitura_explicou: 1, descartado: 2, em_aberto: 3 };
  chaves.sort((a, b) => (peso[itens[a].status] ?? 9) - (peso[itens[b].status] ?? 9) || a.localeCompare(b));
  return itens[chaves[0]];
}

async function lerStatus() {
  const pid = document.querySelector('main')?.dataset.pagamento;
  if (!pid) return;
  let doc;
  try {
    const r = await fetch('data/status-alertas.json', { cache: 'no-cache' });
    if (!r.ok) return;
    doc = await r.json();
  } catch (e) {
    return;
  }
  const info = statusDoPagamento(doc.itens || {}, pid);
  if (!info) return;
  const rotulo = Object.fromEntries((doc.legenda || []).map(s => [s.id, s.rotulo]));
  const st = info.status || 'em_aberto';
  const texto = rotulo[st] || st || 'Pedido em aberto';
  const mostra = st !== 'em_aberto' || info.nota;
  const nota = document.getElementById('nota-status');
  const meta = document.getElementById('meta-status');
  if (!mostra) {
    if (nota) nota.hidden = true;
    return;
  }
  if (meta) {
    meta.innerHTML = '<span class="ponto slate" aria-hidden="true"></span>' + esc(texto)
      + (info.nota ? '. ' + esc(info.nota) : (st === 'em_aberto' ? '. Ainda não há resposta registrada aqui.' : ''));
  }
  if (!nota) return;
  const partes = [];
  const quando = dataStatus(info.data);
  if (quando) partes.push(esc(quando) + '.');
  if (info.nota) partes.push(esc(info.nota));
  if (info.fonte) partes.push('<a href="' + esc(info.fonte) + '" rel="noopener">Fonte da explicação</a>');
  nota.hidden = partes.length === 0;
  nota.innerHTML = partes.join(' ');
}

function aviso(id, ok, certo, falha) {
  const el = document.getElementById(id);
  if (!el) return;
  el.hidden = false;
  el.textContent = ok ? certo : falha;
}

async function copiar(texto) {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(texto);
      return true;
    } catch (e) {
      /* tenta o caminho antigo */
    }
  }
  const area = document.createElement('textarea');
  area.value = texto;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.left = '-9999px';
  document.body.appendChild(area);
  area.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
  area.remove();
  return ok;
}

document.getElementById('copiar')?.addEventListener('click', async () => {
  const texto = document.getElementById('pedido')?.value || '';
  const ok = await copiar(texto);
  aviso('aviso-copia', ok, 'Pedido copiado.', 'Selecione o texto acima e copie.');
});

document.getElementById('compartilhar')?.addEventListener('click', async () => {
  const url = location.href;
  const title = document.title;
  const text = document.querySelector('meta[name="description"]')?.content || '';
  if (navigator.share) {
    try {
      await navigator.share({ title, text, url });
      aviso('aviso-link', true, 'Compartilhamento aberto.', 'Compartilhamento aberto.');
      return;
    } catch (e) {
      if (e && e.name === 'AbortError') return;
    }
  }
  const ok = await copiar(url);
  if (link) {
    link.focus();
    link.select();
  }
  aviso('aviso-link', ok, 'Link copiado.', 'Selecione o endereço e copie.');
});

document.querySelectorAll('.desc-portal .desc-toggle').forEach(btn => {
  btn.addEventListener('click', () => {
    const box = btn.closest('.desc-portal');
    if (!box) return;
    const aberta = box.classList.toggle('aberta');
    btn.setAttribute('aria-expanded', aberta ? 'true' : 'false');
    btn.textContent = aberta ? 'Ver menos' : 'Ver descrição completa';
  });
});

await lerStatus();
