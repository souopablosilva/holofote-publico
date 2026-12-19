/** Leitura, validação e montagem de URLs com ?ano=. */

const ANO_RE = /^\d{4}$/;

export function anoValido(valor) {
  const s = String(valor ?? '').trim();
  return ANO_RE.test(s) ? s : '';
}

export function lerAnoDaBusca(search) {
  const bruto = new URLSearchParams(search || '').get('ano');
  return anoValido(bruto);
}

export function anosDisponiveis(municipio) {
  const lista = (municipio && municipio.anos) || [];
  return lista.map((a) => String(a.ano));
}

export function resolverAnoVista(pedido, municipio, exercicioAtual) {
  const atual = String(exercicioAtual || (municipio && municipio.exercicio) || '');
  const pedidoOk = anoValido(pedido);
  if (!pedidoOk) return atual;
  const meta = ((municipio && municipio.anos) || []).find((a) => String(a.ano) === pedidoOk);
  return meta ? String(meta.ano) : atual;
}

export function aplicarAnoNaUrl(url, ano, exercicioAtual) {
  const alvo = anoValido(ano);
  const atual = String(exercicioAtual || '');
  if (!alvo || alvo === atual) url.searchParams.delete('ano');
  else url.searchParams.set('ano', alvo);
  return url;
}

export function comAno(href, anoVista, exercicioAtual, baseURI) {
  if (!anoVista || String(anoVista) === String(exercicioAtual)) return href;
  const url = new URL(href, baseURI);
  url.searchParams.set('ano', String(anoVista));
  const caminho = url.pathname.replace(/^\//, '');
  return caminho + url.search + url.hash;
}

export function hrefDoAno(ano, exercicioAtual, hrefAtual, extras) {
  const url = new URL(hrefAtual);
  aplicarAnoNaUrl(url, ano, exercicioAtual);
  if (extras && extras.clearMes) url.searchParams.delete('mes');
  return url;
}

export function anoDaPagina(doc) {
  const raiz = doc || (typeof document !== 'undefined' ? document : null);
  if (!raiz) return null;
  const main = raiz.querySelector('main');
  const marcado = anoValido(main && main.dataset ? main.dataset.ano : '');
  if (marcado) return marcado;
  const a = raiz.querySelector('#quem a[href*="ano="]');
  if (a) {
    try {
      const base = (typeof document !== 'undefined' && document.baseURI) || 'http://local/';
      const ano = anoValido(new URL(a.getAttribute('href'), base).searchParams.get('ano'));
      if (ano) return ano;
    } catch (e) { /* segue para o texto visível */ }
  }
  const txt = (raiz.getElementById && raiz.getElementById('quando')
    ? raiz.getElementById('quando').textContent
    : '') || '';
  const m = txt.match(/exerc[íi]cio de (\d{4})/i);
  return m ? m[1] : null;
}
