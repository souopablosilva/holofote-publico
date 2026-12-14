
import json, re, collections, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if len(sys.argv) < 2:
    sys.exit('Uso: python3 tools/prep.py PASTA_DOS_JSON_BRUTOS\nA pasta precisa conter meta.json, areas.json, payments.json, processos.json e companies.json.')
S = os.path.abspath(sys.argv[1]).rstrip('/') + '/'
O = os.path.join(ROOT, 'data') + os.sep
os.makedirs(O, exist_ok=True)
m=json.load(open(S+'meta.json')); A=json.load(open(S+'areas.json'))['areas']
p=json.load(open(S+'payments.json')); D=p['dicts']; F=p['fields']; I={f:k for k,f in enumerate(F)}
pr=json.load(open(S+'processos.json')); comp=json.load(open(S+'companies.json'))
rows=p['rows']
BK=['fornecedor','folha','iprev','extra']
orc=sum(r[I['bruto']] for r in rows if r[I['bucket']]!=3)
assert orc==m['orcamento']['bruto'], (orc, m['orcamento']['bruto'])
# fontes
fon=collections.Counter()
for r in rows:
  if r[I['bucket']]!=3: fon[D['fonte'][r[I['fonte']]]]+=r[I['bruto']]
print(fon.most_common(12))
# area monthly & tree
areaMes=collections.defaultdict(lambda:[0]*12)
tree=collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
fonteArea=collections.Counter(); areaBucket=collections.Counter()
def grupoFonte(s):
  c=s[:2]
  return {'01':'Caixa da prefeitura (Tesouro)','02':'Repasses do Estado','05':'Repasses da União','03':'Fundos municipais','04':'Fundos municipais','07':'Empréstimos','08':'Outras fontes'}.get(c,'Outros recursos') if s else 'Não informada'
fontes_raw=collections.Counter()
for r in rows:
  b=r[I['bucket']]
  if b==3: continue
  a=D['areaSlug'][r[I['area']]]; v=r[I['bruto']]
  mes=int(str(r[I['data']])[4:6])-1; areaMes[a][mes]+=v
  sub=D['sub'][r[I['sub']]] or 'Não informada'
  if b==1: who=('folha','Salários dos servidores')
  elif b==2: who=('iprev','Previdência dos servidores (IPREV)')
  else: who=(D['docId'][r[I['docId']]], D['fav'][r[I['fav']]])
  tree[a][sub][who]+=v
  f=D['fonte'][r[I['fonte']]]; fontes_raw[f[:2]]+=v
  fonteArea[(grupoFonte(f),a)]+=v; areaBucket[(a,b)]+=v
print(fontes_raw.most_common())
areas=[]
for x in A:
  if x['slug']=='sem-area': continue
  subs=[]
  for s,cnt in sorted(tree[x['slug']].items(), key=lambda kv:-sum(kv[1].values())):
    tot=sum(cnt.values()); top=cnt.most_common(12)
    rest=tot-sum(v for _,v in top)
    subs.append({'nome':s,'bruto':tot,'quem':[{'id':k[0],'nome':k[1],'bruto':v} for k,v in top]+([{'id':'','nome':'Outros','bruto':rest}] if rest>0 else [])})
  areas.append({'slug':x['slug'],'nome':x['nome'],'bruto':x['bruto'],'n':x['n'],'porMorador':x['porMorador'],'por100':x['por100Orcamento'],'blocos':x['blocos'],'meses':areaMes[x['slug']],'subs':subs,
    'orgaos':[{'nome':o['nome'],'bruto':o['bruto']} for o in x['orgaos']]})
mesesOrc=[{'mes':q['mes'],'orc':q['fornecedor']+q['folha']+q['iprev'],'fornecedor':q['fornecedor'],'folha':q['folha'],'iprev':q['iprev'],'extra':q['extra'],'parcial':q['parcial']} for q in m['meses']]
base={'cidade':m['cidade'],'pop':m['populacao'],'sinc':m['sincronizadoEm'],'periodo':m['periodo'],'fonteUrl':m['fonteUrl'],
 'orc':m['orcamento'],'totais':m['totais'],'blocos':m['blocos'],'extraComposicao':m['extraComposicao'],'meses':mesesOrc,
 'receita':{'arrecadadoJanAgo':200555209083,'previsto':314110000000,'fonte':'SICONFI, RREO 4º bimestre 2026 (jan–ago)'},
 'areas':areas,'fonteArea':[{'fonte':k[0],'area':k[1],'bruto':v} for k,v in fonteArea.items()],
 'areaBucket':[{'area':k[0],'bucket':BK[k[1]],'bruto':v} for k,v in areaBucket.items()],
 'concentracao':m['concentracao'],'semDisputa':m['semDisputa'],'maiores':m['maiores'],
 'pncp':{'cobertura':pr['cobertura'],'porAmparo':pr['porAmparo'],'fornecedoresDispensa':pr['fornecedoresDispensa'],'limites':pr['limites']},
 'qualidade':{k:m['qualidade'][k] for k in ['estornos','empenhosAmbiguos']}}
json.dump(base,open(O+'base.json','w'),ensure_ascii=False,separators=(',',':'))
# slim payments (all rows incl extra)
keep=['id','data','desc','areaSlug','sub','fav','docId','org','bruto','descontos','liquido','mod','fam','proc','bucket','prog','acao','nat','fonte']
dk=[k for k in keep if k in D and k not in('areaSlug',)]+['areaSlug']
out={'fields':keep,'dicts':{k:D[k] for k in keep if k in D},'rows':[[r[I[k]] for k in keep] for r in rows]}
out['dicts']['area']=D['area']
json.dump(out,open(O+'pag.json','w'),ensure_ascii=False,separators=(',',':'))
# companies slim
cs=[{'id':c['id'],'nome':c['nome'],'doc':c['doc'],'pessoa':c['pessoa'],'papel':c['papel'],'bruto':c['bruto'],'liquido':c['liquido'],'n':c['n'],'meses':c['meses'],'mods':c['modalidades'],'areas':c['areas'][:6],'orgaos':c['orgaos'][:5],'de':c['de'],'ate':c['ate'],'blocos':c['blocos']} for c in comp]
json.dump(cs,open(O+'emp.json','w'),ensure_ascii=False,separators=(',',':'))
def clean(t):
  t=re.sub(r'\s+',' ',t or '').strip(); return t[:700]
ps={q['id']:{'mod':q['modalidadeNome'],'fam':q['familia'],'num':q['numeroCompra'],'ano':q['ano'],'proc':q['processo'],'objeto':q['objeto'],'amparo':q['amparoSimples'] or q['amparoNome'],'amparoLei':q['amparoNome'],'amparoDesc':q['amparoDescricao'],'homologado':q['valorHomologado'],'url':q['url'],'docs':[{'t':d['titulo'] or d['tipo'],'u':d['url']} for d in q['documentos'][:4]],'just':clean(q['justificativa']),'pag':q['pagamentos']} for q in pr['processos']}
json.dump({'proc':ps,'porPag':{k:[v['processoId'],v['confianca'],v['criterio']] for k,v in pr['porPagamento'].items()}},open(O+'proc.json','w'),ensure_ascii=False,separators=(',',':'))
for f in os.listdir(O): print(f, os.path.getsize(O+f))
