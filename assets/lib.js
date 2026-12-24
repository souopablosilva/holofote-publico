
import {
  anoDaPagina,
  comAno as comAnoUrl,
  hrefDoAno,
  lerAnoDaBusca,
  resolverAnoVista,
} from './estado-url.js';

const cache = {};
const POR_ANO = new Set(['pag', 'base', 'emp', 'alertas', 'assumidos']);
export const SCHEMA_PAG = 1;
export let exercicioAtual = '';
export let anoVista = '';
export const load = (n) => {
  const chave = (anoVista && anoVista !== exercicioAtual && POR_ANO.has(n)) ? 'anos/' + anoVista + '/' + n : n;
  return cache[chave] ??= fetch('data/' + chave + '.json', { cache: 'no-cache' }).then(r => r.json());
};
export function comAno(href) {
  return comAnoUrl(href, anoVista, exercicioAtual, document.baseURI);
}
export { anoDaPagina, lerAnoDaBusca };
export let anoFiscal = '';
export let municipio = null;
export function definirMunicipio(m) { municipio = m; }
const nf0 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
// valores em centavos
export const brl = (c) => 'R$ ' + nf2.format(c / 100);
export const int = (n) => nf0.format(n);
export const pct = (x, d = 1) => (d ? nf1 : nf0).format(x * 100) + '%';
export function brlShort(c) {
  const v = c / 100, a = Math.abs(v);
  const nb = '\u00a0';
  if (a >= 1e9) return 'R$ ' + nf2.format(v / 1e9) + nb + 'bi';
  if (a >= 1e6) return 'R$ ' + nf1.format(v / 1e6) + nb + 'mi';
  if (a >= 1e4) return 'R$ ' + nf1.format(v / 1e3) + nb + 'mil';
  return 'R$ ' + nf0.format(v);
}
export function brlExtenso(c){ const v=c/100,a=Math.abs(v); if(a>=1e9) return 'R$ '+nf2.format(v/1e9)+' bilhões'; if(a>=1e6) return 'R$ '+nf1.format(v/1e6)+' milhões'; if(a>=1e3) return 'R$ '+nf1.format(v/1e3)+' mil'; return 'R$ '+nf2.format(v); }
export const brlInt = (c) => 'R$ ' + nf0.format(Math.round(c / 100));
export const MESES = ['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'];
export const MESES_LONGO = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
export const dataBR = (d) => { const s = String(d); const ano = s.slice(0,4); return +s.slice(6) + ' de ' + MESES_LONGO[+s.slice(4,6)-1] + (ano!==String(anoFiscal)?' de '+ano:''); };
export const dataCurta = (d) => { const s = String(d); return s.slice(6) + '/' + s.slice(4,6); };
export const COR = {
  educacao:'#2B4C7E', saude:'#B86E2A', administracao:'#565A63', urbanismo:'#C9A35C', transporte:'#7A3B4E',
  'encargos-especiais':'#7D6BA8', 'seguranca-publica':'#3E6E8E', 'assistencia-social':'#A35D86', 'previdencia-social':'#8A6240',
  'desporto-e-lazer':'#A8A194', 'gestao-ambiental':'#3B3F47', cultura:'#D08C6A', 'essencial-a-justica':'#6E7A99', habitacao:'#8C7048',
  'comercio-e-servicos':'#A8998A', saneamento:'#45556B', 'direitos-da-cidadania':'#C48AA3', trabalho:'#6B5A3E', 'ciencia-e-tecnologia':'#4A4E78', comunicacoes:'#9C7F9E'
};
// cor de texto legível sobre um fundo (branco ou grafite)
const lum = (h) => { h = h.replace('#',''); if (h.length===3) h = h.split('').map(c=>c+c).join(''); const c=[0,2,4].map(i=>parseInt(h.slice(i,i+2),16)/255).map(x=>x<=0.03928?x/12.92:((x+0.055)/1.055)**2.4); return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]; };
const rgbHex = (s) => s.startsWith('#') ? s : '#' + s.match(/\d+/g).slice(0,3).map(n=>(+n).toString(16).padStart(2,'0')).join('');
export const textoSobre = (fundo) => { const l = lum(rgbHex(fundo)); return (1.05/(l+0.05)) >= ((l+0.05)/0.066) ? '#FFFFFF' : '#1D2025'; };
export const corArea = (s) => COR[s] || '#8E8A82';
export const DESC = {
  educacao:'Creches, escolas, merenda e transporte escolar.', saude:'Hospital, postos, remédios e exames.',
  administracao:'O funcionamento da prefeitura: pessoal, tecnologia, contas de luz e água.', urbanismo:'Obras, ruas, praças, limpeza e iluminação.',
  transporte:'Ônibus e mobilidade.', 'encargos-especiais':'Dívidas e precatórios (condenações na Justiça).', 'seguranca-publica':'Guarda civil e defesa civil.',
  'assistencia-social':'Proteção social e atendimento a quem precisa.', 'previdencia-social':'Aposentadorias e pensões de servidores.',
  'desporto-e-lazer':'Esporte e lazer.', 'gestao-ambiental':'Meio ambiente.', cultura:'Cultura, turismo e eventos.', 'essencial-a-justica':'Procuradoria do município.',
  habitacao:'Programas de moradia.', 'comercio-e-servicos':'Comércio, turismo e desenvolvimento.', saneamento:'Saneamento básico.', 'direitos-da-cidadania':'Direitos e cidadania.',
  trabalho:'Trabalho e emprego.', 'ciencia-e-tecnologia':'Ciência e tecnologia.', comunicacoes:'Comunicações.'
};
export const TIPO = { fornecedor:['Empresas e serviços','var(--empresas)','#A8703A'], folha:['Salários dos servidores','var(--folha)','#34445A'], iprev:['Previdência municipal','var(--iprev)','#7D6BA8'], extra:['Fora do orçamento','var(--extra)','#B5AFA4'] };
export const BUCKETS = ['fornecedor','folha','iprev','extra'];
export const FAMILIAS = ['pregao_eletronico','pregao_presencial','concorrencia','dispensa','inexigibilidade','nao_se_aplica','nao_informada'];
export const FAM = {
  pregao_eletronico:{nome:'Pregão eletrônico', disputa:true, txt:'Houve disputa: empresas deram lances e venceu o menor preço.'},
  pregao_presencial:{nome:'Pregão presencial', disputa:true, txt:'Houve disputa presencial entre empresas, com lances de preço.'},
  concorrencia:{nome:'Concorrência', disputa:true, txt:'Licitação aberta, usada em contratos maiores e obras.'},
  dispensa:{nome:'Dispensa de licitação', disputa:false, txt:'Contratação direta, sem disputa. A lei permite em casos como valor baixo ou emergência.'},
  inexigibilidade:{nome:'Inexigibilidade', disputa:false, txt:'Contratação direta porque não havia como competir, como fornecedor único ou artista.'},
  nao_se_aplica:{nome:'Não se aplica', disputa:null, txt:'Pagamentos que não passam por licitação, como salários, impostos, contas e dívidas.'},
  nao_informada:{nome:'Não informada', disputa:null, txt:'O portal da prefeitura não informou a forma de contratação.'}
};

export const FAM_GLOSS = {
  pregao_eletronico: 'pregao-eletronico',
  pregao_presencial: 'pregao-presencial',
  concorrencia: 'concorrencia',
  dispensa: 'dispensa',
  inexigibilidade: 'inexigibilidade',
};

export const GLOSSARIO_GRUPOS = [
  { id: 'fontes', rotulo: 'Onde os dados estão' },
  { id: 'contratacao', rotulo: 'Como a prefeitura contrata' },
  { id: 'valores', rotulo: 'Como ler os valores' },
];

export const GLOSSARIO = [
  {
    id: 'pncp',
    termo: 'PNCP — Portal Nacional de Contratações Públicas',
    sigla: 'PNCP',
    grupo: 'fontes',
    curto: 'Portal oficial do governo federal onde prefeituras e órgãos públicos publicam editais, contratos e dispensas de licitação.',
    detalhe: 'Criado pela Nova Lei de Licitações (Lei 14.133/2021), reúne os documentos das compras públicas em um único endereço. Processos mais antigos ou feitos por regras anteriores podem aparecer só no Diário Oficial do município.',
  },
  {
    id: 'tce',
    termo: 'TCE-SP — Tribunal de Contas do Estado de São Paulo',
    sigla: 'TCE-SP',
    grupo: 'fontes',
    curto: 'Órgão estadual que fiscaliza os gastos das prefeituras paulistas e publica os pagamentos de cada município.',
    detalhe: 'Usamos os dados abertos do Tribunal para comparar quanto a prefeitura pagou por um serviço ou produto com o que cidades vizinhas da região pagaram por algo parecido.',
  },
  {
    id: 'diario-oficial',
    termo: 'Diário Oficial',
    sigla: '',
    grupo: 'fontes',
    curto: 'Publicação oficial onde a prefeitura registra atos, contratos, dispensas e extratos para que tenham validade legal.',
    detalhe: 'Quando um processo não está no portal nacional (PNCP), o resumo ou a justificativa da contratação costuma sair no Diário Oficial do município ou do Estado.',
  },
  {
    id: 'lai',
    termo: 'Lei de Acesso à Informação (LAI)',
    sigla: 'LAI',
    grupo: 'fontes',
    curto: 'Lei federal que garante a qualquer cidadão o direito de pedir documentos, contratos e justificativas à prefeitura, sem precisar explicar o motivo.',
    detalhe: 'A Lei 12.527/2011 obriga o órgão público a responder em até 20 dias (prorrogáveis por mais 10). Com o número do processo, você pode pedir a cópia completa da justificativa e do contrato.',
  },
  {
    id: 'licitacao',
    termo: 'Licitação',
    sigla: '',
    grupo: 'contratacao',
    curto: 'Processo público em que a prefeitura abre disputa entre empresas para comprar produtos ou contratar serviços pelo melhor preço e condição.',
    detalhe: 'É a regra geral para compras públicas. A prefeitura publica um edital com o que precisa e as empresas interessadas apresentam propostas. Pregão e concorrência são modalidades de licitação.',
  },
  {
    id: 'pregao-eletronico',
    termo: FAM.pregao_eletronico.nome,
    sigla: '',
    grupo: 'contratacao',
    curto: FAM.pregao_eletronico.txt,
    detalhe: 'É a modalidade mais comum para bens e serviços comuns. A disputa acontece pela internet, o que amplia a concorrência entre fornecedores de várias cidades e ajuda a reduzir o preço.',
  },
  {
    id: 'pregao-presencial',
    termo: FAM.pregao_presencial.nome,
    sigla: '',
    grupo: 'contratacao',
    curto: FAM.pregao_presencial.txt,
    detalhe: 'Funciona como o pregão eletrônico, mas exige que os representantes das empresas compareçam pessoalmente à sessão. Hoje a lei dá preferência ao formato eletrônico.',
  },
  {
    id: 'concorrencia',
    termo: FAM.concorrencia.nome,
    sigla: '',
    grupo: 'contratacao',
    curto: FAM.concorrencia.txt,
    detalhe: 'Modalidade usada para obras, serviços de engenharia e contratos mais complexos. Permite avaliar preço, técnica ou ambos, seguindo critérios publicados no edital.',
  },
  {
    id: 'dispensa',
    termo: FAM.dispensa.nome,
    sigla: '',
    grupo: 'contratacao',
    curto: FAM.dispensa.txt,
    detalhe: 'Mesmo sem licitação, a prefeitura precisa registrar o processo, justificar a escolha do fornecedor e mostrar que o preço está dentro do praticado no mercado.',
  },
  {
    id: 'inexigibilidade',
    termo: FAM.inexigibilidade.nome,
    sigla: '',
    grupo: 'contratacao',
    curto: FAM.inexigibilidade.txt,
    detalhe: 'Acontece quando só existe um fornecedor possível — por exemplo, patente exclusiva, software específico ou contratação de profissional artístico consagrado. Ainda assim exige justificativa e comprovação de preço.',
  },
  {
    id: 'emergencia',
    termo: 'Contratação de emergência',
    sigla: '',
    grupo: 'contratacao',
    curto: 'Compra feita sem licitação quando há risco de prejuízo imediato ou paralisação de um serviço essencial.',
    detalhe: 'É um tipo específico de dispensa de licitação. A lei exige que a contratação dure só o tempo necessário para resolver a urgência e que a prefeitura justifique por que não houve tempo de licitar.',
  },
  {
    id: 'objeto',
    termo: 'Objeto do contrato e processo',
    sigla: '',
    grupo: 'contratacao',
    curto: 'O objeto descreve o que a prefeitura está comprando; o processo é o número que identifica a pasta oficial daquela contratação.',
    detalhe: 'Com o número do processo você consegue localizar o contrato no portal nacional (PNCP), no Diário Oficial ou pedir a cópia completa pela Lei de Acesso à Informação.',
  },
  {
    id: 'pagamento-estorno',
    termo: 'Pagamento e estorno',
    sigla: '',
    grupo: 'valores',
    curto: 'Pagamento é o valor que saiu do caixa da prefeitura; estorno é o lançamento que corrige ou devolve parte desse valor.',
    detalhe: 'Os totais do portal consideram o valor efetivamente pago no ano. Um único contrato pode gerar vários pagamentos ao longo dos meses, conforme o serviço é entregue.',
  },
  {
    id: 'de-cada-100',
    termo: 'De cada R$ 100',
    sigla: '',
    grupo: 'valores',
    curto: 'Jeito simples de mostrar a fatia de um gasto dentro do total: equivale à porcentagem sobre o orçamento ou sobre o total pago a empresas.',
    detalhe: 'Se uma área recebe R$ 28 de cada R$ 100, significa que 28% de todo o dinheiro gasto pela prefeitura naquele ano foi para essa área.',
  },
  {
    id: 'no-holofote',
    termo: 'No holofote / Merece explicação',
    sigla: '',
    grupo: 'valores',
    curto: 'Indica um pagamento que chamou atenção nos dados e pede uma explicação da prefeitura — não significa irregularidade confirmada.',
    detalhe: 'Os sinais levam em conta afastamento do histórico, valor acima das cidades vizinhas, concentração sem licitação ou cruzamentos com bases públicas. Cada caso precisa ser checado no processo original.',
  },
  {
    id: 'duodecimo',
    termo: 'Duodécimo da Câmara',
    sigla: '',
    grupo: 'valores',
    curto: 'Parte do orçamento que a prefeitura repassa todo mês à Câmara Municipal para ela funcionar.',
    detalhe: 'A Constituição limita quanto a Câmara pode receber. O repasse aparece fora do orçamento da prefeitura e é uma transferência obrigatória.',
  },
  {
    id: 'deficit-atuarial',
    termo: 'Déficit atuarial da previdência',
    sigla: '',
    grupo: 'valores',
    curto: 'Quando o dinheiro guardado para aposentadorias e pensões dos servidores não cobre o que será pago no futuro, a prefeitura faz aportes para cobrir a diferença.',
    detalhe: 'O aporte para cobertura do déficit atuarial é uma obrigação do município com o regime próprio de previdência dos servidores.',
  },
  {
    id: 'fundeb',
    termo: 'Fundeb',
    sigla: 'Fundeb',
    grupo: 'fontes',
    curto: 'Fundo com dinheiro da União, dos estados e dos municípios que só pode ser usado na educação básica.',
    detalhe: 'Parte do Fundeb deve pagar os profissionais da educação. O dinheiro do Fundeb já está dentro do gasto da área de Educação.',
  },
  {
    id: 'cip',
    termo: 'CIP, iluminação pública',
    sigla: 'CIP',
    grupo: 'fontes',
    curto: 'Contribuição cobrada na conta de luz para pagar a iluminação pública.',
    detalhe: 'A CIP tem destino definido: custear a iluminação das ruas e praças.',
  },
  {
    id: 'royalties',
    termo: 'Royalties de petróleo e gás',
    sigla: '',
    grupo: 'fontes',
    curto: 'Parte do dinheiro da exploração de petróleo e gás que a União repassa a estados e municípios.',
    detalhe: 'A lei limita em que os royalties podem ser gastos.',
  },
];

export const GLOSSARIO_POR_ID = Object.fromEntries(GLOSSARIO.map(g => [g.id, g]));

export function termoGlossario(id, rotulo) {
  const item = GLOSSARIO_POR_ID[id];
  if (!item) return esc(rotulo || id || '');
  const texto = rotulo || item.sigla || item.termo;
  return '<button type="button" class="gloss-term" data-gloss="' + esc(item.id) + '" aria-expanded="false">' + esc(texto) + '</button>';
}

const MIUDAS_NOME = new Set(['de','da','do','das','dos','e','em','na','no','nas','nos','para','com','a','o','ao','aos','por']);
const SIGLAS_NOME = {
  ltda:'LTDA', 'ltda.':'LTDA', 's/a':'S/A', 's.a':'S.A.', 's.a.':'S.A.', sa:'S.A.',
  me:'ME', epp:'EPP', eireli:'EIRELI', mei:'MEI',
  cnpj:'CNPJ', cpf:'CPF', sp:'SP', rj:'RJ', mg:'MG',
  spe:'SPE', ong:'ONG', onu:'ONU', ue:'UE', eu:'EU',
  puc:'PUC', usp:'USP', unicamp:'UNICAMP', unesp:'UNESP', ufrj:'UFRJ', ufmg:'UFMG',
  ibge:'IBGE', inss:'INSS', fgts:'FGTS', pis:'PIS', cofins:'COFINS', icms:'ICMS', iss:'ISS',
  tce:'TCE', tcu:'TCU', stf:'STF', stj:'STJ', trf:'TRF', mpf:'MPF', mpe:'MPE',
  sus:'SUS', samu:'SAMU', cras:'CRAS', creas:'CREAS', iprev:'IPREV'
};
const ACENTOS_NOME = {
  consorcio:'Consórcio', consorcios:'Consórcios',
  saude:'Saúde',
  servicos:'Serviços', servico:'Serviço',
  construcao:'Construção', construcoes:'Construções',
  iluminacao:'Iluminação',
  producoes:'Produções', producao:'Produção',
  telecomunicacoes:'Telecomunicações',
  informatica:'Informática',
  comercio:'Comércio',
  farmaceuticos:'Farmacêuticos', farmaceutico:'Farmacêutico',
  quimicos:'Químicos', quimico:'Químico',
  reabilitacao:'Reabilitação',
  administracao:'Administração',
  proprios:'Próprios', proprio:'Próprio',
  solucoes:'Soluções', solucao:'Solução',
  comunicacoes:'Comunicações',
  nutricao:'Nutrição', clinica:'Clínica',
  cinematograficas:'Cinematográficas',
  temporarias:'Temporárias',
  representacoes:'Representações',
  lapis:'Lápis',
  estudios:'Estúdios',
  estudio:'Estúdio'
};
function semAcento(s){
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}
function palavraTitulo(parte, i, cidade){
  const bruto = String(parte || '');
  if (!bruto) return '';
  const baixo = bruto.toLowerCase();
  const chave = semAcento(bruto).replace(/[^a-z0-9./]/g, '');
  if (cidade) {
    const ck = semAcento(cidade);
    const bk = semAcento(bruto);
    if (bk === ck) return cidade;
    if (bk === ck + 's') return cidade + 's';
  }
  if (i && MIUDAS_NOME.has(baixo)) return baixo;
  if (SIGLAS_NOME[baixo] || SIGLAS_NOME[chave]) return SIGLAS_NOME[baixo] || SIGLAS_NOME[chave];
  if (ACENTOS_NOME[chave]) return ACENTOS_NOME[chave];
  // abreviações com ponto (Int., Reg.) viram title case — só a whitelist fica em caixa alta
  if (baixo.endsWith('.')) return baixo.charAt(0).toUpperCase() + baixo.slice(1);
  return baixo.charAt(0).toUpperCase() + baixo.slice(1);
}
/** Nome de exibição pt-BR. O dado bruto fica no JSON e no bloco fonte do gasto. */
export function titulo(s){
  const cidade = (municipio && municipio.nome) || '';
  const partes = String(s || '').trim().split(/\s+/).filter(Boolean);
  return partes.map((parte, i) => {
    if (parte.includes('&') || parte.includes('/')) {
      return parte.split(/([&/])/).map((pedaco, j) => {
        if (pedaco === '&' || pedaco === '/') return pedaco;
        return palavraTitulo(pedaco, i || j, cidade);
      }).join('');
    }
    return palavraTitulo(parte, i, cidade);
  }).join(' ');
}
export function frase(desc){ const d=(desc||'').split(' | ')[0].trim(); if(!d) return 'Pagamento sem descrição'; const t=d.toLowerCase(); return t.charAt(0).toUpperCase()+t.slice(1); }
/** Título curto do card: mapa de titulos_ia.json, senão descrição limpa (≤6 palavras no cliente). */
const _PREFIXOS_TITULO = [
  'contrato de rateio que tem por objeto a execucao de ',
  'contrato de rateio que tem por objeto a ',
  'contrato de rateio que tem por objeto o ',
  'contrato de rateio que tem por objeto ',
  'contrato de rateio que estabelecem o ',
  'contrato de rateio que estabelece o ',
  'contrato de rateio que estabelecem a ',
  'contrato de rateio que estabelece a ',
  'contrato de rateio que estabelecem ',
  'contrato de rateio que estabelece ',
  'contrato de rateio para ',
  'contrato de rateio ',
  'contratacao de empresa especializada para a realizacao da ',
  'contratacao de empresa especializada para a realizacao de ',
  'contratacao de empresa especializada em ',
  'contratacao de empresa especializada para ',
  'contratacao de empresa ou consorcio de empresas especializadas para ',
  'contratacao de empresa ou consorcio de empresas para ',
  'contratacao de empresa para prestacao de servicos de ',
  'contratacao de empresa para ',
  'pagamento referente a ',
  'despesa com ',
  'contratacao de ',
  'servico de ',
  'locacao de ',
];
const _MIUDAS_TITULO = new Set(['de','da','do','das','dos','e','em','para','com','a','o','na','no','medindo','incluindo','conforme','aproximadamente','minimo','mínimo']);
const _CAUDA_TITULO = new Set(['tamanho','tam','cond','classe','tipo','modelo','grau','x']);
function cortarTituloCurto(palavras){
  let curtas = palavras.slice(0, 6);
  while (curtas.length > 1) {
    const last = semAcento(curtas[curtas.length - 1]).replace(/[.,;\-]+$/g, '');
    const prev = curtas.length > 1
      ? semAcento(curtas[curtas.length - 2]).replace(/[.,;\-]+$/g, '')
      : '';
    if (_MIUDAS_TITULO.has(last) || _CAUDA_TITULO.has(last)) {
      curtas.pop();
      continue;
    }
    if (last.length === 1 && /[a-z]/i.test(last)) {
      if (/\d$/.test(prev)) break;
      curtas.pop();
      continue;
    }
    break;
  }
  return curtas;
}
/** Tira sufixo de data do título (ex. " – 02/09" ou " – 08/2026"); a meta já mostra a data. */
export function semDataNoTitulo(titulo){
  return String(titulo || '').replace(/\s*[–—-]\s*(?:\d{1,2}\/\d{1,2}(?:\/\d{2,4})?|\d{1,2}\/\d{4})\s*$/, '').trim();
}
const _SEPARADOR_ITENS = ' | ';
const _SUFIXO_ITENS = /\s*\(\+(\d+) itens?\)\s*$/;
const _ROTULOS_SEM_ITEM = new Set(['folha de pagamento']);
/** Itens citados na descrição, sem o sufixo "(+N itens)" e sem a rubrica de folha. Espelha pipeline/titulos.py. */
export function itensDaDesc(desc){
  return String(desc || '').split(_SEPARADOR_ITENS)
    .map(seg => seg.replace(_SUFIXO_ITENS, '').trim())
    .filter(seg => seg && !_ROTULOS_SEM_ITEM.has(semAcento(seg).replace(/^[\s.]+|[\s.]+$/g, '')));
}
/** Quantos itens o pagamento reúne: segmentos separados por " | " mais o "(+N itens)". */
export function nItensDaDesc(desc){
  const segmentos = itensDaDesc(desc);
  if (!segmentos.length) return 0;
  let extra = 0;
  for (const m of String(desc || '').matchAll(/\(\+(\d+) itens?\)/g)) extra += Number(m[1]);
  return segmentos.length + extra;
}
const _LIMITE_COLUNA_PORTAL = 120;
const _FIM_DE_FRASE = '.!?)';
const _FIM_ABERTO = ';,:-/(';
const _CONECTIVOS = new Set(['a','ao','aos','as','com','da','das','de','do','dos','e','em','na','nas','no','nos','o','os','ou','para','por','que','sem']);
export const AVISO_TRUNCADO = 'Texto publicado incompleto no portal da prefeitura (limite de ' + _LIMITE_COLUNA_PORTAL + ' caracteres por item).';
/** O portal grava no máximo 120 caracteres por item: True quando o item parece cortado ali. Espelha pipeline/descricao.py. */
export function itemTruncado(item){
  const texto = String(item || '').trim();
  const n = Array.from(texto).length;
  if (n < 115 || n > _LIMITE_COLUNA_PORTAL || texto.endsWith('...')) return false;
  const ultimo = texto.slice(-1);
  if (_FIM_DE_FRASE.includes(ultimo)) return false;
  if (n >= 118) return true;
  if (_FIM_ABERTO.includes(ultimo)) return true;
  const palavra = texto.match(/(\p{L}+)[^\p{L}\p{N}_]*$/u);
  return !!palavra && _CONECTIVOS.has(palavra[1].toLowerCase());
}
/** Texto do item cortado, terminado em "…". */
export function fecharComReticencias(item){
  return String(item || '').trim().replace(/[\s;,:\-/(]+$/, '') + '…';
}
/** Objeto do PNCP vem em CAIXA ALTA: vira frase comum e mantém o nome do município. Espelha objeto_legivel. */
export function objetoLegivel(texto){
  let t = String(texto || '').replace(/\s+/g, ' ').trim();
  const letras = Array.from(t).filter(c => c.toLowerCase() !== c.toUpperCase());
  if (letras.length && letras.filter(c => c === c.toUpperCase()).length / letras.length < 0.7) return t;
  t = t.toLowerCase();
  t = t.charAt(0).toUpperCase() + t.slice(1);
  t = t.replace(/([.!?]\s+)(\p{L})/gu, (_, a, b) => a + b.toUpperCase());
  return t.replace(/\b((?:munic[ií]pio|cidade|prefeitura)\s+d[eao]s?\s+)(\p{L}[^\s,.;:]*(?:\s+d[eao]s?\s+\p{L}[^\s,.;:]*)*)/gu,
    (_, pre, nome) => pre + nome.split(' ').map(p => ['de','da','do','das','dos'].includes(p) ? p : p.charAt(0).toUpperCase() + p.slice(1)).join(' '));
}
/** "· N itens" no fim do eyebrow do card quando o pagamento é um conjunto. */
export function olhoComItens(olho, desc){
  const n = nItensDaDesc(desc);
  return n > 1 ? olho + ' · ' + n + ' itens' : olho;
}
function palavrasDoItem(segmento){
  let bruto = segmento.replace(/^(lote|item)\s*\d+\s*[-:]\s*/i, '').trim();
  bruto = bruto.replace(/^(lote|item)\s*\d+\s*[-:]\s*/i, '').trim();
  bruto = bruto.split(/[:;,.(]/)[0];
  return bruto.split(/\s+/).filter(Boolean);
}
/** Título honesto de um conjunto sem objeto de licitação: prefixo comum + "e outros itens". Espelha titulo_conjunto. */
export function tituloConjunto(desc){
  const itens = itensDaDesc(desc).map(palavrasDoItem).filter(p => p.length);
  if (!itens.length) return 'Pagamento sem descrição';
  const limpa = (p) => semAcento(p).replace(/^[.,;\-]+|[.,;\-]+$/g, '');
  let comum = [];
  const menor = Math.min(...itens.map(i => i.length));
  for (let k = 0; k < menor; k++) {
    if (new Set(itens.map(i => limpa(i[k]))).size !== 1) break;
    comum.push(itens[0][k]);
  }
  comum = comum.slice(0, 3);
  if (!comum.length) comum = cortarTituloCurto(itens[0].slice(0, 3));
  const fecho = _MIUDAS_TITULO.has(semAcento(comum[comum.length - 1])) ? ' vários itens' : ' e outros itens';
  const t = comum.join(' ').replace(/[.,;]+$/g, '') + fecho;
  return t.charAt(0).toUpperCase() + t.slice(1).toLowerCase();
}
export function tituloIa(mapa, iaOn, pid, desc){
  if (iaOn && mapa && mapa[String(pid)]) {
    const gravado = semDataNoTitulo(mapa[String(pid)]);
    if (gravado) return gravado;
  }
  // Mais de um item: o primeiro não fala pelo conjunto.
  if (nItensDaDesc(desc) > 1) return tituloConjunto(desc);
  let bruto = String(desc || '').split('|')[0].trim();
  bruto = bruto.replace(/^(lote|item)\s*\d+\s*[-:]\s*/i, '').replace(/^(lote|item)\s*\d+\s*[-:]\s*/i, '');
  let chave = semAcento(bruto);
  for (const prefixo of _PREFIXOS_TITULO) {
    if (chave.startsWith(prefixo)) {
      bruto = bruto.slice(prefixo.length).replace(/^[\s\-–—]+/, '');
      chave = semAcento(bruto);
      break;
    }
  }
  bruto = (bruto.split(/[:;,.]/)[0] || '').replace(/\s+/g, ' ').trim().replace(/^[.\s;,]+|[.\s;,]+$/g, '');
  if (!bruto) return 'Pagamento sem descrição';
  const palavras = bruto.split(/\s+/).filter(Boolean);
  const curtas = cortarTituloCurto(palavras);
  const t = semDataNoTitulo(curtas.join(' ').replace(/[.,;]+$/g, ''));
  return t.charAt(0).toUpperCase() + t.slice(1).toLowerCase();
}
export async function carregarTitulosIa(){
  try {
    const rt = await fetch('data/titulos_ia.json', { cache: 'no-cache' });
    if (rt.ok) {
      const doc = await rt.json();
      return {
        iaOn: doc.habilitada !== false, // padrão de titulosIa.habilitada em pipeline/regras.json
        mapa: doc.por_pagamento || doc,
      };
    }
  } catch (e) { /* fallback limpo */ }
  return { iaOn: true, mapa: {} };
}
const TIPOS_ELEMENTO = {
  '18': 'Bolsas', '30': 'Materiais', '32': 'Distribuição', '35': 'Consultoria',
  '40': 'Tecnologia', '51': 'Obras', '52': 'Equipamentos', '71': 'Dívida',
};
const TIPOS_TEXTO = [
  ['Eventos', ['show', 'apresenta', 'artist', 'decora', 'natal', 'palco', 'tenda', 'espetac', 'festival', 'atrac', 'sonoriz', 'ecad', 'infla', 'brinquedo', 'campeonato', 'e-sport', 'e sport']],
  ['Alimentação', ['buffet', 'coffee', 'coffe']],
  ['Locação de imóvel', ['locacao de imovel', 'locacao do imovel', 'locacao de imoveis']],
  ['Limpeza', ['limpeza', 'lavanderia']],
  ['Obras', ['demoli', 'construc', 'reforma', 'manutenc', 'conserva', 'revitaliz']],
  ['Transporte', ['transporte coletivo', 'transporte escolar']],
];
export function tipoGasto(nat, desc, funcao){
  const m = String(nat || '').match(/(\d)\.(\d)\.(\d{2})\.(\d{2})/);
  const code = m ? m[4] : '';
  if (code && code !== '39' && code !== '36' && code !== '37') return TIPOS_ELEMENTO[code] || 'Serviços';
  const d = semAcento(desc);
  for (const [nome, chaves] of TIPOS_TEXTO) {
    if (chaves.some(k => d.includes(k))) return nome;
  }
  const area = String(funcao || '').trim();
  if (area && area !== 'Sem área definida') return area;
  return 'Serviços';
}
export function dataNum(d){
  const s = String(d || '');
  if (s.length < 8) return s;
  return s.slice(6, 8) + '/' + s.slice(4, 6) + '/' + s.slice(0, 4);
}
export function duasLinhas(texto, limite = 88){
  const t = String(texto || '').replace(/\s+/g, ' ').trim();
  if (t.length <= limite) return t;
  const corte = t.slice(0, limite);
  const esp = corte.lastIndexOf(' ');
  const base = (esp > 40 ? corte.slice(0, esp) : corte).replace(/[\s.,;:–-]+$/, '');
  return base + '…';
}
export const SETA = '<svg class="seta" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M3 8h9M8.5 4.5 12 8l-3.5 3.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
export function goLabel(texto){
  const t = String(texto || '').replace(/\s*→\s*$/, '').trim();
  return esc(t) + ' ' + SETA;
}
export function pintarSetas(raiz = document){
  raiz.querySelectorAll('a.go, span.go').forEach(el => {
    if (el.querySelector('svg.seta')) return;
    if (el.children.length) return;
    const t = (el.textContent || '').replace(/\s*→\s*$/, '').trim();
    if (!t) return;
    el.innerHTML = goLabel(t);
  });
}
/** Meta do card: empresa numa linha, data (nowrap) na seguinte — sem ponto solto na quebra. */
export function metaCard(empresa, data){
  const emp = String(empresa || '').trim();
  const dt = String(data || '').trim();
  if (!emp && !dt) return '';
  if (!dt) return '<span class="meta-emp">'+esc(emp)+'</span>';
  if (!emp) return '<span class="meta-data">'+esc(dt)+'</span>';
  return '<span class="meta-emp">'+esc(emp)+'</span><span class="meta-data">'+esc(dt)+'</span>';
}
export function cartao({ href, olho, titulo, valor, meta, ir }){
  const nomeCheio = String(titulo || '').replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
  const rotulo = String(ir || 'Ver').replace(/\s*→\s*$/, '').trim();
  const nomeAcessivel = esc(rotulo + ': ' + nomeCheio);
  const itensNoOlho = /\s·\s(\d+ itens)\s*$/.exec(String(olho || '').replace(/<[^>]+>/g, ''));
  const itensCompacto = itensNoOlho ? '<p class="itens-compacto">'+itensNoOlho[1]+'</p>' : '';
  return '<article class="ficha"><div class="ficha-corpo"><p class="olho">'+olho+'</p>'+itensCompacto+'<p class="nome">'+titulo+'</p><p class="preco">'+valor+'</p><p class="meta">'+meta+'</p></div><a class="go" href="'+href+'" aria-label="'+nomeAcessivel+'">'+goLabel(rotulo)+'</a></article>';
}
export const qs = (k) => new URLSearchParams(location.search).get(k);
export const $ = (s, el = document) => el.querySelector(s);
export const esc = (s) => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let tipEl;
export function tip(e, html){ tipEl ??= Object.assign(document.body.appendChild(document.createElement('div')), {className:'tip'}); if(!html){tipEl.style.opacity=0;return;} tipEl.innerHTML=html; tipEl.style.opacity=1; const x=Math.min(e.clientX+12, innerWidth-250); tipEl.style.left=x+'px'; tipEl.style.top=(e.clientY+14)+'px'; }
// pagamentos como objetos
let pagCache;
export function conferirPag(p){
  if (!p || typeof p !== 'object') throw new Error('pag.json inválido');
  if (p.schemaVersion !== SCHEMA_PAG) {
    throw new Error('pag.json: schemaVersion ' + p.schemaVersion + ' não é ' + SCHEMA_PAG);
  }
  if (!Array.isArray(p.fields) || !p.dicts || !Array.isArray(p.rows)) {
    throw new Error('pag.json: faltam fields, dicts ou rows');
  }
  return p;
}
export async function pagamentos(){
  if (pagCache) return pagCache;
  const p = conferirPag(await load('pag')); const f = p.fields, d = p.dicts;
  pagCache = p.rows.map(r => { const o = {}; f.forEach((k,i)=>{ o[k] = (d[k] && k!=='id' && k!=='data') ? d[k][r[i]] : r[i]; }); o.bucket = BUCKETS[r[f.indexOf('bucket')]]; o.fam = FAMILIAS[r[f.indexOf('fam')]]; o.area = d.area[r[f.indexOf('areaSlug')]]; o.mes = +String(o.data).slice(4,6)-1; return o; });
  return pagCache;
}
const ICON = {
  home:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>',
  map:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="10" height="11" rx="1.5"/><rect x="15" y="3" width="6" height="6" rx="1.5"/><rect x="15" y="11" width="6" height="10" rx="1.5"/><rect x="3" y="16" width="10" height="5" rx="1.5"/></svg>',
  search:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>',
  alert:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/></svg>',
  trend:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19h16M5 15l4-5 4 3 5-7"/><path d="M15 6h4v4"/></svg>'
};
export const MARCA = 'Holofote Público';
export function marcaComCidade(m){
  m = m || municipio;
  return m && m.nome ? MARCA + ' · ' + m.nome : MARCA;
}
export function tituloPagina(parte){
  const base = marcaComCidade();
  document.title = parte ? parte + ' — ' + base : base;
  let og = document.querySelector('meta[property="og:title"]');
  if(!og){
    og = document.createElement('meta');
    og.setAttribute('property', 'og:title');
    document.head.appendChild(og);
  }
  og.setAttribute('content', document.title);
}
/** Nota discreta quando o exercício é parcial (ex.: "Até 10/12"). Sem barra própria. */
export function notaAnoParcial(m) {
  m = m || municipio;
  const anos = (m && m.anos) || [];
  const meta = anos.find(a => String(a.ano) === String(m.exercicio)) || {};
  const fim = meta.periodo && meta.periodo.fim
    ? String(meta.periodo.fim)
    : (m.periodo && m.periodo.fim ? String(m.periodo.fim) : '');
  if (!meta.parcial || fim.length < 8) return '';
  return 'Até ' + (+fim.slice(6, 8)) + '/' + fim.slice(4, 6);
}

export function irParaAno(ano, extras) {
  const url = hrefDoAno(ano, exercicioAtual, location.href, extras);
  location.href = url.pathname + url.search + url.hash;
}

/** HTML dos segmentos de ano (Direção C). Classe .ano-seg para não colidir com outros .seg. */
export function htmlAnosSegs(m, opcoes) {
  m = m || municipio;
  const clearMes = !(opcoes && opcoes.clearMes === false);
  const lista = [...(m.anos || [])].sort((a, b) => Number(a.ano) - Number(b.ano));
  if (lista.length < 2) return '';
  const atual = String(m.exercicio);
  const opts = lista.map(a => {
    const ano = String(a.ano);
    const cur = ano === atual;
    const url = hrefDoAno(ano, exercicioAtual, location.href, { clearMes });
    const href = url.pathname.replace(/^\//, '') + url.search + url.hash;
    return '<a class="ano-seg" role="radio" href="'+esc(href)+'" data-ano="'+esc(ano)+'"'
      + ' aria-checked="'+(cur?'true':'false')+'"'
      + (cur ? ' aria-current="true" tabindex="0"' : ' tabindex="-1"')
      + '>'+esc(ano)+'</a>';
  }).join('');
  return '<div class="anos-bloco">'
    + '<span class="anos-rot" id="anosRot">Ano</span>'
    + '<div class="anos-segs" id="anosSegs" role="radiogroup" aria-labelledby="anosRot">'+opts+'</div>'
    + '</div>';
}

export function montarAnosSegs(onde, m, opcoes) {
  const host = typeof onde === 'string' ? document.querySelector(onde) : onde;
  if (!host) return null;
  const html = htmlAnosSegs(m, opcoes);
  if (!html) { host.innerHTML = ''; return null; }
  host.innerHTML = html;
  const box = host.querySelector('.anos-segs') || host;
  ligarAnosSegs(box, opcoes);
  const cur = box.querySelector('.ano-seg[aria-current="true"]');
  if (cur) cur.scrollIntoView({ inline: 'center', block: 'nearest' });
  return box;
}

export function atualizarHrefsAnos(onde, opcoes) {
  const host = typeof onde === 'string' ? document.querySelector(onde) : onde;
  if (!host) return;
  const clearMes = !(opcoes && opcoes.clearMes === false);
  host.querySelectorAll('a.ano-seg[data-ano]').forEach(a => {
    const url = hrefDoAno(a.dataset.ano, exercicioAtual, location.href, { clearMes });
    a.setAttribute('href', url.pathname.replace(/^\//, '') + url.search + url.hash);
  });
}

function ligarAnosSegs(box, opcoes) {
  if (!box || box.dataset.anosLigados) return;
  box.dataset.anosLigados = '1';
  const clearMes = !(opcoes && opcoes.clearMes === false);
  box.addEventListener('click', (e) => {
    const a = e.target.closest('a.ano-seg');
    if (!a || !box.contains(a)) return;
    e.preventDefault();
    const ano = a.dataset.ano;
    if (ano === String(municipio && municipio.exercicio)) return;
    irParaAno(ano, { clearMes });
  });
  box.addEventListener('keydown', (e) => {
    const segs = [...box.querySelectorAll('.ano-seg')];
    const i = segs.indexOf(document.activeElement);
    if (i < 0) return;
    let next = -1;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = Math.min(segs.length - 1, i + 1);
    if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = Math.max(0, i - 1);
    if (e.key === 'Home') next = 0;
    if (e.key === 'End') next = segs.length - 1;
    if (next >= 0) {
      e.preventDefault();
      segs.forEach(s => { s.tabIndex = -1; });
      segs[next].tabIndex = 0;
      segs[next].focus();
    }
    if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault();
      document.activeElement.click();
    }
  });
}

function ligarAno() {
  // Segmentos (.ano-seg) são ligados em montarAnosSegs / páginas.
  // Fallback legado: select #anoSel, se ainda existir em algum lugar.
  const sel = document.getElementById('anoSel');
  if (sel) sel.addEventListener('change', () => {
    irParaAno(sel.value);
  });
}
export async function boot(active, opts){
  const m = await load('municipio');
  municipio = m;
  exercicioAtual = String(m.exercicio);
  const pedido = lerAnoDaBusca(location.search) || (opts && opts.anoPadrao ? String(opts.anoPadrao) : '');
  anoVista = resolverAnoVista(pedido, m, exercicioAtual);
  const meta = (m.anos || []).find(a => String(a.ano) === anoVista);
  if (meta && anoVista !== exercicioAtual) {
    m.exercicio = Number(meta.ano);
    if (meta.periodo) m.periodo = meta.periodo;
  }
  anoFiscal = String(m.exercicio);
  if (m.cores) Object.assign(COR, m.cores);
  if (m.descricoes) Object.assign(DESC, m.descricoes);
  const rotulos = m.rotulos || {};
  if (rotulos.previdencia) TIPO.iprev[0] = rotulos.previdencia;
  if (rotulos.folha) TIPO.folha[0] = rotulos.folha;
  if (rotulos.fornecedor) TIPO.fornecedor[0] = rotulos.fornecedor;
  if (rotulos.extra) TIPO.extra[0] = rotulos.extra;
  chrome(active, m);
  ligarAno();
  tituloPagina();
  pintarSetas();
  ligarGlossario();
  return m;
}
export const NAV = [
  ['inicio','index.html','Início','home'],
  ['explorar','home-b-mapa.html','Explorar','map'],
  ['buscar','busca.html','Buscar','search'],
  ['atencao','atencao.html','No holofote','alert'],
  ['comparar','tendencia.html','Comparar anos','trend'],
];
const ORIGENS_VALIDAS = new Set(['explorar', 'buscar', 'holofote', 'inicio']);
export function normalizarDe(valor) {
  const v = String(valor || '').trim().toLowerCase();
  return ORIGENS_VALIDAS.has(v) ? v : '';
}
export function comDe(href, de) {
  const d = normalizarDe(de);
  if (!d) return href;
  const url = new URL(href, document.baseURI);
  url.searchParams.set('de', d);
  const caminho = url.pathname.replace(/^\//, '');
  return caminho + url.search + url.hash;
}
export function resolverOrigem(deValor) {
  const de = normalizarDe(deValor !== undefined ? deValor : qs('de'));
  if (de === 'explorar') return { de, nav: 'explorar', pai: { rotulo: 'Explorar', href: comAno('home-b-mapa.html') } };
  if (de === 'buscar') return { de, nav: 'buscar', pai: { rotulo: 'Buscar', href: comAno('busca.html') } };
  if (de === 'holofote') return { de, nav: 'atencao', pai: { rotulo: 'No holofote', href: comAno('atencao.html') } };
  if (de === 'inicio') return { de, nav: 'inicio', pai: null };
  return { de: '', nav: null, pai: null };
}
export function montarCrumbs(navEl, origem, atualTexto, idAtual) {
  if (!navEl) return;
  const partes = ['<a href="' + esc(comAno('index.html')) + '">Início</a>'];
  if (origem && origem.pai) {
    partes.push('<span class="sep">›</span><a href="' + esc(comAno(origem.pai.href)) + '">' + esc(origem.pai.rotulo) + '</a>');
  }
  partes.push('<span class="sep">›</span><b' + (idAtual ? ' id="' + esc(idAtual) + '"' : '') + '>' + esc(atualTexto || '') + '</b>');
  navEl.innerHTML = partes.join('');
}
export function chrome(active, m){
  m = m || municipio;
  const t = m.textos;
  const ativo = active || null;
  // Ano: segmentos Direção C nas páginas (montarAnosSegs). Sem barra select/ano-bar.
  if (ativo) document.body.dataset.pagina = ativo;
  document.body.insertAdjacentHTML('afterbegin', `<a class="skip" href="#main">Ir para o conteúdo</a>
  <header class="top"><div class="wrap"><a class="logo" href="${comAno('index.html')}"><img class="marca" src="assets/marca.svg" alt="" width="28" height="28">${esc(MARCA)} <small>${esc(m.nome || '')}</small></a>
  <nav class="topnav" aria-label="Principal">${NAV.map(n=>`<a href="${comAno(n[1])}" ${ativo && n[0]===ativo?'aria-current="page"':''}>${n[2]}</a>`).join('')}</nav></div></header>
  <div class="disclaimer">${esc(t.disclaimer)} · <a href="${esc(m.portal.url)}" rel="noopener">${esc(m.portal.nome)}</a></div>`);
  document.body.insertAdjacentHTML('beforeend', `<nav class="tabbar" aria-label="Atalhos">${NAV.map(n=>`<a href="${comAno(n[1])}" ${ativo && n[0]===ativo?'aria-current="page"':''}>${ICON[n[3]]}<span>${n[2]==='Comparar anos'?'Comparar':n[2]}</span></a>`).join('')}</nav>
  <footer><div class="wrap footer-wrap"><span>${esc(t.rodape)}</span><a class="footer-link" href="${comAno('glossario.html')}">Glossário</a></div></footer>`);
}


let _glossLigado = false;
let _glossAtivo = null;

function _posicionarGlossPop(pop, btn) {
  if (!pop || !btn || pop.hidden) return;
  const margem = 16;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const maxW = Math.min(340, vw - margem * 2);
  pop.style.width = maxW + 'px';
  const br = btn.getBoundingClientRect();
  const pr = pop.getBoundingClientRect();
  let left = vw < 640 ? (br.left + br.width / 2 - pr.width / 2) : br.left;
  left = Math.max(margem, Math.min(left, vw - margem - pr.width));
  let top = br.bottom + 8;
  if (top + pr.height > vh - margem && br.top - 8 - pr.height >= margem) {
    top = br.top - 8 - pr.height;
  }
  top = Math.max(margem, Math.min(top, Math.max(margem, vh - margem - pr.height)));
  pop.style.left = Math.round(left) + 'px';
  pop.style.top = Math.round(top) + 'px';
}

export function fecharGlossario(devolverFoco = false) {
  const pop = document.getElementById('glossPop');
  if (pop) pop.hidden = true;
  if (_glossAtivo) {
    const prev = _glossAtivo;
    prev.setAttribute('aria-expanded', 'false');
    prev.removeAttribute('aria-controls');
    _glossAtivo = null;
    if (devolverFoco && prev.isConnected) prev.focus();
  }
}

function _abrirGlossario(btn) {
  const id = btn.dataset.gloss || btn.dataset.glossario;
  const item = GLOSSARIO_POR_ID[id];
  if (!item) return;
  if (_glossAtivo === btn) {
    fecharGlossario(false);
    return;
  }
  fecharGlossario(false);
  let pop = document.getElementById('glossPop');
  if (!pop) {
    pop = document.createElement('div');
    pop.id = 'glossPop';
    pop.className = 'gloss-pop';
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-labelledby', 'glossPopTit');
    pop.hidden = true;
    document.body.appendChild(pop);
  }
  const href = comAno('glossario.html') + '#' + encodeURIComponent(item.id);
  pop.innerHTML =
    '<div class="gloss-pop-cab">'
    + '<p class="gloss-pop-tit" id="glossPopTit">' + esc(item.termo) + '</p>'
    + '<button type="button" class="gloss-pop-fechar" aria-label="Fechar explicação">×</button>'
    + '</div>'
    + '<p class="gloss-pop-txt">' + esc(item.curto) + '</p>'
    + '<a class="gloss-pop-link go" href="' + esc(href) + '">' + goLabel('Ver no glossário') + '</a>';
  pop.hidden = false;
  _glossAtivo = btn;
  btn.setAttribute('aria-expanded', 'true');
  btn.setAttribute('aria-controls', 'glossPop');
  _posicionarGlossPop(pop, btn);
  const fecharBtn = pop.querySelector('.gloss-pop-fechar');
  if (fecharBtn) fecharBtn.addEventListener('click', () => fecharGlossario(true));
}

export function ligarGlossario() {
  if (_glossLigado) return;
  _glossLigado = true;
  document.body.addEventListener('click', (e) => {
    const btn = e.target.closest('button.gloss-term[data-gloss], [data-glossario]');
    if (btn) {
      e.preventDefault();
      e.stopPropagation();
      _abrirGlossario(btn);
      return;
    }
    const pop = document.getElementById('glossPop');
    if (pop && !pop.hidden && !pop.contains(e.target)) {
      fecharGlossario(false);
    }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && _glossAtivo) {
      e.preventDefault();
      fecharGlossario(true);
    }
  });
  window.addEventListener('resize', () => {
    const pop = document.getElementById('glossPop');
    if (pop && !pop.hidden && _glossAtivo) _posicionarGlossPop(pop, _glossAtivo);
  });
  window.addEventListener('scroll', () => {
    const pop = document.getElementById('glossPop');
    if (pop && !pop.hidden && _glossAtivo) {
      const r = _glossAtivo.getBoundingClientRect();
      if (r.bottom < 0 || r.top > window.innerHeight) fecharGlossario(false);
      else _posicionarGlossPop(pop, _glossAtivo);
    }
  }, { passive: true });
}
