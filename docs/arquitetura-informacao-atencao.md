# Arquitetura de informação — atenção e pagamentos

Substitui a versão anterior. Inventário lido no código em dezembro de 2026, não de memória. As tarefas do cidadão estão marcadas como hipótese: ninguém foi entrevistado. O teste de árvore no fim é pré-validação, também sem pessoas.

Fontes: `assets/lib.js` (`chrome`), `index.html`, `home-b-mapa.html`, `home-a-historia.html`, `home-c-sua-parte.html`, `busca.html`, `atencao.html`, `area.html`, `empresa.html`, `pagamento.html`, `tendencia.html`, `pipeline/paginas.py` (`render_alerta`), `pipeline/status_alertas.py`, `data/alertas.json`, `data/pag.json`.

O conceito de “pergunta” (a compra, o valor, quem, o contrato) sai da interface. Filtros: período, tipo de gasto, nível de atenção.

## Decisão vigente

Proposta A. A seção chama **No holofote** no menu, na barra do celular, na trilha, no título da aba e nos links. O título da página é “No holofote”. A linha de apoio é “Gastos que merecem explicação”.

O nível continua **Atenção alta**, **Atenção média** e **Atenção baixa**, o mesmo texto no filtro, no card e no caso. “Atenção” aqui é a força do afastamento. Não repete “holofote”. “Sinal alto” foi deixado de lado: diz menos.

“Tendência” chama **Comparar anos** e não entra no menu.

O ano não tem seletor solto na lista. Ano e mês ficam dentro de Período. A URL leva o ano (`?ano=2026`). A pessoa não precisa ver essa frase.

A lista tem um gasto por pagamento: 156 em 2026, vindos de 178 apontamentos. O segundo motivo do mesmo pagamento fica dentro do gasto. Página de 10. Contagem: atenção alta 95, média 52, baixa 9. Para o morador, o item chama gasto: “Ver gasto”, “156 gastos”, “Este gasto”, “Nenhum gasto com esses filtros”.

O título do card e do gasto é o que foi pago. A regra está em “Título do gasto”, abaixo. O motivo fica só em “Por que merece explicação”.

Abaixo do título, “Como classificamos” ocupa duas ou três linhas e abre o detalhe. Texto em `docs/strings-no-holofote.md`.

## 1. Inventário

Frequência é hipótese de uso, não medição. Item sem tarefa é candidato a corte. Duplicata vai para “juntar”.

| ID | Item | Tipo | Para quem | Tarefa que atende | Frequência | Decisão |
| --- | --- | --- | --- | --- | --- | --- |
| I01 | Início `index.html` | página | Cidadão | Ver no que a prefeitura gastou mais neste ano | Alta | Manter |
| I02 | Menu Início, Explorar, Buscar, No holofote | navegação | Cidadão | Ir ao panorama, ao mapa, à busca ou aos casos | Alta | Manter os quatro. Comparar anos não entra como quinto |
| I03 | Barra inferior (os mesmos quatro) | navegação | Cidadão no celular | A mesma do menu, com o polegar | Alta | Manter |
| I04 | “Ir para o conteúdo” | ajuda | Teclado | Pular o menu | Baixa | Manter |
| I05 | Aviso “projeto independente” + link do portal | ajuda | Cidadão | Saber que o site não é a prefeitura | Alta | Manter |
| I06 | Ano e mês dentro de Período | função | Cidadão | Ver outro exercício ou um mês, sem um segundo seletor no topo | Alta | Juntar no filtro Período. A URL guarda o ano |
| I07 | Link Tendência, ao lado do ano | página `tendencia.html` | Cidadão | Ver o que mudou desde o ano passado | Média | Juntar o rótulo a “Comparar anos”. Não criar item de menu |
| I08 | Total do ano e “de cada R$ 100” | dado | Cidadão | Ver a proporção, sem conta por morador | Alta | Manter |
| I09 | Lista de áreas no Início | função | Cidadão | Ver qual área leva mais | Alta | Manter. Atalho para `area.html` |
| I10 | Quem mais recebeu | função | Cidadão | Ver as maiores empresas do ano | Alta | Manter. Atalho para `empresa.html` |
| I11 | Busca no Início + “perguntas prontas” | função | Cidadão | Achar um tema sem abrir o mapa | Média | Juntar com Buscar. O rótulo deixa de ser “pergunta” |
| I12 | Calculadora resumida no Início | função | Cidadão | Comparar um valor com a proporção do gasto | Baixa | Juntar: o Início só aponta para a calculadora |
| I13 | “Novos desta semana” no Início | dado | Cidadão | Ver o que entrou na última atualização | Média | Manter uma linha com a contagem. Não é um filtro de regra |
| I14 | Explorar `home-b-mapa.html` | página | Cidadão | Descer de área para subfunção e para quem recebeu | Média | Manter |
| I15 | Troca “Para onde foi / De onde veio” | função | Cidadão | Ver a função ou a fonte do recurso | Baixa | Manter dentro de Explorar |
| I16 | `home-a-historia.html` | página | Ninguém no menu | Contar a mesma história dos R$ 100 | Baixa | Cortar da navegação. Não está no menu e repete o Início |
| I17 | Calculadora `home-c-sua-parte.html` | página | Cidadão | Fazer a conta inteira de um valor | Baixa | Manter, só a partir do Início |
| I18 | Área `area.html` | página | Cidadão | Ver uma função de governo: quando, quem, maiores pagamentos | Média | Manter. Um lugar: Explorar e a lista do Início apontam para cá |
| I19 | Mês dentro da área | função | Cidadão | Ver um mês daquela área | Média | Manter. É período local, não o filtro da atenção |
| I20 | Folha de pagamentos da área | função | Cidadão | Ver os pagamentos de quem foi tocado | Média | Manter |
| I21 | Buscar `busca.html` | página | Cidadão | Achar pagamento por palavra, nome ou CNPJ | Alta | Manter |
| I22 | Temas prontos da busca | ajuda | Cidadão | Começar por merenda, obra, remédio, sem digitar | Média | Manter. Rótulo: “Temas”, não “perguntas” |
| I23 | No holofote `atencao.html` | página | Cidadão | Ver os gastos que merecem explicação | Alta | Manter como seção própria (proposta A), com este nome |
| I24 | Filtros atuais: novos, severidade, status, camada, regra | função | Cidadão | Reduzir a lista | Alta | Cortar camada e regra. Ficam período, tipo de gasto e nível de atenção |
| I25 | Card do alerta com regra, número de severidade e “abrir o alerta” | função | Cidadão | Escolher um caso | Alta | Juntar num card só: tipo de gasto, título, valor, quem, data, nível, status |
| I26 | Caso `alertas/<id>.html` | página | Cidadão | Entender um caso e pedir explicação | Alta | Juntar: um caso por pagamento, não uma página por regra irmã |
| I27 | “Camadas que dispararam” | dado | Pipeline | Mostrar o método | — | Cortar. Sem tarefa para o cidadão |
| I28 | Severidade numérica | dado | Pipeline | Ordenar por dentro | — | Cortar da tela. Vira o nível de atenção |
| I29 | Pedido de LAI no caso | função | Cidadão | Pedir explicação à prefeitura, sem entregar dado pessoal ao site | Média | Manter, só dentro do caso |
| I30 | Status do pedido | dado | Cidadão | Saber se já há resposta registrada | Baixa | Manter no caso e no card, como texto |
| I31 | Compartilhar e link do caso | função | Cidadão | Guardar ou mandar o caso | Baixa | Manter |
| I32 | Pagamento `pagamento.html?id=` | página | Cidadão | Ler um pagamento: o que, quanto, quem, quando, como, onde | Alta | Manter |
| I33 | “3 perguntas, 3 respostas” | função | Cidadão | Nenhuma tarefa distinta da ficha | — | Cortar. A descrição inteira fica em “O que” |
| I34 | “Como se compara” (região) | dado | Cidadão | Ver se o padrão aparece em outras cidades | Baixa | Manter no pagamento, na área e na empresa. Fora da lista |
| I35 | “Outros pagamentos para o mesmo favorecido” | função | Cidadão | Ver o resto de quem recebeu | Média | Juntar com a página da empresa: aqui só o atalho |
| I36 | “Dados técnicos” | ajuda | Quem confere o portal | Ver natureza, processo, empenho | Baixa | Manter, recolhido |
| I37 | Bloco “Casos” no pagamento | função | Cidadão | Saber se este pagamento merece explicação | Alta | Criar na página real. O mockup já mostra |
| I38 | Empresa `empresa.html` | página | Cidadão | Saber quanto um nome recebeu | Alta | Manter |
| I39 | Contratos no PNCP | dado | Cidadão | Ver a contratação publicada | Média | Manter na empresa |
| I40 | Comparar anos `tendencia.html` | página | Cidadão | Ver a série e quem cresceu | Média | Manter a página. Rótulo “Comparar anos” |
| I41 | Histórico como página | — | — | Nenhuma página com esse nome | — | Não criar. Ano + Comparar anos cobrem |
| I42 | Trilha Início › Buscar › id com ponto de milhar | navegação | Cidadão | Voltar | Média | Juntar o rótulo ao caminho real. Trilha só com 3 níveis ou mais. O id sem ponto |

Não há página chamada histórico. O exercício mora em `municipio.anos` e no seletor. Anos anteriores de alerta são gerados por `pipeline/paginas.py` a partir de `data/anos/`.

## 2. Tarefas do cidadão

Hipótese, nas palavras de quem abre o site. Não são rótulos de menu.

1. Quando quero ver no que a prefeitura gastou mais este ano, quero o total e a lista de áreas.
2. Quando quero saber quanto uma empresa recebeu, quero achar o nome e ver a soma.
3. Quando quero ver os gastos que merecem explicação, quero uma lista de casos, sem acusação.
4. Quando tenho uma palavra, um nome ou um CNPJ, quero achar o pagamento.
5. Quando quero ver o que mudou desde o ano passado, quero comparar os anos.
6. Quando um caso não fecha, quero pedir explicação à prefeitura sem cadastrar meus dados neste site.
7. Quando estou num pagamento, quero saber se ele merece explicação.
8. Quando estou num caso, quero abrir o pagamento e quem recebeu.
9. Quando quero só um tipo de gasto, num mês, com atenção alta, quero filtrar sem perder o ano.
10. Quando a lista zera, quero limpar os filtros e voltar aos casos do ano.

## 3. Esquema de organização

Seis grupos. Sem “Outros”. Cada item tem um lugar principal.

1. **O ano.** Início, total, áreas, quem mais recebeu, calculadora. Lugar do panorama.
2. **Achar.** Buscar, temas prontos, ficha do pagamento. Lugar de quem já tem uma pista.
3. **Merece explicação.** Lista da atenção, caso, pedido, status. Lugar do que pede resposta.
4. **Quem recebeu.** Página da empresa, contratos publicados, os outros pagamentos. Lugar do nome.
5. **Ao longo do tempo.** Seletor de ano e Comparar anos. Lugar da mudança entre exercícios.
6. **De onde vem.** Portal do pagamento, e CEIS, CNEP ou doação do TSE quando o caso se apoia nesse cadastro. O restante foi apontado pela análise da IA do Holofote. Sem nome de método.

Área fica no grupo 1 como destino do panorama e também se abre pelo Explorar. O lugar principal da área é o Explorar; o Início só lista as maiores.

## 4. Rótulos

Um nome por coisa. Uma a três palavras no menu. O mesmo rótulo no menu, no título e na trilha.

| Nome atual | Proposto | Motivo |
| --- | --- | --- |
| Início | Início | Já é a palavra de quem chega |
| Explorar | Explorar | O mapa não é o panorama; o nome separa os dois |
| Buscar | Buscar | A tarefa é achar |
| Atenção | Atenção | A lista não acusa; “alerta” soa alarme |
| Tendência | Comparar anos | “Tendência” não diz que a tarefa é olhar o ano passado |
| O que chama atenção no gasto | O que chama atenção | O título da lista. A trilha diz Atenção › 2026 |
| Este alerta | Este gasto | “Alerta” não volta no caminho |
| Favorecido | Quem recebeu | Palavra do portal, não do cidadão |
| 3 perguntas, 3 respostas | O que | Não é uma pergunta da interface |
| Perguntas prontas | Temas | Tira o conceito de pergunta |
| Severidade / Mais chamativas | Atenção alta | O mesmo rótulo no filtro, no card e no caso |
| Chama atenção (faixa média) | Atenção média | Idem |
| Abaixo de 45, sem nome na tela | Atenção baixa | São poucos; o card não pode ficar sem nível |
| Em aberto | Pedido em aberto | Deixa claro que o status é do pedido |
| Prefeitura explicou | Prefeitura explicou | Já está na língua de quem lê |
| Confirmado como problema | Explicação insuficiente | “Problema” soa sentença. Não é “fraude” |
| Descartado | Fora da lista | Continua registrado, sem tom de acusação |
| Camada / Regra / IA / Estatística | Análise da IA | O método não aparece. Cadastro público, quando for a prova, entra como fonte |
| Ver N pagamentos | Ver gasto | O destaque do Início abre um gasto |
| Pagamento 163.153 | Pagamento 163153 | O id não leva ponto |
| Dados de origem | De onde vem o dado | Inclui o portal e, se houver, o cadastro |
| Como se compara | Outras cidades | Diz o que a pessoa vai ver |

Menu, título e trilha da atenção usam “Atenção”. O caso usa “Este caso”. O pagamento usa “Pagamento”.

## 5. Navegação

**Global.** Quatro destinos, no menu de cima e na barra de baixo: Início, Explorar, Buscar, Atenção. No celular a barra tem quatro itens, dentro da faixa de três a cinco. Comparar anos não é o quinto: fica ao lado do ano, em toda página, e numa seção do Início.

**Local.** Na atenção, os três filtros. Na área, o mês e a subfunção. Na empresa, o campo que filtra a descrição. Na busca, o texto e os temas.

**Contextual.** Caso, pagamento e empresa se apontam. O pagamento mostra o caso quando existe. O caso mostra o pagamento e quem recebeu. A empresa lista os casos daquele nome. Comparar anos aponta para a empresa que cresceu e para a atenção daquele ano.

**Trilha.** Só com três níveis ou mais. Início › Atenção › 2026. Início › Atenção › 2026 › Este caso. Início › Explorar › Saúde. Dois níveis não ganham trilha.

**URL.** A tela está no caminho: `/atencao`, `/casos/2026/<id>`, `/pagamento?id=`, `/empresa?doc=`. O ano vai na query ou no caminho, e em todo link interno. Filtros da atenção vão na query: `mes`, `tipo`, `nivel`. Trocar o ano não reescreve um caso de outro ano; oferece Comparar anos e a lista daquele ano.

## 6. Filtros da atenção

Três, e só estes.

1. **Período.** O ano já está no caminho e no seletor. Dentro do ano, o mês (Ano todo, janeiro … dezembro). Trimestre caberia, mas o ano de 2026 tem caso em todo mês e dezembro concentra 24. O mês distingue isso. A barra do celular não lista os doze: eles ficam no select da folha.
2. **Tipo de gasto.** Categoria do que foi pago, não uma pergunta. Nomes curtos. Nada fixo de uma cidade: a regra lê o elemento da despesa (código nacional) e, no coringa, a descrição com um vocabulário geral e depois a função de governo.
3. **Nível de atenção.** Os mesmos rótulos no filtro, no card e no caso.

**Como o tipo sai dos campos.** Ordem fixa. Não usa nome de prefeitura, fornecedor nem valor.

O elemento é o trecho `d.d.dd.DD` de `nat` (natureza / elemento). Os dois últimos dígitos:

| Dígitos | Categoria | O que o código nomeia |
| --- | --- | --- |
| 30 | Materiais | Material de consumo |
| 32 | Distribuição | Material, bem ou serviço para distribuição gratuita |
| 35 | Consultoria | Serviços de consultoria |
| 40 | Tecnologia | Serviços de tecnologia da informação |
| 51 | Obras | Obras e instalações |
| 52 | Equipamentos | Equipamentos e material permanente |
| 18 | Bolsas | Auxílio financeiro a estudante |
| 71 | Dívida | Principal da dívida contratual |

39, 36 e 37 são “outros serviços de terceiros”. O código não diz o que foi comprado. Aí a descrição é lida, na primeira chave que casar, com esta lista geral:

| Categoria | Chaves na descrição, sem acento |
| --- | --- |
| Eventos | show, apresenta, artist, decora, natal, palco, tenda, espetac, festival, atrac, sonoriz, ecad, infla, brinquedo, campeonato, e-sport |
| Alimentação | buffet, coffee, coffe |
| Locação de imóvel | locacao de imovel, locacao do imovel, locacao de imoveis |
| Limpeza | limpeza, lavanderia |
| Obras | demoli, construc, reforma, manutenc, conserva, revitaliz |
| Transporte | transporte coletivo, transporte escolar |

Se nada casa e a função é Saúde, Educação ou Transporte, a categoria é essa função. O resto do coringa cai em Serviços.

Consultoria está na regra e não aparece no filtro de 2026: zero casos. Categoria vazia não vira opção.

**Casos de 2026 em cada categoria** (178 apontamentos, um item de `data/alertas.json`). A lista junta os do mesmo pagamento e mostra 156. O filtro do mockup usa essa conta: Eventos 34, Materiais 32, Obras 15, Distribuição 15, Serviços 14, Educação 7, Equipamentos 7, Alimentação 7, Saúde 6, Locação de imóvel 5, Transporte 5, Limpeza 4, Tecnologia 3, Dívida 1, Bolsas 1. A tabela abaixo é a dos 178, antes de juntar:

| Categoria | Casos |
| --- | --- |
| Eventos | 43 |
| Materiais | 34 |
| Obras | 17 |
| Distribuição | 17 |
| Serviços | 15 |
| Alimentação | 10 |
| Equipamentos | 8 |
| Saúde | 7 |
| Educação | 7 |
| Locação de imóvel | 6 |
| Transporte | 5 |
| Limpeza | 4 |
| Tecnologia | 3 |
| Dívida | 1 |
| Bolsas | 1 |

**Nível.** O arquivo traz `faixas.alta = 70` e `faixas.media = 45`. Rótulos:

| Rótulo | Regra | Casos em 2026 |
| --- | --- | --- |
| Atenção alta | severidade ≥ 70 | 106 |
| Atenção média | 45 ≤ severidade < 70 | 63 |
| Atenção baixa | severidade < 45 | 9 |

Ponto terracota na alta, ocre na média, slate na baixa. Não é botão.

**Celular.** Os três selects lado a lado cortam o nome do tipo. A lista usa uma barra de uma linha: botão “Filtrar” e o resumo “2026 · ano todo · todos os tipos · toda a atenção”. A folha abre por cima e não empurra a lista. No desktop, os três selects ficam na página e a lista é grade de três colunas.

**Chips.** Filtro que não é o padrão vira chip removível, na mesma linha, com no mínimo 44 px. “Limpar tudo” tira mês, tipo e nível. O ano fica. A contagem fica na mesma barra (“156 gastos” ou “0 gastos”).

**Ordem padrão.** Atenção alta primeiro. Dentro do mesmo nível, o maior valor. Empate, a data mais recente. A frase aparece na lista.

**Zero.** “Nenhum gasto com esses filtros.” O exemplo do mockup é Dívida com Atenção média: o único gasto de dívida em 2026 está na alta. “Limpar tudo” devolve os 156.

O “por que merece explicação” fica só na página do caso. A linha acima do título, no card e no caso, é o tipo de gasto (Eventos, Obras, Distribuição).

## 7. Três propostas

### A — Atenção no menu

A atenção é um dos quatro destinos. O caso é página própria. Pagamento e empresa continuam no lugar de achar e de quem recebeu.

```mermaid
flowchart TD
  site[Site]
  site --> inicio[Início]
  site --> explorar[Explorar]
  site --> buscar[Buscar]
  site --> atencao[Atenção]
  inicio --> area[Área]
  inicio --> comparar[Comparar anos]
  inicio --> calc[Calculadora]
  explorar --> area
  area --> pagamento[Pagamento]
  area --> empresa[Empresa]
  buscar --> pagamento
  buscar --> empresa
  atencao --> caso[Caso]
  caso --> pagamento
  caso --> empresa
  caso --> pedido[Pedido]
  pagamento --> caso
  pagamento --> empresa
  empresa --> pagamento
  empresa --> caso
  comparar --> atencao
  comparar --> empresa
```

### B — Atenção como camada em Gastos

O menu perde Atenção. Explorar vira Gastos e ganha uma camada “Merece explicação” sobre os mesmos pagamentos. O pedido mora na ficha do pagamento. Não há página de caso.

```mermaid
flowchart TD
  site[Site]
  site --> inicio[Início]
  site --> gastos[Gastos]
  site --> buscar[Buscar]
  inicio --> comparar[Comparar anos]
  inicio --> calc[Calculadora]
  gastos --> mapa[Mapa]
  gastos --> camada[Merece explicação]
  mapa --> area[Área]
  area --> pagamento[Pagamento]
  area --> empresa[Empresa]
  camada --> pagamento
  pagamento --> empresa
  pagamento --> pedido[Pedido]
  buscar --> pagamento
  buscar --> empresa
  empresa --> pagamento
  comparar --> gastos
```

### C — Quem recebeu como eixo

O menu é Início, Quem recebeu, Buscar. O caso nasce na empresa. A área continua no Início, sem mapa próprio no menu.

```mermaid
flowchart TD
  site[Site]
  site --> inicio[Início]
  site --> quem[Quem recebeu]
  site --> buscar[Buscar]
  inicio --> area[Área]
  inicio --> comparar[Comparar anos]
  quem --> empresa[Empresa]
  empresa --> pagamento[Pagamento]
  empresa --> caso[Caso]
  area --> pagamento
  buscar --> empresa
  buscar --> pagamento
  caso --> pedido[Pedido]
  caso --> pagamento
  pagamento --> empresa
  comparar --> quem
```

### Comparação

Cliques a partir do menu, com o ano já escolhido. “Some” é o que deixa de ter lugar próprio.

| | A Atenção no menu | B Camada em Gastos | C Eixo em quem recebeu |
| --- | --- | --- | --- |
| Ver no que gastou mais | 1, Início | 1, Início | 1, Início |
| Quanto uma empresa recebeu | 1, Buscar, e digitar | 1, Buscar, e digitar | 1, Quem recebeu |
| Ver o que merece explicação | 1, Atenção | 2, Gastos e a camada | 2, Quem recebeu e um filtro |
| Achar merenda | 1, Buscar | 1, Buscar | 1, Buscar |
| O que mudou desde o ano passado | 1, Comparar anos | 1, Comparar anos | 1, Comparar anos |
| Pedir explicação | 2, Atenção e o caso | 2, Gastos e o pagamento | 3, Quem recebeu, a empresa e o caso |
| Do pagamento para o caso | 1, no próprio pagamento | 0, já é a ficha | 1, volta para a empresa |
| Filtrar obras, março, atenção alta | 1, Atenção, e a folha | 2, Gastos, a camada e a folha | Não cabe: a empresa mistura tipos |
| Ambiguidade | Início e Explorar os dois mostram área | “Gastos” pode ser o mapa ou a lista de casos | “Quem recebeu” não é “o que foi comprado” |
| O que some | A página por regra | A página de caso | Explorar e a lista de casos |
| Risco | A pessoa não acha Comparar anos se o link ficar escondido | O caso se perde no meio de todos os pagamentos | Decoração, obra e remédio ficam subordinados ao nome de quem recebeu |

## 8. Teste de árvore

Pré-validação. Nenhuma pessoa participou. O enunciado não usa o rótulo da resposta. “Primeiro clique” é o primeiro controle global ou, se a pessoa já está na ficha, o primeiro controle daquela tela. Onde a primeira rodada errou, o rótulo foi ajustado e a linha foi refeita.

Tarefas:

| # | Enunciado | Resposta correta |
| --- | --- | --- |
| T1 | Ver no que a prefeitura gastou mais este ano | Início, lista de áreas |
| T2 | Saber a soma que um nome recebeu | Buscar, ou Quem recebeu na C |
| T3 | Ver gastos que pedem uma explicação da prefeitura | Lista de casos |
| T4 | Achar o pagamento da merenda | Buscar |
| T5 | Ver o que mudou desde o ano passado | Comparar anos |
| T6 | Pedir um texto à prefeitura sobre um gasto, sem cadastro neste site | Pedido dentro do caso |
| T7 | Nesta ficha de pagamento, saber se merece explicação | Bloco do caso na ficha |
| T8 | Deste caso, abrir o pagamento e quem recebeu | Links do caso |
| T9 | Só obras, em março, com atenção alta | Filtros da lista de casos |
| T10 | A lista ficou vazia | Limpar tudo |

### Proposta A

Primeira rodada: T5 errou. O link chamava “Tendência”, e o primeiro clique foi o seletor de ano. Correção: o link passa a “Comparar anos”, ao lado do ano e numa seção do Início. T6 hesitou: o menu não diz “pedir”. Não virou item novo. A lista diz que o pedido está no caso.

| Tarefa | Primeiro clique | Rota | Acertou? | Hesitação |
| --- | --- | --- | --- | --- |
| T1 | Início | Início › áreas | Sim | Nenhuma |
| T2 | Buscar | Buscar › empresa | Sim | Baixa: o ranking do Início só tem as dez maiores |
| T3 | Atenção | Atenção | Sim | Nenhuma |
| T4 | Buscar | Buscar | Sim | Nenhuma |
| T5 | Comparar anos | Comparar anos | Sim, depois da correção | Baixa |
| T6 | Atenção | Atenção › caso › pedido | Sim | Média: “pedir” não está no menu |
| T7 | Casos, na ficha | Pagamento › caso | Sim | Nenhuma, se o bloco existir |
| T8 | Pagamento, no caso | Caso › pagamento | Sim | Nenhuma |
| T9 | Atenção | Atenção, folha, obras, março, alta | Sim | Baixa |
| T10 | Limpar tudo | Volta aos 178 | Sim | Nenhuma |

### Proposta B

Primeira rodada: T3 errou. “Gastos” foi lido como o mapa, e o primeiro clique foi Início. Correção: a camada “Merece explicação” fica no topo de Gastos, visível sem rolar. T9 continua com um clique a mais.

| Tarefa | Primeiro clique | Rota | Acertou? | Hesitação |
| --- | --- | --- | --- | --- |
| T1 | Início | Início › áreas | Sim | Média: Início e Gastos os dois falam de gasto |
| T2 | Buscar | Buscar › empresa | Sim | Baixa |
| T3 | Gastos | Gastos › camada | Sim, depois da correção | Alta |
| T4 | Buscar | Buscar | Sim | Nenhuma |
| T5 | Comparar anos | Comparar anos | Sim | Baixa |
| T6 | Gastos | Gastos › pagamento › pedido | Sim | Alta: o pedido não tem página |
| T7 | Já está na ficha | A camada na própria ficha | Sim | Nenhuma |
| T8 | — | Não há página de caso | Não | O caminho de volta não existe |
| T9 | Gastos | Camada e filtros | Sim | Alta |
| T10 | Limpar tudo | Volta à camada | Sim | Nenhuma |

T8 não tem correção dentro desta proposta: sem página de caso, a tarefa não tem rota. Por isso B não fecha.

### Proposta C

Primeira rodada: T3 e T9 erraram. Um filtro “com caso” em Quem recebeu não responde “o que foi comprado”. Correção tentada: o Início ganha “O que merece explicação”, abrindo a lista de empresas que têm caso. T9 continua falho, porque obras e março não são atributos da empresa.

| Tarefa | Primeiro clique | Rota | Acertou? | Hesitação |
| --- | --- | --- | --- | --- |
| T1 | Início | Início › áreas | Sim | Baixa |
| T2 | Quem recebeu | Quem recebeu › empresa | Sim | Nenhuma |
| T3 | Início | Início › empresas com caso | Sim, depois da correção | Alta |
| T4 | Buscar | Buscar | Sim | Nenhuma |
| T5 | Comparar anos | Comparar anos › quem | Sim | Baixa |
| T6 | Início | Empresa › caso › pedido | Sim | Alta: três passos |
| T7 | Empresa, na ficha | Pagamento › empresa › caso | Sim | Média |
| T8 | Pagamento, no caso | Caso › pagamento | Sim | Nenhuma |
| T9 | Quem recebeu | Sem filtro de tipo e mês | Não | A correção não cria esse filtro sem desfazer o eixo |
| T10 | Limpar tudo | Volta à lista de nomes | Sim | O zero é de nomes, não de casos |

## Recomendação

A proposta A. A tarefa “ver o que merece explicação” tem um destino no menu, e o filtro de tipo de gasto cabe nessa lista. B esconde o caso dentro de todos os pagamentos e elimina a página de onde se volta para o pagamento. C acerta “quanto a empresa recebeu” e erra “só as obras de março”.

Ajuste que a primeira rodada exigiu, e que vale nas três: o link chama “Comparar anos”, não “Tendência”.

## Título do gasto

O título do card e do caso é o objeto do pagamento. Nunca é o motivo. “Sanção vigente no CEIS” e “MEI acima do teto” não entram no título. O motivo fica em “Por que merece explicação”.

A regra lê o campo `desc` do pagamento. Não lê `porque` nem o nome da regra. Vale para qualquer município.

1. Se a descrição traz vários itens separados por ` | `, usa o primeiro.
2. Tira, do começo, um prefixo administrativo. A comparação é sem acento e em minúsculas, nesta ordem: “contratação de empresa especializada para a realização da”, “contratação de empresa especializada para a realização de”, “contratação de empresa especializada em”, “contratação de empresa especializada para”, “contratação de empresa ou consórcio de empresas especializadas para”, “contratação de empresa ou consórcio de empresas para”, “contratação de empresa para prestação de serviços de”, “contratação de empresa para”, “pagamento referente a”, “despesa com”.
3. A primeira letra fica maiúscula e o resto minúsculo. Erro de grafia do portal permanece (`limpezade`, `paraamar`, `remocao`).
4. Se passar de 64 caracteres, corta no último espaço antes do limite.
5. Tira do fim uma palavra miúda (`e`, `de`, `da`, `do`, `das`, `dos`, `em`, `para`, `com`, `a`, `o`, `na`, `no`, `que`, `ao`) e um parêntese que tenha ficado aberto.

Exemplos em 2026:

| Pagamento | Título |
| --- | --- |
| Decoração da Estelar | Decoração natalina, incluindo montagem e interligação |
| Remédio da ILG, com sanção no CEIS | Cloreto de potássio 600 mg, comprimido de liberação prolongada |
| Livro da MEI | Livro paradidático de título “mira, a cadela que nasceu paraamar” |

A sanção e o teto do MEI aparecem só no bloco do motivo. CEIS e TSE, quando forem a prova, continuam em “De onde vem o dado”.

## Teste de árvore de novo, com “No holofote”

Pré-validação, sem pessoas. Mesmas dez tarefas. Estrutura A. O menu diz “No holofote”. “Comparar anos” já está corrigido.

| Tarefa | Primeiro clique | Acertou? | Hesitação da metáfora |
| --- | --- | --- | --- |
| T1 Ver no que a prefeitura gastou mais | Início | Sim | Nenhuma |
| T2 Soma que um nome recebeu | Buscar | Sim | Nenhuma |
| T3 Gastos que merecem explicação | Início, depois No holofote | Sim na segunda | Alta. “No holofote” não diz “gastos” nem “explicação”. A linha de apoio só aparece depois do clique |
| T4 Achar o pagamento da merenda | Buscar | Sim | Nenhuma |
| T5 O que mudou desde o ano passado | Comparar anos | Sim | Nenhuma |
| T6 Pedir um texto à prefeitura | No holofote | Sim | Média. “Pedir” continua dentro do caso |
| T7 Nesta ficha, saber se merece explicação | Casos, na ficha | Sim | Nenhuma |
| T8 Deste caso, abrir o pagamento | Pagamento, no caso | Sim | Nenhuma |
| T9 Só obras, em março, com atenção alta | No holofote | Sim | Média, a mesma da T3, porque a lista é o mesmo destino |
| T10 A lista ficou vazia | Limpar tudo | Sim | Nenhuma |

Tarefa extra, no mesmo método: “ver o que pode estar errado nos gastos”. Primeiro clique: No holofote. Acertou. Hesitação alta. A metáfora de palco sugere “o que está em evidência”, que é o mais perto de “errado” sem usar essa palavra. O texto da seção não diz “errado” nem “fraude”. Diz que é uma pergunta, não uma acusação.

A metáfora custa um clique na primeira visita de quem busca “explicação”. Não muda a estrutura: o destino continua único. O Início aponta para a seção com as palavras “Gastos que merecem explicação”, para a segunda visita não repetir a hesitação.
