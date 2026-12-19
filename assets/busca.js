/** Motor de busca do portal. Sem DOM: o HTML e os testes importam daqui. */

export const TIPOS = ['todos', 'empresas', 'folha'];

const STOP = new Set([
  'de', 'da', 'do', 'das', 'dos', 'em', 'e', 'a', 'o', 'as', 'os',
  'para', 'com', 'na', 'no', 'nas', 'nos', 'um', 'uma', 'uns', 'umas',
  'ao', 'aos', 'por',
]);

/**
 * Cidadão → vocabulário do orçamento.
 * Frases, não palavras soltas: “folha” de papel e “pessoal” de celular
 * não podem entrar no mesmo saco que salário.
 */
const GRUPO_FOLHA = [
  'folha de pagamento',
  'folha salarial',
  'vencimento',
  'vencimentos',
  'pessoal civil',
  'pessoal ativo',
  'custeio de pessoal',
  'despesas de pessoal',
  'obrigacoes patronais',
];
const SINONIMOS = {
  salario: GRUPO_FOLHA,
  salarios: GRUPO_FOLHA,
  salarial: GRUPO_FOLHA,
  remuneracao: GRUPO_FOLHA,
  remuneracoes: GRUPO_FOLHA,
  holerite: GRUPO_FOLHA,
  holerites: GRUPO_FOLHA,
  funcionalismo: GRUPO_FOLHA,
  remedio: ['medicamento', 'medicamentos', 'farmac'],
  remedios: ['medicamento', 'medicamentos', 'farmac'],
  lixo: ['residuo', 'residuos', 'limpeza urbana', 'coleta'],
  creche: ['infantil', 'creche', 'educacao infantil'],
  creches: ['infantil', 'creche', 'educacao infantil'],
  asfalto: ['pavimentacao', 'recapeamento', 'asfalto', 'paviment'],
  merenda: ['alimentacao escolar', 'merenda'],
};

const FRASES = [
  ['folha salarial', GRUPO_FOLHA],
  ['folhas salariais', GRUPO_FOLHA],
];

const PREFIXOS = new Set(['farmac', 'paviment', 'medicament']);
const PAPEL = /folha(s)? dupla|papel higien|toalha de papel|pacote com \d+ folhas?/;

export function norm(s) {
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}

/** Plural simples pt-BR: salarios→salario, servidores→servidor, obras→obra. */
export function singular(palavra) {
  const t = String(palavra || '');
  if (t.length < 4 || /^\d+$/.test(t)) return t;
  if (t.endsWith('oes') && t.length > 4) return t.slice(0, -3) + 'ao';
  if (t.endsWith('aes') && t.length > 4) return t.slice(0, -3) + 'ao';
  if (t.endsWith('ais') && t.length > 4) return t.slice(0, -3) + 'al';
  if (t.endsWith('eis') && t.length > 4) return t.slice(0, -3) + 'el';
  if (t.endsWith('ois') && t.length > 4) return t.slice(0, -3) + 'ol';
  if (t.endsWith('ns') && t.length > 4) return t.slice(0, -2) + 'm';
  if ((t.endsWith('res') || t.endsWith('zes') || t.endsWith('ses')) && t.length > 5) {
    return t.slice(0, -2);
  }
  if (t.endsWith('s') && !t.endsWith('ss')) return t.slice(0, -1);
  return t;
}

export function textoBusca(p) {
  const partes = [
    p.desc, p.fav, p.docId, p.acao, p.prog, p.nat, p.area, p.sub,
  ];
  return norm(partes.filter(Boolean).join(' '));
}

export function indexar(lista) {
  lista.forEach((p) => { p._t = textoBusca(p); });
  return lista;
}

export function orcamentarios(lista) {
  return lista.filter((p) => p.bucket !== 'extra');
}

export function filtrarTipo(lista, tipo) {
  if (tipo === 'empresas') return lista.filter((p) => p.bucket === 'fornecedor');
  if (tipo === 'folha') return lista.filter((p) => p.bucket === 'folha' || p.bucket === 'iprev');
  return lista.filter((p) => p.bucket !== 'extra');
}

function tokensBrutos(consulta) {
  return norm(consulta).split(/[^a-z0-9]+/).filter(Boolean);
}

function expandirTermo(token) {
  const formas = new Set([token, singular(token)]);
  const grupo = [];
  for (const f of formas) {
    if (SINONIMOS[f]) {
      for (const s of SINONIMOS[f]) grupo.push(norm(s));
    }
  }
  if (grupo.length) return [...new Set(grupo)];
  return [...formas];
}

function ehGrupoFolha(grupo) {
  return grupo.length === GRUPO_FOLHA.length && GRUPO_FOLHA.every((t) => grupo.includes(t));
}

/** Cada item é um grupo OU; todos os grupos precisam bater (E). */
export function gruposDaConsulta(consulta) {
  let resto = ' ' + norm(consulta) + ' ';
  const grupos = [];
  const frases = [...FRASES].sort((a, b) => b[0].length - a[0].length);
  for (const [frase, expansao] of frases) {
    const alvo = ' ' + frase + ' ';
    if (resto.includes(alvo)) {
      grupos.push([...GRUPO_FOLHA]);
      resto = resto.split(alvo).join(' ');
    }
  }
  for (const tok of tokensBrutos(resto)) {
    if (STOP.has(tok) || tok.length < 2) continue;
    grupos.push(expandirTermo(tok));
  }
  return grupos;
}

function escapar(s) {
  return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function contemTermo(texto, termo) {
  if (!termo) return false;
  if (termo.includes(' ') || PREFIXOS.has(termo) || termo.length <= 4) {
    return texto.includes(termo);
  }
  const formas = new Set([termo, termo + 's', termo + 'es']);
  for (const f of formas) {
    const re = new RegExp('(?:^|[^a-z0-9])' + escapar(f) + '(?:[^a-z0-9]|$)');
    if (re.test(texto)) return true;
  }
  return false;
}

function casaFolhaSolta(texto) {
  if (/folha de pagamento|folha salarial/.test(texto)) return true;
  if (!/(?:^|[^a-z0-9])folhas?(?:[^a-z0-9]|$)/.test(texto)) return false;
  return !PAPEL.test(texto);
}

export function casaConsulta(textoNorm, consulta) {
  const grupos = gruposDaConsulta(consulta);
  if (!grupos.length) return false;
  const t = textoNorm || '';
  return grupos.every((grupo) => {
    if (grupo.length === 1 && (grupo[0] === 'folha' || grupo[0] === 'folhas')) {
      return casaFolhaSolta(t);
    }
    return grupo.some((termo) => contemTermo(t, termo));
  });
}

export function casaPagamento(p, consulta) {
  const grupos = gruposDaConsulta(consulta);
  if (grupos.some(ehGrupoFolha) && (p.bucket === 'folha' || p.bucket === 'iprev')) {
    const outros = grupos.filter((g) => !ehGrupoFolha(g));
    if (!outros.length) return true;
    return outros.every((grupo) => grupo.some((termo) => contemTermo(p._t || '', termo)));
  }
  if (grupos.length === 1 && grupos[0].length <= 2 && grupos[0].some((x) => x === 'folha' || x === 'folhas')) {
    if (p.bucket === 'folha' || p.bucket === 'iprev') return true;
  }
  return casaConsulta(p._t, consulta);
}

export function casaPadrao(textoNorm, padrao) {
  try {
    return new RegExp(padrao).test(textoNorm || '');
  } catch (e) {
    return casaConsulta(textoNorm, padrao);
  }
}

export function buscarLista(lista, { consulta, padrao, tipo } = {}) {
  const base = filtrarTipo(lista, tipo || 'todos');
  const casou = padrao
    ? (p) => casaPadrao(p._t, padrao)
    : (p) => casaPagamento(p, consulta);
  return base.filter(casou).sort((a, b) => b.bruto - a.bruto);
}

export function quemRecebeu(p) {
  if (p.bucket === 'folha') {
    return { id: 'folha', nome: 'Salários dos servidores', olho: 'Folha e pessoal', empresa: false };
  }
  if (p.bucket === 'iprev') {
    return { id: 'iprev', nome: 'Previdência dos servidores', olho: 'Previdência', empresa: false };
  }
  return { id: p.docId, nome: p.fav, olho: 'Empresa', empresa: true };
}

export function rotuloTipo(tipo) {
  if (tipo === 'empresas') return 'Empresas';
  if (tipo === 'folha') return 'Folha e pessoal';
  return 'Todos';
}
