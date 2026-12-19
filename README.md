# Holofote Público

Portal estático para ver para onde vai o gasto de uma prefeitura. O projeto é cidadão e independente: não é o site oficial. A marca é Holofote Público. O nome da cidade vem só da config do município. Paulínia-SP em 2026 é o município de exemplo. Trocar de cidade é trocar um arquivo de configuração e rodar o pipeline de novo.

```bash
git clone https://github.com/souopablosilva/holofote-publico.git
cd holofote-publico
```

O endereço antigo do repositório redireciona para este.

O site não tem backend. O Docker sobe um nginx com HTML, CSS, JavaScript e os JSON de `data/`.

## Rodar o site

Na raiz do repositório, com Docker e o plugin Compose v2:

```bash
docker compose up -d --build
```

Abra http://localhost:8080

Para parar: `docker compose down`. Depois de mudar HTML, CSS, JS ou JSON, suba de novo com o mesmo `up -d --build`.

A paleta é neutra (fundo `#F6F4F0`, grafite `#1D2025`, slate `#34445A`, terracota `#A13A2E` para alerta, ocre `#B7791F` para foco). Não há verde. A narrativa usa “de cada R$ 100”, não “por morador”.

## Um comando para os dados

O pipeline usa só a biblioteca padrão do Python 3.

```bash
python3 -m pipeline municipios/paulinia.json
```

Ele faz, nesta ordem: busca na fonte, normaliza para o contrato abaixo, confere os totais declarados em `esperado`, calcula agregados e alertas, e grava `data/*.json`. Respostas já baixadas ficam em `cache/` (não vai para o git). Apagar `cache/` obriga a buscar de novo.

Os totais de Paulínia que a config exige, e que o comando reproduz:

- gasto orçamentário R$ 2.564.362.613,80
- extraorçamentário R$ 324.244.331,08
- 28.093 pagamentos, de 02/01 a 10/12/2026

## Trocar de município

1. Copie `municipios/paulinia.json` para `municipios/sua-cidade.json`.
2. Troque nome, UF, código IBGE, CNPJ da prefeitura, população, exercício, URL do portal e os textos. Nada disso fica no HTML.
3. Em `grafico_areas`, `max_nomeadas` é quantas fatias o gráfico da home nomeia. `incluir` é a lista de slugs que precisam aparecer mesmo fora das maiores (em Paulínia, `seguranca-publica`). O resto vira “Outras N áreas”.
4. Se a fonte for SMARAPD, `"fonte": { "tipo": "smarapd", "url": "https://transparencia-cidade.smarapd.com.br" }`. O pipeline acha as visões pelo título do menu (pagamentos, movimentação da despesa, empenho analítico). Se o menu usar outro nome, force em `fonte.visoes` sem mexer no código:

```json
"visoes": {
  "pagamentos": {"chave": "despesas_de_pagamentos", "visao": "despesaporfornecedor"},
  "movimentacao": {"chave": "despesas", "visao": "movimentacaodadespesa"},
  "empenho": {"chave": "empenho_analitico", "visao": "EmpenhoAnalitico"}
}
```

5. Aponte `documentos.folha` para o CNPJ em que a folha é paga (muitas prefeituras usam o próprio CNPJ) e `documentos.previdencia` para o instituto de previdência. `folha_naturezas` é a alternativa quando a folha sai no CPF de cada servidor.
6. Rode `python3 -m pipeline municipios/sua-cidade.json` e suba o Docker de novo.

Para ver se outra prefeitura responde, sem baixar o ano:

```bash
python3 -m pipeline probe https://transparencia-bauru.smarapd.com.br 2026
```

Bauru-SP responde no mesmo protocolo. O menu de lá chama o pagamento de “Despesa Por Fornecedor” e o empenho de “Empenho Analítico”; a movimentação da despesa não aparece com o título usual, então um build completo de Bauru precisa do bloco `fonte.visoes` acima. Isso é config, não código.

Quem não usa SMARAPD exporta um CSV no esquema de `exemplos/pagamentos.csv` e aponta `"fonte": { "tipo": "csv", "arquivo": "caminho.csv" }`. Colunas: `id,data,valor,descontos,liquido,documento,nome,descricao,funcao,subfuncao,orgao,natureza,elemento,fonte,modalidade,processo,empenho,exercicio,programa,acao,tipo,banco`. Valores em reais. `tipo` é `orcamentaria` ou `extraorcamentaria`.

### Adaptador novo

O passo a passo para um agente de código está em `AGENTS.md`. Copie `pipeline/adaptadores/_modelo.py`, defina `TIPO` e `pagamentos(cfg, raiz)`. A pasta é lida sozinha: não se edita `run.py`. Confira com `python3 -m pipeline contrato municipios/<cidade>.json` antes de gerar o site. As fontes de gasto do município, neste repositório, são SMARAPD e CSV. O TCE-SP entra só na comparação com as cidades vizinhas, pela chave `comparacao` da config, e segue sendo um bom caminho para outras cidades paulistas.

## Contrato do pagamento normalizado

Cada pagamento, em centavos, antes de virar o JSON colunar do site:

| Campo | Significado |
| --- | --- |
| `id`, `data` | Identificador no portal e data `AAAAMMDD` |
| `bruto`, `descontos`, `liquido` | Valores em centavos |
| `doc`, `nome` | Favorecido |
| `descricao`, `descricao_busca` | Texto curto e texto usado nas regras |
| `area`, `area_slug`, `sub`, `orgao` | Função de governo, subfunção, unidade |
| `natureza`, `elemento`, `fonte`, `programa`, `acao` | Classificação orçamentária |
| `modalidade`, `familia`, `processo`, `empenho`, `exercicio` | Licitação e empenho |
| `bucket` | `fornecedor`, `folha`, `iprev` ou `extra` |
| `tipo` | `orcamentaria` ou `extraorcamentaria` |

O site lê `data/municipio.json` (identidade e textos), `data/base.json` (agregados e fatias do gráfico), `data/pag.json`, `data/emp.json`, `data/proc.json` (PNCP, se a config apontar um arquivo), `data/alertas.json` e `data/status-alertas.json` (selo de cada alerta).

`esperado` na config é opcional. Se existir, o pipeline para quando os totais não batem. `exercicios` é a lista de anos. Sem ela, vale só `exercicio`. Cada ano em `esperado.anos` traz os totais e `fonte`, o texto de onde o número foi tirado. O ano de `exercicio` continua no bloco de cima, também com `fonte`. O site grava um JSON por ano em `data/anos/<ano>/` e a série leve em `data/serie.json`. A home abre no ano de `exercicio`. `eleicoes` marca os anos e os meses anteriores à eleição; sem essa lista, a tendência não marca eleição. A atualização semanal define `ONDEFOI_SO_EXERCICIO=1` e só rebusca o ano corrente. Os outros anos ficam no cache e em `data/anos/`.

No SMARAPD, a mesma série ganha a arrecadação orçamentária da visão Receita Analítica (`data/serie.json`, campos `receitas` e `comparativo`). Extraorçamentário fica de fora, como no gasto comparado. Sem essa visão, a página Comparar anos mostra o estado indisponível e não inventa número. `esperado.receitas` confere o arrecadado de cada ano quando a config declara esses totais.

## Alertas

A tela `atencao.html` lista pagamentos que merecem explicação. A linguagem é de pergunta, nunca de fraude. Cada alerta tem uma página estável em `alertas/<id>.html` (o id é `regra-pagamento`), com título e descrição Open Graph para o preview no WhatsApp e no X. A página mostra o porquê, as camadas que dispararam, o pagamento, a empresa e o link da origem. O botão "Pedir explicação" copia um pedido da Lei 12.527/2011 e abre o e-SIC configurado em `lai.url`. O site não coleta nome, e-mail nem CPF. O prazo legal, na própria página: 20 dias, prorrogáveis por mais 10.

O selo (em aberto, prefeitura explicou, confirmado como problema, descartado) vem de `municipios/<cidade>/status-alertas.json`. Como atualizar está em `AGENTS.md`. O filtro da lista usa os mesmos status.

Cada alerta diz a camada que disparou:

- **Regra** — palavra-chave, dispensa, processo, CNPJ, sócio, endereço.
- **Estatística** — o pagamento comparado com outros parecidos. A regra `acima_da_mediana` olha a mediana dos pagamentos do mesmo fornecedor com a mesma descrição e só marca quando um valor é várias vezes essa mediana e não se repete como parcela de contrato. Também entram pico de dezembro, valor idêntico repetido em janela curta, fornecedor que surge no fim do período e concentração sem disputa.
- **IA** — leitura opcional da descrição. Desligada por padrão. Em Paulínia está ligada no modo arquivo, com rótulos ainda vazios, então nenhum alerta de IA entra na lista até o arquivo de rótulos ser preenchido.

Limiares ficam em `regras` dentro do JSON do município. O que não estiver lá usa o padrão de `pipeline/alertas.py` (`PADRAO`). Os principais:

| Regra | Camada | Limiar que a config de Paulínia usa |
| --- | --- | --- |
| `objeto_chamativo` | regra | grupos de Natal, show, festa, estrutura de evento e hospedagem, cada um com valor mínimo |
| `acima_da_mediana` | estatística | 6 pares, 8 vezes a mediana, mediana do grupo até R$ 30 mil, valor mínimo R$ 20 mil |
| `fracionamento` | regra | logo abaixo de R$ 65.492,11 e R$ 130.984,20 (art. 75, I e II, Decreto 12.807/2025), 3 pagamentos, janela de 120 dias |
| `dispensa_concentrada` | regra | a partir de R$ 5 milhões, 75% sem disputa |
| `concentracao` | estatística | 5% do pago a empresas e 70% sem disputa |
| `sem_processo` | regra | a partir de R$ 40 mil, contratação direta sem número de processo |
| `fim_de_semana` | regra | a partir de R$ 10 mil em sábado, domingo ou feriado nacional |
| `pico_dezembro` | estatística | dezembro com média diária 4 vezes a dos outros meses, a partir de R$ 150 mil |
| `valor_repetido` | estatística | o mesmo valor, 4 vezes, em 45 dias, por dispensa |
| `fornecedor_repentino` | estatística | primeira aparição nos últimos 45 dias e pelo menos R$ 80 mil |
| `crescimento_repentino` | estatística | de um ano para o outro, pelo menos 3 vezes, a partir de R$ 500 mil, e o ano anterior com pelo menos R$ 100 mil |
| `pico_pre_eleitoral` | estatística | nos meses de `eleicoes`, média mensal 2,5 vezes a do resto do ano, a partir de R$ 200 mil |
| `empresa_recente` | regra | CNPJ aberto há até 18 meses e pelo menos R$ 100 mil |
| `mei_valor_alto` | regra | MEI acima de R$ 81 mil |
| `cnae_incompativel` | regra | CNAE principal distante do objeto, a partir de R$ 50 mil |
| `socios_em_comum` | regra | mesmo sócio, cada empresa a partir de R$ 80 mil |
| `mesmo_endereco` | regra | mesmo endereço, de 2 a 4 empresas, cada uma a partir de R$ 80 mil |
| `ia_objeto` | IA | nota mínima 60, peso 0,35 na severidade das outras camadas |

Órgãos públicos óbvios (luz, água, telefone, tribunal, fundo) saem das regras em que seriam ruído. A lista está em `excluir_nome`, dentro do padrão da regra de dispensa.

CNPJ público (BrasilAPI e, se ela falhar, Minha Receita) só entra nas regras de empresa, MEI, CNAE, sócio e endereço. O cache fica em `cache/cnpj/`. Dá para desligar com `"cnpj": { "habilitado": false }`.

## Camada de IA

Na config, `ia.habilitada` liga a camada. O padrão do código, se a chave não existir, é desligada.

### Modo `arquivo`

O pipeline grava candidatos deduplicados (descrições iguais ou quase iguais: sem acento, sem dígito, mesmas palavras) e lê rótulos se o arquivo existir. Paulínia gera:

- candidatos: `municipios/paulinia/ia/candidatos.json`
- rótulos (vazio, para preencher fora): `municipios/paulinia/ia/rotulos.json`

Esquema dos candidatos (saída do pipeline, entrada de quem classifica):

```json
{
  "versao": 1,
  "prompt_versao": "classificacao-objeto-v1",
  "municipio": "paulinia",
  "exercicio": 2026,
  "lote_tamanho": 40,
  "n_itens": 0,
  "lotes": [
    {
      "lote": 1,
      "itens": [
        {
          "chave": "16 hex",
          "descricao": "texto completo do grupo",
          "valor_centavos": 0,
          "valor_maximo_centavos": 0,
          "n": 1,
          "ids": [123],
          "fornecedores": [{"documento": "", "nome": "", "cnae": null, "cnae_descricao": null}],
          "areas": [{"slug": "", "nome": ""}]
        }
      ]
    }
  ]
}
```

Esquema dos rótulos (entrada do pipeline na próxima rodada):

```json
{
  "versao": 1,
  "prompt_versao": "classificacao-objeto-v1",
  "rotulos": [
    {
      "chave": "a mesma chave do candidato",
      "essencial": false,
      "valor_compativel": false,
      "nota": 80,
      "justificativa": "Uma ou duas frases em português simples."
    }
  ]
}
```

`essencial` diz se o objeto cabe no serviço de uma prefeitura. `valor_compativel` diz se o valor cabe na descrição. `nota` vai de 0 a 100. A partir de `ia.nota_minima` (60) nasce um alerta da camada IA, e a mesma nota entra na severidade dos alertas de regra e de estatística do mesmo pagamento, com peso `ia.peso` (0,35).

O prompt versionado está em `pipeline/prompts/classificacao-objeto-v1.txt`. Não altere o texto sem mudar `prompt_versao` nos dois arquivos e no código (`PROMPT_VERSAO` em `pipeline/ia.py`).

### Modo `api`

`"modo": "api"` chama um endpoint compatível com a API da OpenAI (`POST /chat/completions`). Variáveis de ambiente, nunca no repositório:

| Variável | Uso |
| --- | --- |
| `ONDEFOI_IA_API_KEY` ou `OPENAI_API_KEY` | chave |
| `ONDEFOI_IA_BASE_URL` | padrão `https://api.openai.com/v1` |
| `ONDEFOI_IA_MODELO` | padrão `gpt-4o-mini` |

O cache é `cache/ia/<hash>.json`, hash da descrição normalizada mais a versão do prompt. Sem chave, o pipeline avisa e segue sem rótulos novos.

## O que o site publica

`index.html` é a home. O gráfico nomeia as maiores áreas e as que `grafico_areas.incluir` pede. Segurança Pública entra por essa lista, não por um corte fixo no JavaScript. `atencao.html` é a lista de pagamentos estranhos, com filtro por severidade, camada e regra.

## Atualização semanal

O workflow `.github/workflows/atualizacao.yml` roda o pipeline com busca real, confere o contrato e os totais (isso já acontece dentro do pipeline) e roda a suíte. Se tudo passa e os dados mudaram, ele abre um pull request. Não commita em `main`. Se a fonte falha ou os totais não batem, não abre PR: o motivo fica no log da Action e numa issue aberta com o título "Atualização semanal não abriu PR".

O agendamento é semanal, segunda-feira às 11:00 UTC. Para mudar a frequência, edite a linha `cron` do workflow. Exemplos: `"0 11 * * 3"` é quarta; `"0 11 1 * *"` é todo dia 1.

Para desligar o agendamento, ponha `"habilitada": false` em `atualizacao.json`, ou desative o workflow na aba Actions. O disparo manual ignora essa chave, para dar para testar com a atualização desligada.

Para rodar na hora: no GitHub, Actions → **atualizacao** → **Run workflow**. Isso é o `workflow_dispatch`. O runner baixa a fonte de novo (o cache de pagamentos não entra no git). O cache de CNPJ fica no cache da Action, para não repetir essas consultas. Falha de rede espera e tenta de novo.

O pipeline grava `data/novos.json` com os ids de alerta que não estavam na geração anterior. A home e a lista mostram "Novos desta semana" e a data da última atualização. Na primeira carga, sem arquivo anterior, a lista de novos fica vazia.

## Testes

Um comando, sem rede. A suíte cobre o pipeline (fixture e, se `cache/paulinia` existir, o cache de Paulínia), cada regra de alerta, o contrato dos adaptadores, uma cidade fictícia em CSV e um smoke do site com Playwright.

```bash
pip install playwright
python3 -m playwright install chromium
python3 -m unittest discover -s testes -t . -v
```

O mesmo comando roda no GitHub Actions (`.github/workflows/testes.yml`) em cada push e pull request. Sem o cache local de Paulínia, os dois testes que relêem esse cache são pulados; o JSON já publicado em `data/` continua sendo conferido. O cache não entra no git e o teste não tenta baixá-lo.

## Cruzamentos

`cruzamentos` na config liga o TSE (doação de campanha), a folha de servidores do portal, o CEIS/CNEP e o diário oficial. Cada um tem URL, ano e limiar. Nome de pessoa só entra com um segundo elemento (trecho de CPF ou município). O texto do alerta diz a confiança. O diário, quando acha o número do processo, aparece na pergunta da justificativa do pagamento.
