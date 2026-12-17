# Experimento: 4ª camada de anomalia (ML não supervisionado)

Branch: `experimento/anomalia-ml`. Código e dependências isolados em `experimentos/anomalia/` (venv local; pipeline principal continua só com biblioteca padrão). **Nada** deste experimento altera o site, as telas ou os JSON publicados em `data/`.

Fonte dos pagamentos: `data/anos/<ano>/pag.json` (nível de pagamento já empacotado pelo pipeline). Não foi necessário rebuscar a API SMARAPD: o detalhe (bucket, família, natureza, valor) já está nos JSON.

Como reproduzir: ver `README.md` nesta pasta. Artefatos: `saida/top30.csv`, `saida/top100.csv`, `saida/meta.json`.

---

## 1. Base de pagamentos (fornecedores)

Filtro: `bucket == fornecedor` e `bruto > 0` (exclui folha, previdência/iprev e extraorçamentário).

| Ano | Total no JSON | Fornecedor (bruto > 0) | Folha | Iprev | Extra | Período | Calendário completo? |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 2021 | 25.067 | 22.034 | 0 | 882 | 1.032 | 04/01–31/12 | sim |
| 2022 | 26.126 | 17.866 | 5.044 | 1.148 | 1.360 | 04/01–31/12 | sim |
| 2023 | 27.187 | 16.543 | 7.579 | 995 | 1.378 | 02/01–29/12 | sim |
| 2024 | 29.443 | 18.496 | 8.061 | 967 | 1.440 | 02/01–31/12 | sim |
| 2025 | 33.706 | 18.864 | 8.720 | 983 | 4.969 | 02/01–31/12 | sim |
| 2026 | 28.093 | 17.523 | 6.647 | 1.217 | 2.519 | 02/01–10/12 | **não** (ano em curso) |

**Incompletudes / ressalvas**

- **2026** termina em **10/12/2026** — exercício incompleto (esperado).
- **2021** não tem bucket `folha` (0 registros). Há **6.410** pagamentos `fornecedor` com natureza `3.1.*` (pessoal) ainda nessa base; a partir de 2022 a folha aparece no bucket próprio. O experimento **não** reclassificou 2021: usou o bucket publicado.
- União 2021–2026 (fornecedor, bruto > 0): **111.326** pagamentos. Treino 2021–2025: **93.803**. Teste 2026: **17.523**.
- Cache CNPJ (`cache/cnpj/`): **0** arquivos neste ambiente → features cadastrais ficaram vazias (`tem_cnpj_cache = 0`).

---

## 2. Features (sem vazamento temporal)

Processamento em ordem `(data, id)`. Histórico do fornecedor e medianas de `(elemento, área)` usam **só** pagamentos anteriores.

| Grupo | Features |
| --- | --- |
| Valor | `log_valor` = log1p(valor em R$) |
| Classificação | área, subfunção, elemento (código da natureza), família agrupada (dispensa / inexigibilidade / licitação / outro) — frequências de área/sub/elemento **ajustadas só no treino** |
| Tempo | mês, dia da semana |
| Fornecedor | idade na base (dias), nº de pagamentos anteriores, total anterior (log), razão valor/mediana do fornecedor (em log1p na matriz), nº de pagamentos anteriores com valor ±25% (`forn_n_similares`, só para filtro) |
| Par | razão valor/mediana do mesmo elemento+área (log1p na matriz) |
| CNPJ | idade / MEI se houver cache (aqui: ausente) |

Testes unitários da montagem: `testes/test_anomalia_features.py` (sem rede, sem scikit-learn).

---

## 3. Modelos

- **Isolation Forest** (`n_estimators=200`, `contamination='auto'`), treinado em 2021–2025, pontua 2026. Features escaladas com `RobustScaler`.
- **Z-score robusto** (mediana/MAD no treino, média dos \|z\| por linha) como baseline simples.
- **LOF** (`novelty=True`, 35 vizinhos), treino subamostrado em **25.000** linhas por custo.

Scores maiores = mais anômalo. Ranking principal = Isolation Forest.

### Concordância (top 30)

| Comparação | Sobreposição |
| --- | ---: |
| IF filtrado ∩ z-score filtrado (top 30) | **13** / 30 |
| IF filtrado ∩ LOF filtrado (top 30) | **1** / 30 |
| IF bruto ∩ z-score bruto (top 30) | ver `meta.json` (`overlap_top30_bruto_z`) |

O LOF discorda quase por completo do IF neste recorte: útil como contraste, não como segundo voto estável com a subamostra usada.

Features com maior desvio médio \|z\| no teste 2026 (proxy de importância global): `forn_n_anteriores`, `freq_elemento`, `forn_idade_dias`, `freq_area`, razões log de mediana, `log_valor`.

---

## 4. Ruído óbvio e filtros

O **top 30 bruto** do Isolation Forest é **30/30** concessionária/órgão (CPFL, SABESP, INSS…): valores mensais altos frente à mediana do fornecedor (cheia de faturas pequenas).

Filtros aplicados **depois** da pontuação, só para a lista de revisão (`top30.csv` / `top100.csv`):

1. `orgao_ou_concessionaria` — mesma família de `excluir_nome` do pipeline (CPFL, SABESP, tribunais, fundos, telecom…).
2. `utilidade_ou_folha_textual` — descrição com energia, água/esgoto, telefone, rateio, bolsa educação…
3. `parcela_recorrente` — ≥ 3 pagamentos anteriores do mesmo fornecedor com valor ±25%, ou (n≥6 e razão≈1).
4. `valor_baixo` — bruto &lt; R$ 5.000 (evita “anomalia” de R$ 0,04).

Após filtros: **1.681** pagamentos de 2026 restantes (de 17.523). Marcados como ruído: **15.842**.

Os CSVs pedidos pelo experimento são o **ranking filtrado**. O bruto está em `saida/top30_bruto.csv` / `top30_bruto_revisao.json`.

---

## 5. Cruzamento com `data/alertas.json`

Alertas publicados: **178** itens → **156** `pagamento_id` únicos (2026).

| Lista | Já estavam em alerta | Não estavam |
| --- | ---: | ---: |
| Top 30 filtrado (IF) | **6** / 30 | **24** |
| Top 100 filtrado (IF) | **17** / 100 | **83** |
| Top 30 bruto (só ruído) | 0 / 30 | 30 |

### Já pegos no top 30 filtrado

| id | Regras no alerta |
| --- | --- |
| 176942 | crescimento_repentino |
| 175283 | empresa_punida |
| 188080 | empresa_punida, pico_dezembro |
| 169174 | ia_objeto, objeto_chamativo |
| 169458 | ia_objeto |
| 174899 | empresa_punida, acima_da_mediana |

### Não estavam no top 30 (24 ids)

`188149`, `171393`, `187280`, `188364`, `170532`, `186173`, `160969`, `175321`, `186523`, `185628`, `179299`, `187351`, `164457`, `179916`, `180756`, `164177`, `170566`, `165570`, `169049`, `171382`, `172810`, `179084`, `162991`, `188350`

Lista completa dos 83 novos do top 100: coluna `ja_alerta=0` em `saida/top100.csv` (também `top100_ids_novos` em `meta.json`).

---

## 6. Top 30 filtrado — explicação e revisão manual

Colunas: ver `saida/top30.csv`. Frase sempre no tom “merece explicação”, nunca “fraude”.

Legenda da revisão: **interessante** = vale olhar de perto; **explicável/normal** = padrão esperado (medicamento caro em pregão, aluguel, convênio); **duvidoso** = combinação estranha o bastante para pedir mais contexto (sem acusar).

| # | id | Valor (R$) | Fornecedor (resumo) | O que pesou | Revisão |
| ---: | ---: | ---: | --- | --- | --- |
| 1 | 188149 | 46.980 | ALACER — equipamento urodinâmico (1º pagamento, inexig.) | elemento raro; sem histórico; razão vs elemento+área | **interessante** |
| 2 | 176942 | 763.000 | NUTRIPORT — Diacereína (já alerta) | razão vs mediana do fornecedor; elemento | **interessante** |
| 3 | 175283 | 276.201 | PRIOM — motor serra óssea (já alerta) | razão vs fornecedor; elemento equipamento | **interessante** |
| 4 | 171393 | 654.000 | NUTRIPORT — Diacereína (outro lote) | mesma assinatura do #2 | **explicável/normal** (compra de medicamento em pregão; repetição de padrão) |
| 5 | 187280 | 47.000 | TALKER — avental descartável (dispensa) | razão vs mediana do fornecedor | **explicável/normal** (material; ver filtro de repetição TALKER) |
| 6 | 188364 | 33.060 | TALKER — avental | razão + idade na base | **explicável/normal** |
| 7 | 188080 | 658.219 | ILG — hormônios/medicamentos (já alerta) | elemento + razão fornecedor | **interessante** |
| 8 | 170532 | 175.560 | Rioclarense — medicamentos (pregão) | elemento + razão | **explicável/normal** |
| 9 | 186173 | 56.202 | TALKER — avental | razão fornecedor | **explicável/normal** |
| 10 | 160969 | 405.650 | FUTURA — Paliperidona (pregão) | razões altas (medicamento de alto custo) | **explicável/normal** |
| 11 | 169174 | 600.000 | EVOLUTION — show artístico (já alerta) | 1º pagamento; razão elemento+área; valor | **interessante** |
| 12 | 175321 | 600.933 | FUTURA — Paliperidona | razões | **explicável/normal** |
| 13 | 186523 | 53.998 | TALKER — avental | razão | **explicável/normal** |
| 14 | 185628 | 70.000 | MS CORTELLA — palestrante (inexig., 1º) | sem histórico; razão elemento+área | **interessante** |
| 15 | 179299 | 227.375 | ELETROARTH — mobiliário/fechaduras (pregão, 1º) | elemento raro; 1º pagamento | **explicável/normal** |
| 16 | 187351 | 215.628 | NUNESFARMA — carbonato de cálcio | elemento + razão | **explicável/normal** |
| 17 | 169458 | 50.000 | Instituto Labrizza — carreta da beleza (já alerta) | 1º pagamento; razão | **interessante** |
| 18 | 164457 | 789.420 | FUNAP — uniformes (dispensa, 1º) | valor alto; 1º na base; razão elemento+área | **interessante** |
| 19 | 174899 | 441.521 | ILG — medicamentos (já alerta) | elemento + razão | **interessante** |
| 20 | 179916 | 1.276.160 | FESP — plano municipal de habitação (dispensa) | valor + razão elemento+área | **interessante** / **duvidoso** (alto e por dispensa — pedir o processo) |
| 21 | 180756 | 25.000 | Vera Lúcia — locação CAPS | 1º pagamento; classificação | **explicável/normal** (aluguel) |
| 22 | 164177 | 78.935 | MULT MED — máscaras CPAP | razão vs fornecedor | **explicável/normal** |
| 23 | 170566 | 281.316 | FUTURA — Nintedanibe | razões (alto custo) | **explicável/normal** |
| 24 | 165570 | 20.000 | Operador Nacional RI Digital — fatura convênio | razão vs mediana do fornecedor | **explicável/normal** |
| 25 | 169049 | 327.124 | FUTURA — Paliperidona | razões | **explicável/normal** |
| 26 | 171382 | 133.515 | Maria Alice — betaína (medicamento) | razão / classificação | **explicável/normal** |
| 27 | 172810 | 40.845 | INOVE — treinamento/capacitação | (features de raridade/razão) | **interessante** |
| 28 | 179084 | 150.000 | SISNAC — unitarização de medicamentos | valor + classificação | **interessante** |
| 29 | 162991 | 20.940 | MATRIX — implantação/treinamento sistema | 1º / classificação | **explicável/normal** |
| 30 | 188350 | 21.250 | Mercúrio — capa de chuva | classificação / razão | **explicável/normal** |

Contagem da revisão (julgamento humano sobre esta lista): **interessante** ≈ 11; **explicável/normal** ≈ 18; **duvidoso** ≈ 1 (FESP habitação, sobreposição com “interessante”).

---

## 7. Filtros adicionais sugeridos (próxima rodada)

1. **Já cobertos neste experimento:** concessionária/órgão, utilidade textual, parcela ±25%, piso R$ 5.000.
2. **Deduplicar por fornecedor+descrição normalizada** no top-N (TALKER e FUTURA repetem o mesmo padrão).
3. **Medicamentos em pregão** com muitas compras anteriores: baixar score ou marcar “lote farmacêutico” (ruído cívico alto, sinal de fraude baixo).
4. **Natureza 3.1.\*** ainda no bucket fornecedor (sobretudo 2021): excluir ou reclassificar antes do treino.
5. **Treinar sem concessionárias** (não só filtrar na saída) para o IF não gastar capacidade nelas.
6. Quando houver `cache/cnpj/`, ligar idade/MEI/CNAE — hoje a matriz ignora esse eixo.

---

## 8. Conclusão

A 4ª camada **não supervisionada** sobrepõe pouco os alertas atuais (6/30 e 17/100 no ranking filtrado): ela puxa mais **valor atípico vs histórico do fornecedor/elemento** e **primeiro pagamento**, enquanto as camadas atuais misturam regra, estatística local e IA de descrição.

Sem filtros, o IF vira um detector de **fatura alta de luz/água**. Com os filtros da §4, a lista fica utilizável para revisão, mas ainda mistura medicamento caro legítimo com objetos que “merecem explicação” (show, palestra, plano de habitação por dispensa, FUNAP).

Próximo passo natural (fora do escopo desta entrega): treinar excluindo ruído, deduplicar fornecedor, e só então discutir integração opcional — sem misturar automaticamente na lista pública de alertas.
