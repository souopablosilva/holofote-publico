/** Motor de busca do portal. Sem DOM: o HTML e os testes importam daqui. */

export const TIPOS = ['todos', 'empresas', 'folha'];
export const ORDENS = ['maior', 'menor'];

export function ordenarPorValor(lista, ordem) {
  const sinal = ordem === 'menor' ? 1 : -1;
  return [...lista].sort((a, b) => sinal * (a.bruto - b.bruto) || b.data - a.data || a.id - b.id);
}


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

const GRUPO_POSTO = [
  'ubs',
  'atencao basica',
  'estrategia saude da familia',
  'unidades e centros de saude',
  'bloco de atencao basica',
  'construcao de unidades e centros de saude',
];
const GRUPO_URGENCIA = [
  'urgencia e emergencia',
  'atendimento de urgencia',
  'urgencia',
  'emergencia',
];
const GRUPO_HOSPITAL = [
  'hospital',
  'hospitais',
  'hospitalar',
  'assistencia hospitalar',
  'atencao hospitalar',
  'gestao da atencao hospitalar',
];
const GRUPO_MEDICO = [
  'medico',
  'medicos',
  'medicina',
  'atendimento medico',
  'atendimentos medicos',
  'medico hospitalar',
];
const GRUPO_DENTE = [
  'odontolog',
  'saude bucal',
  'atencao basica em saude bucal',
  'atencao especializada em saude bucal',
  'dental',
];
const GRUPO_VACINA = [
  'vacina',
  'vacinas',
  'vacinacao',
  'vigilancia em saude',
  'bloco vigilancia em saude',
];
const GRUPO_EXAME = [
  'exame',
  'exames',
  'analises clinicas',
];
const GRUPO_ONIBUS = [
  'onibus',
  'transporte coletivo',
  'transportes coletivos',
  'transporte publico',
  'transporte coletivo urbano',
  'subsidio ao transporte',
  'gestao do transporte coletivo',
];
const GRUPO_VIA = [
  'pavimentacao',
  'recapeamento',
  'asfalto',
  'paviment',
  'manutencao de vias',
  'vias urbanas',
  'pavimentacao recapeamento',
];
const GRUPO_OBRA = [
  'obras',
  'obras publicas',
  'obras e instalacoes',
  'execucao de obras publicas',
];
const GRUPO_GUARDA = [
  'guardas civis',
  'gcm',
  'policiamento',
  'guarda municipal',
  'protecao a populacao e proprios',
];
const GRUPO_LUZ = [
  'energia eletrica',
  'iluminacao publica',
  'forca e luz',
  'rede de iluminacao',
  'iluminacao publica',
];
const GRUPO_AGUA = [
  'fornecimento de agua',
  'agua e esgoto',
  'saneamento basico',
  'infraestrutura de agua',
  'obras de drenagem e infraestrutura de agua',
];
const GRUPO_COMBUSTIVEL = [
  'combustivel',
  'combustiveis',
  'aquisicao de combustiveis',
  'gestao e aquisicao de combustiveis',
  'abastecimento em veiculos',
  'gerenciamento do abastecimento',
];
const GRUPO_INFORMATICA = [
  'informatica',
  'tecnologia da informacao',
  'tecnologia da informacao e comunicacao',
  'servicos de tecnologia da informacao',
];
const GRUPO_ALUGUEL = [
  'locacao de imovel',
  'locacao de bem imovel',
  'locacao de imoveis',
  'aluguel',
];
const GRUPO_PUBLICIDADE = [
  'propaganda',
  'publicidade',
  'publicacao oficial',
  'comunicacao social',
];
const GRUPO_APOSENTADORIA = [
  'aposentadoria',
  'aposentadorias',
  'aposentadorias e reformas',
  'pessoal inativo',
  'inativo e pensionistas',
];
const GRUPO_PENSAO = [
  'pensoes',
  'pensionistas',
  'pessoal inativo',
  'inativo e pensionistas',
];
const GRUPO_CESTA = [
  'cesta basica',
  'cestas basicas',
  'seguranca de renda',
  'beneficios socioassistenciais',
  'seguranca de renda e beneficios',
];
const GRUPO_ASSISTENCIA = [
  'assistencia social',
  'socioassistencial',
  'servicos socioassistenciais',
  'rede de apoio socioassistencial',
];

function grupo(...termos) {
  return termos;
}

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
  lixo: ['residuo', 'residuos', 'limpeza urbana', 'coleta', 'coleta de lixo'],
  creche: ['infantil', 'creche', 'educacao infantil'],
  creches: ['infantil', 'creche', 'educacao infantil'],
  asfalto: GRUPO_VIA,
  merenda: ['alimentacao escolar', 'merenda'],

  postinho: GRUPO_POSTO,
  ubs: GRUPO_POSTO,
  upa: GRUPO_URGENCIA,
  hospital: GRUPO_HOSPITAL,
  hospitais: GRUPO_HOSPITAL,
  medico: GRUPO_MEDICO,
  medicos: GRUPO_MEDICO,
  dentista: GRUPO_DENTE,
  dentistas: GRUPO_DENTE,
  vacina: GRUPO_VACINA,
  vacinas: GRUPO_VACINA,
  exame: GRUPO_EXAME,
  exames: GRUPO_EXAME,
  ambulancia: grupo('ambulancia', 'ambulancias'),
  ambulancias: grupo('ambulancia', 'ambulancias'),

  escola: grupo('escola', 'escolas', 'escolar', 'unidade escolar', 'unidades escolares', 'predios da educacao'),
  escolas: grupo('escola', 'escolas', 'escolar', 'unidade escolar', 'unidades escolares', 'predios da educacao'),
  professor: grupo('professor', 'professores'),
  professores: grupo('professor', 'professores'),
  ensino: grupo('ensino', 'ensino fundamental', 'ensino profissional', 'ensino superior'),
  uniforme: grupo('uniforme', 'uniformes', 'uniforme escolar'),
  uniformes: grupo('uniforme', 'uniformes', 'uniforme escolar'),
  faculdade: grupo('ensino superior', 'universitario', 'universidade', 'fatec', 'etec', 'faculdade'),
  faculdades: grupo('ensino superior', 'universitario', 'universidade', 'fatec', 'etec', 'faculdade'),

  onibus: GRUPO_ONIBUS,
  passagem: grupo('passagem', 'passagens', 'transporte coletivo', 'transportes coletivos', 'auxilio transporte'),
  passagens: grupo('passagem', 'passagens', 'transporte coletivo', 'transportes coletivos', 'auxilio transporte'),
  transito: grupo('transito', 'sinalizacao viaria', 'fundo municipal de transito', 'fumtran'),
  semaforo: grupo('semaforo', 'semaforos', 'sinalizacao viaria', 'sinalizacao'),
  semaforos: grupo('semaforo', 'semaforos', 'sinalizacao viaria', 'sinalizacao'),
  buraco: GRUPO_VIA,
  buracos: GRUPO_VIA,
  obra: GRUPO_OBRA,
  obras: GRUPO_OBRA,
  reforma: grupo('reforma', 'reformas'),
  reformas: grupo('reforma', 'reformas'),
  ponte: grupo('ponte', 'pontes', 'construcao de ponte', 'pontes e viadutos'),
  pontes: grupo('ponte', 'pontes', 'construcao de ponte', 'pontes e viadutos'),
  calcada: grupo('calcada', 'calcadas', 'calcamento', 'pedestre'),
  calcadas: grupo('calcada', 'calcadas', 'calcamento', 'pedestre'),

  policia: grupo('policia', 'policiais', 'policiamento', 'policia militar', 'policiais militares'),
  guarda: GRUPO_GUARDA,
  guardas: GRUPO_GUARDA,
  seguranca: grupo('seguranca publica', 'policiamento', 'secretaria de seguranca'),
  camera: grupo('camera', 'cameras', 'monitoramento por cameras', 'videomonitoramento'),
  cameras: grupo('camera', 'cameras', 'monitoramento por cameras', 'videomonitoramento'),
  monitoramento: grupo('monitoramento', 'videomonitoramento', 'monitoramento por cameras', 'central de monitoramento'),

  luz: GRUPO_LUZ,
  energia: grupo('energia eletrica', 'energia', 'forca e luz'),
  iluminacao: grupo('iluminacao', 'iluminacao publica', 'rede de iluminacao'),
  agua: GRUPO_AGUA,
  esgoto: grupo('esgoto', 'agua e esgoto', 'rede coletora de esgoto', 'infraestrutura de agua esgoto'),
  saneamento: grupo('saneamento', 'saneamento basico', 'agua e esgoto', 'infraestrutura de saneamento'),
  combustivel: GRUPO_COMBUSTIVEL,
  combustiveis: GRUPO_COMBUSTIVEL,
  gasolina: GRUPO_COMBUSTIVEL,
  diesel: GRUPO_COMBUSTIVEL,

  festa: grupo('festa', 'festas', 'festivais', 'festivais e', 'oficinas de recreacao festivais'),
  festas: grupo('festa', 'festas', 'festivais'),
  show: grupo('show', 'shows', 'show artistico', 'shows artisticos'),
  shows: grupo('show', 'shows', 'show artistico'),
  carnaval: grupo('carnaval', 'carnavalesco'),
  natal: grupo('natal', 'natalino', 'natalina', 'natalinas', 'atracoes natalinas'),
  evento: grupo('evento', 'eventos', 'eventos culturais', 'organizacao de eventos'),
  eventos: grupo('evento', 'eventos', 'eventos culturais', 'organizacao de eventos'),
  esporte: grupo('esporte', 'esportes', 'esportiv', 'desporto', 'desportivo', 'atividades esportivas'),
  esportes: grupo('esporte', 'esportes', 'esportiv', 'desporto', 'desportivo', 'atividades esportivas'),
  parque: grupo('parque', 'parques', 'parques ecologicos', 'pracas e parques'),
  parques: grupo('parque', 'parques', 'parques ecologicos', 'pracas e parques'),
  praca: grupo('praca', 'pracas', 'pracas e parques', 'manutencao de pracas'),
  pracas: grupo('praca', 'pracas', 'pracas e parques', 'manutencao de pracas'),

  internet: grupo('internet', 'internet wi fi', 'internet sem fio'),
  informatica: GRUPO_INFORMATICA,
  computador: grupo('computador', 'computadores'),
  computadores: grupo('computador', 'computadores'),
  software: grupo('software', 'softwares', 'licenciamento de uso'),
  aluguel: GRUPO_ALUGUEL,
  imovel: grupo('imovel', 'imoveis', 'locacao de imovel', 'bem imovel'),
  imoveis: grupo('imovel', 'imoveis', 'locacao de imovel', 'bem imovel'),
  publicidade: GRUPO_PUBLICIDADE,
  propaganda: GRUPO_PUBLICIDADE,
  comunicacao: grupo('comunicacao social', 'comunicacao', 'relacoes institucionais'),
  aposentadoria: GRUPO_APOSENTADORIA,
  aposentadorias: GRUPO_APOSENTADORIA,
  pensao: GRUPO_PENSAO,
  pensoes: GRUPO_PENSAO,
  previdencia: grupo('previdencia', 'previdenci', 'regime proprio', 'iprev'),
};

const FRASES = [
  ['folha salarial', GRUPO_FOLHA],
  ['folhas salariais', GRUPO_FOLHA],
  ['folha de pagamento', GRUPO_FOLHA],
  ['posto de saude', GRUPO_POSTO],
  ['postos de saude', GRUPO_POSTO],
  ['pronto socorro', GRUPO_URGENCIA],
  ['pronto atendimento', GRUPO_URGENCIA],
  ['material escolar', grupo('materiais educativos', 'material escolar', 'uniforme escolar', 'materiais educativos artisticos')],
  ['transporte escolar', grupo('transporte escolar', 'transporte de alunos', 'manutencao do transporte de alunos')],
  ['transporte publico', GRUPO_ONIBUS],
  ['tapa buraco', GRUPO_VIA],
  ['tapa-buraco', GRUPO_VIA],
  ['guarda municipal', GRUPO_GUARDA],
  ['cesta basica', GRUPO_CESTA],
  ['assistencia social', GRUPO_ASSISTENCIA],
  ['iluminacao publica', GRUPO_LUZ],
  ['energia eletrica', GRUPO_LUZ],
];

const PREFIXOS = new Set([
  'farmac', 'paviment', 'medicament', 'odontolog', 'esportiv', 'previdenci', 'vacin',
]);
/** Palavras cujo prefixo puxa outro sentido (natalia, ponteira, tomógrafo). */
const SEM_PREFIXO = new Set([
  'natal', 'ponte', 'pontes', 'computador', 'computadores', 'pensao', 'guarda',
  'show', 'shows', 'luz', 'upa', 'ubs',
]);
const PAPEL = /folha(s)? dupla|papel higien|toalha de papel|pacote com \d+ folhas?/;

const INDICES = new WeakMap();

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

function tokensDe(texto) {
  return String(texto || '').split(/[^a-z0-9]+/).filter(Boolean);
}

function frasesDoDicionario() {
  const frases = new Set();
  const junta = (termo) => {
    const t = norm(termo);
    if (t.includes(' ') || PREFIXOS.has(t) || /^\d+$/.test(t)) frases.add(t);
  };
  FRASES.forEach(([frase, grupo]) => {
    junta(frase);
    grupo.forEach(junta);
  });
  Object.values(SINONIMOS).forEach((grupo) => grupo.forEach(junta));
  GRUPO_FOLHA.forEach(junta);
  return [...frases];
}

const FRASES_INDICE = frasesDoDicionario();

function montarIndice(lista) {
  const freq = new Map();
  const porTam = new Map();
  const postings = new Map();
  const fraseIds = new Map();
  const folhaIdx = [];
  FRASES_INDICE.forEach((frase) => fraseIds.set(frase, []));
  lista.forEach((p, i) => {
    p._t = textoBusca(p);
    p._toks = tokensDe(p._t);
    p._tokset = new Set(p._toks);
    if (p.bucket === 'folha' || p.bucket === 'iprev') folhaIdx.push(i);
    for (let f = 0; f < FRASES_INDICE.length; f++) {
      const frase = FRASES_INDICE[f];
      if (p._t.includes(frase)) fraseIds.get(frase).push(i);
    }
    const vistos = p._tokset;
    vistos.forEach((tok) => {
      freq.set(tok, (freq.get(tok) || 0) + 1);
      if (!postings.has(tok)) postings.set(tok, []);
      postings.get(tok).push(i);
    });
  });
  const tokens = [...freq.keys()];
  const prefixos = new Map();
  tokens.forEach((tok) => {
    const n = tok.length;
    if (!porTam.has(n)) porTam.set(n, []);
    porTam.get(n).push(tok);
  });
  return {
    lista,
    tokens,
    freq,
    porTam,
    postings,
    fraseIds,
    folhaIdx,
    cacheTermo: new Map(),
    cachePrefixo: new Map(),
    tem(tok) { return freq.has(tok); },
    ehPrefixo(tok) {
      if (!tok || tok.length < 4) return false;
      if (prefixos.has(tok)) return prefixos.get(tok);
      let ok = false;
      for (let i = 0; i < tokens.length; i++) {
        if (tokens[i].startsWith(tok)) { ok = true; break; }
      }
      prefixos.set(tok, ok);
      return ok;
    },
  };
}

export function indexar(lista) {
  INDICES.set(lista, montarIndice(lista));
  return lista;
}

function indiceDaLista(lista) {
  if (!lista) return null;
  if (INDICES.has(lista)) return INDICES.get(lista);
  if (lista.length && lista[0] && lista[0]._t) {
    INDICES.set(lista, montarIndice(lista));
    return INDICES.get(lista);
  }
  return null;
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

/** Damerau-Levenshtein: troca de letras vizinhas custa 1. */
export function damerau(a, b) {
  const s = String(a || '');
  const t = String(b || '');
  const al = s.length;
  const bl = t.length;
  if (s === t) return 0;
  if (!al) return bl;
  if (!bl) return al;
  if (Math.abs(al - bl) > 2) return 99;
  const dp = Array.from({ length: al + 1 }, () => new Array(bl + 1).fill(0));
  for (let i = 0; i <= al; i++) dp[i][0] = i;
  for (let j = 0; j <= bl; j++) dp[0][j] = j;
  for (let i = 1; i <= al; i++) {
    for (let j = 1; j <= bl; j++) {
      const custo = s[i - 1] === t[j - 1] ? 0 : 1;
      dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + custo);
      if (i > 1 && j > 1 && s[i - 1] === t[j - 2] && s[i - 2] === t[j - 1]) {
        dp[i][j] = Math.min(dp[i][j], dp[i - 2][j - 2] + 1);
      }
    }
  }
  return dp[al][bl];
}

function limiarFuzzy(tok) {
  if (!tok || tok.length < 5 || /^\d+$/.test(tok)) return 0;
  if (tok.length <= 7) return 1;
  return 2;
}

function chavesSinonimo() {
  const chaves = new Set(Object.keys(SINONIMOS));
  FRASES.forEach(([frase]) => {
    chaves.add(frase);
    tokensDe(frase).forEach((w) => { if (w.length >= 5) chaves.add(w); });
  });
  Object.values(SINONIMOS).forEach((grupo) => {
    grupo.forEach((termo) => {
      tokensDe(norm(termo)).forEach((w) => { if (w.length >= 5) chaves.add(w); });
    });
  });
  return [...chaves];
}

const CHAVES_FUZZY = chavesSinonimo();

function melhorFuzzy(tok, candidatos, lim, freq) {
  let melhor = null;
  let distMelhor = lim + 1;
  let freqMelhor = -1;
  for (let i = 0; i < candidatos.length; i++) {
    const cand = candidatos[i];
    if (!cand || Math.abs(cand.length - tok.length) > lim) continue;
    if (cand[0] !== tok[0] && Math.abs(cand.length - tok.length) === 0) continue;
    const d = damerau(tok, cand);
    if (d <= 0 || d > lim) continue;
    const f = freq ? (freq.get(cand) || 0) : (SINONIMOS[cand] ? 1000 : 1);
    if (d < distMelhor || (d === distMelhor && f > freqMelhor)) {
      melhor = cand;
      distMelhor = d;
      freqMelhor = f;
    }
  }
  return melhor;
}

function chaveSinonimo(tok) {
  if (SINONIMOS[tok]) return tok;
  const s = singular(tok);
  if (SINONIMOS[s]) return s;
  return '';
}

function corrigirToken(tok, indice) {
  const direto = chaveSinonimo(tok);
  if (direto) return { token: tok, chave: direto, aprox: null };
  if (indice && (indice.tem(tok) || indice.tem(singular(tok)) || indice.ehPrefixo(tok) || indice.ehPrefixo(singular(tok)))) {
    return { token: tok, chave: '', aprox: null };
  }
  const lim = limiarFuzzy(tok);
  if (!lim) return { token: tok, chave: '', aprox: null };
  const syn = melhorFuzzy(tok, CHAVES_FUZZY, lim, null);
  if (syn) {
    const chave = chaveSinonimo(syn) || (SINONIMOS[syn] ? syn : '');
    return { token: syn, chave, aprox: { de: tok, para: syn } };
  }
  if (indice) {
    const vizinhos = [];
    for (let n = tok.length - lim; n <= tok.length + lim; n++) {
      const fatia = indice.porTam.get(n);
      if (fatia) vizinhos.push(...fatia);
    }
    const voc = melhorFuzzy(tok, vizinhos, lim, indice.freq);
    if (voc) {
      const chave = chaveSinonimo(voc);
      return { token: voc, chave, aprox: { de: tok, para: voc } };
    }
  }
  return { token: tok, chave: '', aprox: null };
}

function expandirTermo(token, chave) {
  const formas = new Set([token, singular(token)]);
  const grupoExp = [];
  const origem = chave || chaveSinonimo(token);
  if (origem && SINONIMOS[origem]) {
    for (const s of SINONIMOS[origem]) grupoExp.push(norm(s));
  } else {
    for (const f of formas) {
      if (SINONIMOS[f]) {
        for (const s of SINONIMOS[f]) grupoExp.push(norm(s));
      }
    }
  }
  if (grupoExp.length) return [...new Set(grupoExp)];
  return [...formas];
}

function ehGrupoFolha(grupo) {
  return grupo.length === GRUPO_FOLHA.length && GRUPO_FOLHA.every((t) => grupo.includes(t));
}

function resolverConsulta(consulta, indice) {
  let resto = ' ' + norm(consulta) + ' ';
  const grupos = [];
  const aproximacoes = [];
  const sinonimos = [];
  const frases = [...FRASES].sort((a, b) => b[0].length - a[0].length);
  for (const [frase, expansao] of frases) {
    const alvo = ' ' + frase + ' ';
    if (resto.includes(alvo)) {
      grupos.push([...expansao].map(norm));
      sinonimos.push(frase);
      resto = resto.split(alvo).join(' ');
    }
  }
  for (const tok of tokensBrutos(resto)) {
    if (STOP.has(tok) || tok.length < 2) continue;
    const corr = corrigirToken(tok, indice);
    if (corr.aprox) aproximacoes.push(corr.aprox);
    const grupo = expandirTermo(corr.token, corr.chave);
    if (corr.chave || chaveSinonimo(corr.token)) {
      sinonimos.push(corr.aprox ? corr.aprox.para : tok);
    }
    grupos.push(grupo);
  }
  return { grupos, aproximacoes, sinonimos: [...new Set(sinonimos)] };
}

/** Cada item é um grupo OU; todos os grupos precisam bater (E). */
export function gruposDaConsulta(consulta, indice) {
  return resolverConsulta(consulta, indice || null).grupos;
}

function tokensDoTexto(texto, pagamento) {
  if (pagamento && pagamento._toks) return pagamento._toks;
  return tokensDe(texto);
}

function contemPalavra(texto, termo, pagamento) {
  if (pagamento && pagamento._tokset) return pagamento._tokset.has(termo);
  const toks = tokensDoTexto(texto, pagamento);
  for (let i = 0; i < toks.length; i++) {
    if (toks[i] === termo) return true;
  }
  return false;
}

function contemPrefixo(texto, termo, pagamento) {
  const toks = tokensDoTexto(texto, pagamento);
  for (let i = 0; i < toks.length; i++) {
    if (toks[i].startsWith(termo)) return true;
  }
  return false;
}

function contemTermo(texto, termo, pagamento) {
  if (!termo) return false;
  if (termo.includes(' ') || PREFIXOS.has(termo)) {
    return (texto || '').includes(termo);
  }
  if (/^\d+$/.test(termo)) return (texto || '').includes(termo);
  if (termo.length <= 3 || SEM_PREFIXO.has(termo)) {
    const formas = [termo, termo + 's', termo + 'es', singular(termo)];
    for (let i = 0; i < formas.length; i++) {
      if (contemPalavra(texto, formas[i], pagamento)) return true;
    }
    return false;
  }
  if (termo.length >= 4) {
    if (contemPrefixo(texto, termo, pagamento)) return true;
    const sing = singular(termo);
    if (sing !== termo && sing.length >= 4 && contemPrefixo(texto, sing, pagamento)) return true;
    return false;
  }
  return (texto || '').includes(termo);
}

function casaFolhaSolta(texto, pagamento) {
  const t = texto || '';
  if (t.includes('folha de pagamento') || t.includes('folha salarial')) return true;
  if (!contemPalavra(t, 'folha', pagamento) && !contemPalavra(t, 'folhas', pagamento)) return false;
  return !PAPEL.test(t);
}

function casaGrupos(textoNorm, grupos, pagamento) {
  if (!grupos.length) return false;
  const t = textoNorm || '';
  return grupos.every((grupo) => {
    if (grupo.length === 1 && (grupo[0] === 'folha' || grupo[0] === 'folhas')) {
      return casaFolhaSolta(t, pagamento);
    }
    return grupo.some((termo) => contemTermo(t, termo, pagamento));
  });
}

export function casaConsulta(textoNorm, consulta, indice) {
  return casaGrupos(textoNorm, gruposDaConsulta(consulta, indice));
}

function casaPagamentoGrupos(p, grupos) {
  if (grupos.some(ehGrupoFolha) && (p.bucket === 'folha' || p.bucket === 'iprev')) {
    const outros = grupos.filter((g) => !ehGrupoFolha(g));
    if (!outros.length) return true;
    return outros.every((grupo) => grupo.some((termo) => contemTermo(p._t || '', termo, p)));
  }
  if (grupos.length === 1 && grupos[0].length <= 2 && grupos[0].some((x) => x === 'folha' || x === 'folhas')) {
    if (p.bucket === 'folha' || p.bucket === 'iprev') return true;
  }
  return casaGrupos(p._t, grupos, p);
}

export function casaPagamento(p, consulta, indice) {
  return casaPagamentoGrupos(p, gruposDaConsulta(consulta, indice));
}

export function casaPadrao(textoNorm, padrao) {
  try {
    return new RegExp(padrao).test(textoNorm || '');
  } catch (e) {
    return casaConsulta(textoNorm, padrao);
  }
}

function qualidade(p, grupos) {
  const t = p._t || '';
  let pontos = 0;
  grupos.forEach((grupo) => {
    const exato = grupo.some((termo) => {
      if (!termo) return false;
      if (termo.includes(' ')) return t.includes(termo);
      return contemPalavra(t, termo, p) || contemPalavra(t, termo + 's', p);
    });
    pontos += exato ? 2 : 1;
  });
  return pontos;
}

function ordenarResultados(escolhidos, grupos) {
  if (escolhidos.length > 2500) {
    return escolhidos.sort((a, b) => b.bruto - a.bruto);
  }
  return escolhidos.sort((a, b) => {
    const qa = qualidade(a, grupos);
    const qb = qualidade(b, grupos);
    if (qa !== qb) return qb - qa;
    return b.bruto - a.bruto;
  });
}

function juntarPostings(indice, tok, dest) {
  const post = indice.postings.get(tok);
  if (!post) return;
  for (let i = 0; i < post.length; i++) dest.add(post[i]);
}

function idsDoTermo(indice, lista, termo) {
  if (!termo) return new Set();
  if (indice.cacheTermo.has(termo)) return indice.cacheTermo.get(termo);
  const ids = new Set();
  if (termo.includes(' ') || PREFIXOS.has(termo) || /^\d+$/.test(termo)) {
    const pre = indice.fraseIds && indice.fraseIds.get(termo);
    if (pre) {
      for (let i = 0; i < pre.length; i++) ids.add(pre[i]);
    } else {
      for (let i = 0; i < lista.length; i++) {
        if ((lista[i]._t || '').includes(termo)) ids.add(i);
      }
    }
    indice.cacheTermo.set(termo, ids);
    return ids;
  }
  if (termo.length <= 3 || SEM_PREFIXO.has(termo)) {
    const formas = new Set([termo, termo + 's', termo + 'es', singular(termo)]);
    formas.forEach((f) => juntarPostings(indice, f, ids));
    indice.cacheTermo.set(termo, ids);
    return ids;
  }
  const prefs = [termo];
  const sing = singular(termo);
  if (sing !== termo && sing.length >= 4) prefs.push(sing);
  for (let p = 0; p < prefs.length; p++) {
    const pref = prefs[p];
    let expansao = indice.cachePrefixo.get(pref);
    if (!expansao) {
      expansao = [];
      for (let i = 0; i < indice.tokens.length; i++) {
        if (indice.tokens[i].startsWith(pref)) expansao.push(indice.tokens[i]);
      }
      indice.cachePrefixo.set(pref, expansao);
    }
    for (let i = 0; i < expansao.length; i++) juntarPostings(indice, expansao[i], ids);
  }
  indice.cacheTermo.set(termo, ids);
  return ids;
}

function idsDoGrupo(indice, lista, grupo) {
  const chaveGrupo = '__g__' + grupo.join('\0');
  if (indice.cacheTermo.has(chaveGrupo)) return indice.cacheTermo.get(chaveGrupo);
  if (grupo.length === 1 && (grupo[0] === 'folha' || grupo[0] === 'folhas')) {
    if (indice.cacheTermo.has('__folha_solta__')) return indice.cacheTermo.get('__folha_solta__');
    const ids = new Set();
    for (let i = 0; i < lista.length; i++) {
      if (casaFolhaSolta(lista[i]._t, lista[i])) ids.add(i);
    }
    indice.cacheTermo.set('__folha_solta__', ids);
    indice.cacheTermo.set(chaveGrupo, ids);
    return ids;
  }
  const ids = new Set();
  const frases = [];
  for (let g = 0; g < grupo.length; g++) {
    const termo = grupo[g];
    if (!termo) continue;
    if (termo.includes(' ') || PREFIXOS.has(termo) || /^\d+$/.test(termo)) frases.push(termo);
    else idsDoTermo(indice, lista, termo).forEach((i) => ids.add(i));
  }
  for (let f = 0; f < frases.length; f++) {
    idsDoTermo(indice, lista, frases[f]).forEach((i) => ids.add(i));
  }
  indice.cacheTermo.set(chaveGrupo, ids);
  return ids;
}

function idsDaConsulta(indice, lista, grupos) {
  if (!grupos.length) return new Set();
  if (grupos.some(ehGrupoFolha)) {
    const folhaTxt = idsDoGrupo(indice, lista, GRUPO_FOLHA);
    const outros = grupos.filter((g) => !ehGrupoFolha(g));
    let outrosIds = null;
    if (outros.length) {
      outrosIds = idsDaConsulta(indice, lista, outros);
    }
    const ids = new Set();
    const folhaIdx = indice.folhaIdx || [];
    for (let i = 0; i < folhaIdx.length; i++) {
      const id = folhaIdx[i];
      if (!outrosIds || outrosIds.has(id)) ids.add(id);
    }
    folhaTxt.forEach((id) => {
      if (!outrosIds || outrosIds.has(id)) ids.add(id);
    });
    return ids;
  }
  let acc = null;
  for (let g = 0; g < grupos.length; g++) {
    const ids = idsDoGrupo(indice, lista, grupos[g]);
    if (!acc) acc = ids;
    else {
      const prox = new Set();
      acc.forEach((i) => { if (ids.has(i)) prox.add(i); });
      acc = prox;
    }
    if (!acc.size) break;
  }
  return acc || new Set();
}

function cabeNoTipo(p, tipo) {
  if (tipo === 'empresas') return p.bucket === 'fornecedor';
  if (tipo === 'folha') return p.bucket === 'folha' || p.bucket === 'iprev';
  return p.bucket !== 'extra';
}

export function buscarLista(lista, { consulta, padrao, tipo } = {}) {
  const tipoOk = tipo || 'todos';
  if (padrao) {
    return filtrarTipo(lista, tipoOk)
      .filter((p) => casaPadrao(p._t, padrao))
      .sort((a, b) => b.bruto - a.bruto);
  }
  if (!lista[0] || !lista[0]._t) indexar(lista);
  const indice = indiceDaLista(lista);
  const { grupos } = resolverConsulta(consulta, indice);
  let escolhidos;
  if (indice && indice.lista === lista) {
    const ids = idsDaConsulta(indice, lista, grupos);
    escolhidos = [];
    ids.forEach((i) => {
      const p = lista[i];
      if (cabeNoTipo(p, tipoOk)) escolhidos.push(p);
    });
  } else {
    escolhidos = filtrarTipo(lista, tipoOk).filter((p) => casaPagamentoGrupos(p, grupos));
  }
  return ordenarResultados(escolhidos, grupos);
}

export function avisoDaBusca(lista, consulta) {
  const indice = indiceDaLista(lista);
  const { aproximacoes, sinonimos } = resolverConsulta(consulta, indice);
  const linhas = [];
  aproximacoes.forEach((a) => {
    linhas.push('Mostrando resultados para “' + a.para + '” (aproximação de “' + a.de + '”).');
  });
  sinonimos.forEach((s) => {
    linhas.push('Inclui termos do orçamento ligados a “' + s + '”.');
  });
  return linhas.join(' ');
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
