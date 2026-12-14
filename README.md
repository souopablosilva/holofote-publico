# Onde foi — Paulínia 2026

Portal estático para ver para onde foi o dinheiro da Prefeitura de Paulínia em 2026. É um projeto cidadão e independente, sem vínculo com a Prefeitura. O site não tem backend: HTML, CSS e JavaScript, com os números em JSON.

A home (`index.html`) é o resumo do ano. As outras telas estão na raiz, com os mesmos nomes de arquivo.

## Requisitos

Para rodar o site:

- Docker Engine
- plugin Docker Compose v2 (o comando é `docker compose`, com espaço)
- a porta 8080 livre

Para regenerar os JSON com `tools/prep.py`:

- Python 3
- só a biblioteca padrão (`json`, `re`, `collections`, `os`, `sys`); não há `pip install`

## Rodar

Na raiz do repositório:

```bash
docker compose up -d --build
```

Abra http://localhost:8080

O Compose sobe o serviço `portal`, constrói a imagem `onde-foi-paulinia` e publica a porta 80 do nginx em `8080`.

### Sem o Compose

```bash
docker build -t onde-foi-paulinia .
docker run -d --name onde-foi-paulinia -p 8080:80 onde-foi-paulinia
```

## Parar

Com Compose:

```bash
docker compose down
```

Se subiu com `docker run`:

```bash
docker stop onde-foi-paulinia
docker rm onde-foi-paulinia
```

Depois de mudar HTML, CSS, JS ou JSON, suba de novo com `docker compose up -d --build` (ou repita o `docker build` e o `docker run`).

## Atualizar os dados

Os arquivos que o site lê já estão em `data/`. O `tools/prep.py` regenera esses quatro JSON a partir de uma pasta de extratos brutos, que **não** vem neste repositório.

A pasta precisa ter estes arquivos, com o formato que o script já espera:

| Arquivo | Conteúdo |
| --- | --- |
| `meta.json` | cidade, período, totais, meses, concentração, qualidade |
| `areas.json` | lista `areas` |
| `payments.json` | `dicts`, `fields` e `rows` dos pagamentos |
| `processos.json` | processos do PNCP e o vínculo com cada pagamento |
| `companies.json` | quem recebeu |

```bash
python3 tools/prep.py /caminho/da/pasta/com-os-json-brutos
docker compose up -d --build
```

O script grava, na pasta `data/` deste repositório:

- `base.json` — resumo, áreas, meses, concentração, receita e totais do PNCP
- `pag.json` — todos os pagamentos (campos, dicionários e linhas)
- `emp.json` — empresas e demais favorecidos
- `proc.json` — processos e a ligação com cada pagamento

Os valores em dinheiro estão em centavos.

## Estrutura

```
index.html                 home, o resumo do ano
home-b-mapa.html           Explorar
home-a-historia.html       a história em 6 passos
home-c-sua-parte.html      calculadora
area.html                  uma área (?a=educacao, saude, …)
empresa.html               quem recebeu (?id=cnpj)
pagamento.html             um pagamento (?id=…)
atencao.html               pontos de atenção
busca.html                 busca
prototipos.html            página antiga de protótipos; o menu não aponta para ela
assets/app.css             estilo
assets/lib.js              formatação, carregamento dos JSON e o chrome das páginas
data/                      JSON publicados
vendor/echarts.min.js      gráficos
tools/prep.py              gera data/*.json
tools/test.mjs             percorre as telas no Chrome (Playwright)
tools/check-verde.py       conta pixels verdes nos prints de test.mjs
Dockerfile                 nginx:alpine com os arquivos estáticos
docker-compose.yml         porta 8080
nginx.conf                 gzip e cache
```

O nginx comprime JSON, JavaScript e CSS quando o navegador manda `Accept-Encoding: gzip`. O cache é de 5 minutos para HTML, 1 hora para `data/`, 1 dia para `assets/` e 7 dias para `vendor/`.

`tools/test.mjs` é opcional. Com o site no ar:

```bash
cd tools
npm install
node test.mjs
```

Ele usa `playwright-core` e o Chrome em `/usr/bin/google-chrome`. A base padrão é `http://127.0.0.1:8080/`; outra URL entra em `BASE_URL`. Os prints caem em `shots/`, que o git ignora. `tools/check-verde.py` lê esses prints e precisa de `numpy` e `Pillow`.

`tools/dbg.mjs`, `tools/dbg2.mjs` e `tools/overlap.mjs` são checagens soltas da mesma origem. `tools/shoot-current.mjs` fotografa outro servidor, o portal anterior na porta 8787.

## Fontes dos dados

Os números publicados saem de três bases públicas, com sincronização em 13/12/2026:

- **Pagamentos, áreas e favorecidos:** [Portal da Transparência de Paulínia](https://transparencia-paulinia.smarapd.com.br). O período coberto é de 2/1/2026 a 10/12/2026.
- **Processos e contratações ligados a esses pagamentos:** [PNCP](https://pncp.gov.br).
- **Receita usada na comparação** (arrecadado e previsto, janeiro a agosto): SICONFI, RREO do 4º bimestre de 2026.

O rodapé de cada tela repete isso. O link para o portal da Prefeitura é só a fonte dos dados.
