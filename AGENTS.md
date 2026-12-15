# Para um agente de código

O projeto se chama Holofote Público. O site é estático. O pipeline busca, normaliza, confere e grava `data/`. A cidade de exemplo está em `municipios/paulinia.json`. O nome da cidade no site sai dessa config, não do código. Fonte nova não mexe em `pipeline/run.py`.

Clone: `git clone https://github.com/souopablosilva/holofote-publico.git`

## Peças

- `municipios/<id>.json` — cidade, URLs, textos, `fonte.tipo`, limiares, `esperado`.
- `pipeline/adaptadores/<tipo>.py` — uma fonte. O registro lê a pasta e acha `TIPO` + `pagamentos(cfg, raiz)`. Arquivo que começa com `_` é modelo, não entra no registro.
- `pipeline/contrato.py` — campos obrigatórios e a conferência com `esperado`.
- `data/*.json` — o que o HTML lê. Identidade em `data/municipio.json`.

## Contrato do pagamento

`pagamentos(cfg, raiz)` devolve uma lista de dicts. Centavos são `int`. `data` é `AAAAMMDD`. Campos obrigatórios, os de `CAMPOS` em `pipeline/contrato.py`:

`id`, `data`, `bruto`, `descontos`, `liquido`, `doc`, `nome`, `descricao`, `area`, `area_slug`, `bucket`, `tipo`.

`bucket`: `fornecedor`, `folha`, `iprev`, `extra`. `tipo`: `orcamentaria` ou `extraorcamentaria`. Folha e previdência saem dos CNPJs em `documentos` da config, se o adaptador passar pela normalização comum. Função de governo vira `area_slug` por `pipeline/funcoes.py` (tabela nacional).

## Adaptador novo

1. Copie `pipeline/adaptadores/_modelo.py` para `pipeline/adaptadores/<tipo>.py`.
2. Defina `TIPO` igual ao nome que a config vai usar.
3. Implemente `pagamentos(cfg, raiz)`. Leia o que precisar de `cfg["fonte"]`. Cache em `raiz/cache/<id>/`.
4. Copie `municipios/paulinia.json` para `municipios/<cidade>.json`. Troque nome, IBGE, CNPJ, URLs, textos e `fonte`. Ponha `esperado` com os totais que têm de bater.
5. Rode `python3 -m pipeline contrato municipios/<cidade>.json`.
6. Se imprimir `Contrato ok`, rode `python3 -m pipeline municipios/<cidade>.json` e suba o Docker.

Não edite `run.py` nem `registro.py`. Se o arquivo está na pasta e tem `TIPO` e `pagamentos`, o comando já o acha.

A comparação com outras cidades não troca a fonte do município. Vai em `comparacao` na config: `fonte` (em Paulínia, `tce-sp`), a lista `municipios`, os anos e os `tipos` (frases do objeto). O adaptador `tce-sp` só entra por aí.

## Config nova

O mínimo é `id`, `nome`, `exercicio`, `fonte.tipo` e `fonte` com o que o adaptador lê (URL ou arquivo). `exercicios` lista os anos; sem ela, só vale `exercicio`. `esperado.anos` confere o total de cada ano e guarda `fonte`. `eleicoes` marca ano e meses pré-eleição. `grafico_areas.incluir` lista slugs que o gráfico da home precisa mostrar mesmo fora das maiores. `esperado` é opcional no site e obrigatório para saber que o adaptador acabou. `lai.canal` e `lai.url` são o e-SIC ou a ouvidoria: o botão "Pedir explicação" abre essa URL. Sem `lai.url`, a página ainda gera o texto e avisa que o canal não está na config. `site.url`, se existir, vira o endereço absoluto das meta tags Open Graph.

## Como saber que acabou

```bash
python3 -m pipeline contrato municipios/<cidade>.json
```

Saída `Contrato ok` e código 0: esquema e totais de `esperado` bateram. Qualquer campo faltando ou total diferente sai numa linha `- pagamento …: falta o campo obrigatório "…"`. Código 1.

## Testes

```bash
pip install playwright
python3 -m playwright install chromium
python3 -m unittest discover -s testes -t . -v
```

Não usa rede. Fixture e cidade fictícia escrevem `data/` numa pasta temporária. O replay do cache de Paulínia só roda se `cache/paulinia/` já estiver na máquina. O smoke abre o site estático em 390px e 1440px.

## Status de um alerta

A tela não decide se a prefeitura respondeu. Isso fica em `municipios/<cidade>/status-alertas.json`, versionado no repo. Cada item é um alerta que saiu do padrão "em aberto". O id é o da página (`regra-pagamento`) e não muda entre atualizações.

Status:

- `em_aberto` — ainda sem manifestação registrada aqui. É o padrão quando o id não está no arquivo.
- `prefeitura_explicou` — a prefeitura publicou uma resposta. Exige `data`, `nota` e `fonte` (URL http ou https).
- `confirmado` — a explicação, ou a falta dela, sustenta o problema. Exige `data` e `nota`. `fonte` é opcional.
- `descartado` — a pergunta foi respondida e o caso sai do foco. Exige `data` e `nota`.

`data` é `AAAA-MM-DD`. `nota` é uma frase curta, até 280 caracteres. `fonte` é o link da explicação (Diário Oficial, resposta do e-SIC, página oficial).

```json
{
  "versao": 1,
  "itens": [
    {
      "id": "objeto_chamativo-163153",
      "status": "prefeitura_explicou",
      "data": "2026-12-20",
      "nota": "A prefeitura publicou a justificativa do pregão.",
      "fonte": "https://exemplo.invalid/resposta"
    }
  ]
}
```

Depois de editar, sem baixar a fonte de novo:

```bash
python3 -m pipeline.paginas municipios/<cidade>.json
```

O comando regrava `data/status-alertas.json` e as páginas `alertas/<id>.html`. A lista filtra pelo status e a página mostra o selo. Os dois leem o JSON gerado. Regra nova entra na lista e ganha página na próxima geração, sem mudar o HTML da tela. O pipeline completo (`python3 -m pipeline municipios/<cidade>.json`) também regenera as páginas.
