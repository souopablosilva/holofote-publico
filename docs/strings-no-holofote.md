# Strings — No holofote

Texto de toda a área, para o mockup e para a implementação futura. Tratamento por você, sem “senhor” e sem gerúndio de “estar + ndo”. Dinheiro sempre `R$ 1.234,56`. Data de pagamento, por extenso: `28 de abril de 2026`. Data de atualização do site, numérica: `15/12/2026`. “Merece explicação”, nunca “fraude”. A análise aparece como “análise da IA”, sem nome de regra, sem “estatística”, sem “leitura do texto” e sem nota numérica.

O nível é “Atenção alta”, “Atenção média” e “Atenção baixa”. Não repete “holofote”.

| id | onde aparece | texto | observação |
| --- | --- | --- | --- |
| nav.inicio | Menu e barra inferior | Início | Um lugar, um nome |
| nav.explorar | Menu e barra inferior | Explorar | |
| nav.buscar | Menu e barra inferior | Buscar | |
| nav.holofote | Menu, barra inferior, trilha, título da aba da lista | No holofote | Substitui “Atenção”. Duas palavras |
| nav.comparar | Link ao lado do título | Comparar anos | Era “Tendência”. Não entra no menu |
| pagina.titulo | Título da lista, `h1` | No holofote | Igual ao menu |
| pagina.aba | `<title>` da lista | No holofote | A marca fica no cabeçalho, não precisa repetir na aba |
| pagina.apoio | Linha sob o título | Gastos que merecem explicação | Diz a tarefa que o menu só sugere |
| como.rotulo | Bloco sob o título, fechado e aberto | Como classificamos | O toque abre o detalhe. Alvo de 44 px |
| como.curto | As linhas visíveis fechado | Comparamos com o histórico, os preços e cadastros públicos. É um ponto de atenção, não uma acusação. | Com o rótulo, fica em três linhas no celular. O nome “análise da IA” está no texto aberto |
| como.detalhe | Texto aberto | A análise da IA do Holofote compara cada pagamento com o histórico da prefeitura, com preços e com cadastros públicos, como sanções e doações eleitorais. | Sem método, sem nota |
| como.alta | Texto aberto | Atenção alta. O pagamento se distancia bastante do histórico, do preço ou de um cadastro público. | Uma frase |
| como.media | Texto aberto | Atenção média. O afastamento pede explicação e é menor que o da alta. | Uma frase |
| como.baixa | Texto aberto | Atenção baixa. O afastamento é pequeno, e o gasto continua na lista. | Uma frase |
| resumo.contagem | Linha da lista, e a barra quando o filtro zera | 156 gastos. Atualizado em 15/12/2026, com 11 novos esta semana. | Um gasto por pagamento. 178 apontamentos viram 156 cards. Com filtro vazio, a barra diz “0 gastos” |
| ordem | Mesma linha da contagem | Atenção alta primeiro, depois o maior valor. | Ordem padrão, dita por extenso |
| filtro.botao | Barra do celular | Filtrar | Abre a gaveta. Não empurra a lista |
| filtro.titulo | Gaveta | Filtrar | Igual ao botão |
| filtro.fechar | Gaveta | Fechar | |
| filtro.aplicar | Gaveta | Ver 156 gastos | O número acompanha o recorte |
| periodo.rotulo | Filtro | Período | Ano e mês moram aqui. Não há seletor solto no topo |
| periodo.ano | Select de ano | 2026 (até agora) | Ano fechado não leva “até agora” |
| periodo.mes | Select de mês | Ano todo | Depois: Janeiro … Dezembro |
| tipo.rotulo | Filtro | Tipo de gasto | |
| tipo.todos | Opção | Todos os tipos | |
| tipo.opcao | Cada tipo, com a conta | Eventos (34) | A conta é de gastos, um por pagamento. Categoria vazia não aparece |
| nivel.rotulo | Filtro | Nível de atenção | |
| nivel.toda | Opção | Toda a atenção | |
| nivel.alta | Filtro, card e página do gasto | Atenção alta | Ponto terracota. O mesmo texto nos três lugares |
| nivel.media | Filtro, card e página do gasto | Atenção média | Ponto ocre |
| nivel.baixa | Filtro, card e página do gasto | Atenção baixa | Ponto slate |
| ativos.resumo | Barra, sem filtro extra | 2026 · ano todo · todos os tipos · toda a atenção | Uma linha. Palavra inteira, sem corte |
| chip.remover | Chip de filtro ativo | Dívida × | O × tira só aquele filtro |
| chip.limpar | Ao lado dos chips | Limpar tudo | Tira mês, tipo e nível. O ano fica |
| card.tipo | Linha acima do título | Obras | É o tipo de gasto, não o motivo |
| card.titulo | Título do card e da página do gasto | Decoração natalina, incluindo montagem e interligação | Regra em `docs/arquitetura-informacao-atencao.md`, seção “Título do gasto” |
| card.valor | Card e página do gasto | R$ 3.210.362,70 | Sempre com símbolo, ponto de milhar e vírgula |
| card.quando | Card e página do gasto | 28 de abril de 2026 | Data de pagamento por extenso |
| card.status | Card e página do gasto | Pedido em aberto | Ponto slate. Não é botão |
| card.ver | Fim do card | Ver gasto | O card inteiro é o link |
| paginacao | Pé da lista | 1–10 de 156 | |
| paginacao.anterior | Pé da lista | Anterior | Desligado na primeira página |
| paginacao.proxima | Pé da lista | Próxima | |
| trilha.gasto | Página do gasto, três níveis | Início › No holofote › Este gasto | Sem o ano. Dois níveis não ganham trilha |
| trilha.pagamento | Veio do gasto | Início › No holofote › Decoração natalina › Pagamento | O miolo é o objeto, curto |
| gasto.aba | `<title>` da página do gasto | Decoração natalina — No holofote | Objeto primeiro |
| gasto.quanto | Bloco | Quanto | |
| gasto.quem | Bloco | Quem | |
| gasto.quem.acao | Página do gasto | Ver quem recebeu | |
| gasto.quando | Bloco | Quando | |
| gasto.porque | Bloco | Por que merece explicação | Único lugar do motivo |
| gasto.porque.texto | Exemplo da decoração | O texto do portal descreve decoração de Natal, com montagem e interligação, por R$ 3.210.362,70. O objeto não parece essencial para o serviço da prefeitura. | Sem método |
| gasto.porque.fecho | Mesmo bloco | Não é uma conclusão. É um pedido para a prefeitura dizer o que foi contratado e por quê. | |
| gasto.origem | Bloco | De onde vem o dado | |
| gasto.origem.ia | Quando não há cadastro público | Apontado pela análise da IA do Holofote. O pagamento está no Portal da Transparência. | O nome do portal vem da config |
| gasto.origem.cadastro | Quando a prova é o cadastro | Sanção vigente no CEIS. | CEIS, CNEP ou doação do TSE. Não é o título do card |
| gasto.fazer | Bloco | O que fazer | |
| gasto.pedido | Título do pedido | Pedir explicação | |
| gasto.pedido.aviso | Sob o título | Texto da Lei 12.527/2011, pronto para colar no e-SIC. O site não pede nem guarda nome, e-mail ou CPF. | |
| gasto.copiar | Botão | Copiar pedido | |
| gasto.canal | Link | e-SIC da prefeitura | O nome do órgão vem da config |
| gasto.prazo | Linha | A Lei 12.527/2011 dá 20 dias para responder, prorrogáveis por mais 10. | |
| pagamento.gastos | Bloco na ficha | Gastos | |
| pagamento.gasto.intro | Sob o bloco | Este pagamento merece explicação. | |
| vazio.titulo | Lista sem gastos | Nenhum gasto com esses filtros | |
| vazio.texto | Exemplo dívida + média | Em 2026, o gasto de dívida está em atenção alta. Este recorte não tem gasto. Limpar tudo volta aos 156 gastos do ano. | |
| vazio.acao | Botão | Limpar tudo | Igual ao chip |
| estado.carregando | Lista, enquanto os dados chegam | Os gastos vêm agora. | Sem “estamos carregando” |
| estado.erro | Lista, se o dado não abre | Não foi possível abrir os gastos. Tente de novo. | | |
| aviso | Faixa do topo | Projeto independente, não oficial | O link do portal vem ao lado |
| rodape | Pé | Projeto independente, não oficial. Sem vínculo com a prefeitura. | A data de sincronia usa 15/12/2026 |
