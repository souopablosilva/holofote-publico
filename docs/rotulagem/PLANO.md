# Plano — área de rotulagem

Mockups em `mockups/rotulagem/`. Implementação em `rotulagem/` (FastAPI + SQLite).

Experimento ML: `experimentos/anomalia/` (limpezas em `limpeza.py`). Serviço: `python -m rotulagem servir`.

---

## 1. Enquadramento (design de produto)

### Problema

O Isolation Forest do experimento aponta gastos “anômalos”, mas a lista filtrada ainda mistura medicamento caro legítimo, fatura de utilidade e objetos que de fato merecem explicação. Sem rótulos humanos por município, não dá para treinar com supervisão fraca nem medir precisão do top-N.

### Quem usa

| Papel | Faz |
| --- | --- |
| **Admin** da instância | Liga a área (`rotulagem.habilitada`), convida e remove rotuladores, vê progresso, exporta CSV/JSON |
| **Rotulador** | Percorre a fila (~200 gastos), marca Normal / Merece explicação / Não sei, comenta se quiser |

Só quem administra a instância (ou quem ele convidar) rotula. O site público permanece estático e **não** expõe esta área.

### Tarefa principal

Rotular um gasto em menos de um minuto, no celular ou no teclado, **sem ver** a nota do modelo nem se o gasto está no holofote — para não enviesar.

### Fora de escopo (esta rodada)

Implementação do serviço, OAuth, deploy, integração automática dos rótulos na lista pública.

### Critérios de sucesso (produto)

1. Fila clônável: município vem da config (`municipios/<id>.json`), nunca string fixa de cidade no código.
2. Um gasto mostra só fatos do pagamento (objeto, empresa, valor, data, área, modalidade, link).
3. Vários rotuladores no mesmo `pagamento_id`; export traz quem e quando.
4. Admin exporta em um clique para o pipeline ML ler.
5. WCAG 2.2 AA nos fluxos principais (foco visível, alvo ≥44px, contraste, teclado).

### Palavra proibida na UI

Não usar: fraude, caso, pergunta. Tom: “merece explicação” / “normal” / “não sei”.

---

## 2. Benchmark

### Label Studio

- Fila de tarefas + atalhos; rótulo e comentário no mesmo passo.
- Projetos por dataset; papéis admin/annotator.
- **Copiar:** atalhos 1/2/3; progresso “N de M”; export explícito.
- **Evitar:** painel de score do modelo ao lado do rótulo (enviesa).

### Prodigy

- Uma tarefa por tela; “accept / reject / ignore”; ritmo alto no teclado.
- Mistura de exemplos duvidosos e aleatórios.
- **Copiar:** um gasto por vez; Não sei = ignore; fila embaralhada com amostra aleatória.
- **Evitar:** UI densa de NLP; excesso de metadados técnicos.

### Revisão de transações (Nubank / apps financeiros)

- Card com valor em destaque, merchant, data; ações claras Approve / Flag.
- Mobile-first; confirmação rápida.
- **Copiar:** valor nunca quebra linha; botões grandes; sheet no celular se precisar de ajuda.
- **Evitar:** verde de “aprovado” (paleta do portal não usa verde).

### Síntese

| Ideia | Origem | Adotar? |
| --- | --- | --- |
| Um item por tela + atalhos | Prodigy | Sim |
| Mistura topo + amostra | Prodigy / avaliação | Sim (~200) |
| Admin convida annotators | Label Studio | Sim (link que expira) |
| Sem score na tela de rótulo | (anti-bias) | Sim |
| Valor hero + ações | Fintech | Sim |

---

## 3. Fluxo e estados

Cinco estados de um **item da fila** (por município e exercício):

```mermaid
stateDiagram-v2
  [*] --> Pendente: entra na fila
  Pendente --> EmRevisao: rotulador abre
  EmRevisao --> Rotulado: Normal ou Merece explicação
  EmRevisao --> NaoSei: Não sei
  EmRevisao --> Pendente: volta sem salvar
  Rotulado --> ComOpinioes: outro rotulador responde
  NaoSei --> ComOpinioes: outro rotulador responde
  ComOpinioes --> Exportavel: admin exporta
  Rotulado --> Exportavel: admin exporta
  NaoSei --> Exportavel: admin exporta
```

| Estado | Quem vê | Significado |
| --- | --- | --- |
| Pendente | Rotulador (fila) | Ainda não rotulado por este usuário |
| Em revisão | Rotulador | Gasto aberto; ações 1/2/3 |
| Rotulado | Rotulador / admin | Este usuário marcou Normal ou Merece explicação |
| Não sei | Rotulador / admin | Marcado sem decisão; conta para cobertura, não para treino positivo/negativo |
| Com opiniões | Admin | ≥2 rotuladores no mesmo pagamento (concordam ou não) |

Fluxo de sessão (rotulador):

```mermaid
flowchart TD
  A[Entrar] --> B{Fila tem item?}
  B -->|sim| C[Abrir gasto]
  C --> D[Comentário opcional]
  D --> E[Toque no rótulo ou tecla 1/2/3]
  E --> F[Rótulo salvo · Desfazer]
  F -->|Desfazer| C
  F -->|avança| B
  B -->|não| G[Fila concluída]
  C --> H[Erro ao carregar]
  H --> I[Tentar de novo]
  I --> C
```

---

## 4. Arquitetura de informação

### Separação

| Superfície | Onde | Público? |
| --- | --- | --- |
| Site estático | serviço `holofote` (nginx) | Sim |
| Área de rotulagem | serviço `rotulagem` no compose | **Não** — porta só em rede interna / VPN / localhost; nunca link no menu público |

Flag na config do município:

```json
"rotulagem": {
  "habilitada": true,
  "fila_tamanho": 200,
  "fracao_amostra": 0.35,
  "exercicio": 2026
}
```

Município = `id` da config (`paulinia`, etc.). Rótulos e usuários são **scoped** por `municipio_id`.

### Mapa de telas

| Tela | Papel | Conteúdo |
| --- | --- | --- |
| Entrar | ambos | e-mail + senha |
| Fila | rotulador | título, progresso, Começar (0) ou Continuar — sem lista dos próximos |
| Gasto | rotulador | fatos reais + comentário opcional + três rótulos neutros (1/2/3 salva e avança) |
| Progresso | admin | cobertura, concordância, top-30 ∩ Merece explicação (ou vazio até X rótulos) |
| Convidar | admin | e-mail, duração (7/30 dias), Quem tem acesso |
| Exportar | admin | CSV e JSON |
| Vazio | rotulador | fila concluída |
| Erro | ambos | falha de rede/auth |

### O que aparece no gasto (e o que não)

**Mostrar:** objeto (título), empresa/CNPJ, valor (R$), data, área, modalidade/família, link “Abrir gasto” (página pública do pagamento, opcional em nova aba).

**Não mostrar:** score do modelo, ranking, “no holofote”, severidade, regras, análise da IA.

### Inventário (corta / mantém)

| Item | Decisão |
| --- | --- |
| Nota do modelo na UI de rótulo | Cortar |
| Badge holofote | Cortar |
| Comentário livre | Manter (opcional) |
| Histórico dos meus rótulos | Manter (lista curta no progresso pessoal) |
| Chat entre rotuladores | Cortar (v1) |

---

## 5. Arquitetura técnica

### Duas formas (architect)

**Forma A — App mínimo + SQLite (recomendada)**  
Serviço Python (FastAPI ou Flask) no compose, volume `rotulagem.sqlite`, lê `data/` e config do município em modo só-leitura. Sessão por cookie HttpOnly. Export escreve `data/rotulos/<municipio_id>/` ou stream download.

**Forma B — Extensão do pipeline estático**  
Gerar HTML de rotulagem no build. Não serve: precisa auth, escrita concorrente e convites.

**Escolha:** Forma A. Um dono do estado (SQLite), uma API de rótulos, site público intacto.

### Autenticação — comparação

| Critério | Contas locais + convite | Login GitHub |
| --- | --- | --- |
| Custo | Zero | Zero (mas app OAuth) |
| Setup por cidade | Admin cria senha / envia link | Registrar OAuth App (ou GitHub App) por deploy |
| Quem pode entrar | Qualquer e-mail convidado | Só quem tem GitHub |
| Clonagem | Cópia da config + volume | Também precisa credenciais OAuth |
| Revogação | Admin remove usuário | Depende do vínculo GitHub |
| Risco | Senha fraca → política + hash (Argon2/bcrypt) | Escopo OAuth e e-mail privado |

**Recomendação:** contas locais com senha com hash (Argon2id) + **convite por link que expira** (token de uso único, 7 dias padrão). GitHub fica como opção futura se a comunidade de rotuladores já for técnica; não é o padrão do clone municipal.

Bootstrap: primeiro admin via variável de ambiente / comando `rotulagem bootstrap-admin` no container (fora da UI pública).

### Compose (esboço)

```yaml
services:
  holofote:
    # igual ao atual — estático
  rotulagem:
    build: ./rotulagem
    volumes:
      - ./data:/data:ro
      - ./municipios:/municipios:ro
      - rotulos_db:/var/lib/rotulagem
    environment:
      MUNICIPIO_ID: paulinia   # ou lê default da config
      ROTULAGEM_SECRET: "…"
    ports:
      - "127.0.0.1:8090:8090"  # nunca 0.0.0.0 em produção sem proxy auth
```

### Modelo de dados (SQLite)

```text
usuarios
  id INTEGER PK
  municipio_id TEXT NOT NULL
  email TEXT NOT NULL
  nome TEXT NOT NULL
  senha_hash TEXT NOT NULL
  papel TEXT NOT NULL CHECK (papel IN ('admin','rotulador'))
  ativo INTEGER NOT NULL DEFAULT 1
  criado_em TEXT NOT NULL
  UNIQUE (municipio_id, email)

convites
  token TEXT PK
  municipio_id TEXT NOT NULL
  email TEXT NOT NULL
  papel TEXT NOT NULL
  expira_em TEXT NOT NULL
  usado_em TEXT
  criado_por INTEGER REFERENCES usuarios(id)

filas
  id INTEGER PK
  municipio_id TEXT NOT NULL
  exercicio INTEGER NOT NULL
  seed INTEGER NOT NULL
  tamanho INTEGER NOT NULL
  criada_em TEXT NOT NULL
  UNIQUE (municipio_id, exercicio, seed)

fila_itens
  fila_id INTEGER REFERENCES filas(id)
  pagamento_id TEXT NOT NULL
  posicao INTEGER NOT NULL
  origem TEXT NOT NULL CHECK (origem IN ('topo_modelo','amostra'))
  PRIMARY KEY (fila_id, pagamento_id)

rotulos
  id INTEGER PK
  municipio_id TEXT NOT NULL
  pagamento_id TEXT NOT NULL
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id)
  valor TEXT NOT NULL CHECK (valor IN ('normal','merece_explicacao','nao_sei'))
  comentario TEXT
  criado_em TEXT NOT NULL
  atualizado_em TEXT NOT NULL
  UNIQUE (municipio_id, pagamento_id, usuario_id)
```

### Montagem da fila (~200)

1. Carregar ranking do modelo do exercício (após limpezas da §7), top K.
2. Amostra aleatória do restante elegível (seed fixo na `filas.seed`).
3. União sem duplicar `pagamento_id`; embaralhar com o mesmo seed.
4. Fracão amostra configurável (`fracao_amostra`, default 0,35 → ~70 aleatórios + ~130 topo).

### Export (treino)

CSV e JSON com colunas mínimas:

`municipio_id, exercicio, pagamento_id, origem_fila, rotulo, comentario, usuario_id, usuario_email, rotulado_em`

Pipeline ML lê `data/rotulos/<municipio_id>/rotulos.jsonl` (ou path configurável) **depois** do export do admin (ou job que espelha o SQLite). Não grava no volume `data/` publicado no nginx sem passo explícito.

### Como o ML consome

1. Admin exporta ou job `rotulagem exportar`.
2. Script em `experimentos/anomalia/` junta features + rótulos por `pagamento_id`.
3. Métricas: precisão@30 com rótulo `merece_explicacao` como positivo; `nao_sei` fora do denominário de precisão; concordância entre rotuladores (Cohen κ ou % acordo).

---

## 6. Limpeza do ML (mesmo plano)

Com base no RELATORIO §4–§7:

| # | Mudança | Motivo |
| --- | --- | --- |
| 1 | Tirar contas de consumo / concessionária **do treino**, não só do ranking | Top 30 bruto era 30/30 utilidade |
| 2 | Juntar pagamentos repetidos do mesmo contrato (fornecedor + objeto normalizado + proximidade de valor) | TALKER/FUTURA repetem o padrão |
| 3 | Menos peso a medicamento comprado por pregão (elemento farmácia + família licitação + histórico) | Muitos “explicável/normal” no top 30 |
| 4 | Métrica **top 30 ∩ rótulos**: % com maioria `merece_explicacao` (e relatório de discordância) | Substitui revisão manual ad hoc |

Ordem sugerida de PRs futuros: (1) limpeza de features/filtros no experimento → (2) serviço de rotulagem → (3) métrica com rótulos reais.

---

## 7. UX writing — strings (pt-BR)

Dinheiro: `R$ 1.234,56`. Data de pagamento por extenso. CNPJ/valor/data com `nowrap`. Sem “fraude”, “caso”, “pergunta”. Sem gerúndio de “estar + ndo”. Pessoas fictícias nos mockups levam o rótulo **Dados de exemplo**. Nome do município no header vem da config (`nome`), nunca “Município”.

| id | onde | texto |
| --- | --- | --- |
| app.nome | Cabeçalho admin | Rotulagem |
| app.marca | Cabeçalho | Holofote Público |
| app.municipio | Cabeçalho · small | (nome da config, ex. Paulínia) |
| nav.fila | Menu | Fila |
| nav.progresso | Menu admin | Progresso |
| nav.equipe | Menu admin | Equipe |
| nav.voce_admin | Menu admin · texto | Você é admin |
| nav.sair | Menu | Sair |
| entrar.titulo | Login | Entrar na rotulagem |
| entrar.email | Campo | E-mail |
| entrar.senha | Campo | Senha |
| entrar.acao | Botão | Entrar |
| entrar.erro | Erro | E-mail ou senha não conferem. |
| fila.titulo | H1 | Fila de rotulagem |
| fila.apoio | Sub | Marque se o gasto é normal ou merece explicação. A ordem é mista de propósito. |
| fila.progresso | Meta | 48 de 200 · restam 152 |
| fila.progresso.zero | Meta | 0 de 200 · restam 200 |
| fila.comecar | Botão (0 feitos) | Começar |
| fila.continuar | Botão (≥1 feito) | Continuar |
| gasto.kicker | Eyebrow | Gasto para rotular |
| gasto.objeto | Título | (objeto do pagamento) |
| gasto.valor | Hero | R$ … |
| gasto.quem | Linha | Quem recebeu |
| gasto.cnpj | Linha | CNPJ |
| gasto.quando | Linha | Quando |
| gasto.area | Linha | Área |
| gasto.modo | Linha | Como foi contratado |
| gasto.abrir | Link | Abrir ficha do gasto |
| gasto.comentario | Label | Comentário (opcional) |
| gasto.comentario.ph | Placeholder | Só se precisar lembrar o porquê |
| gasto.normal | Botão / tecla 1 | Normal |
| gasto.merece | Botão / tecla 2 | Merece explicação |
| gasto.naosei | Botão / tecla 3 | Não sei |
| gasto.atalhos | Ajuda | Toque no rótulo (ou teclas 1, 2 ou 3) para salvar e ir ao próximo. |
| gasto.salvo | Toast | Rótulo salvo |
| gasto.desfazer | Toast · ação | Desfazer |
| convite.titulo | H1 | Convidar rotulador |
| convite.email | Campo | E-mail |
| convite.prazo | Campo | O link vale por |
| convite.prazo.7 | Opção | 7 dias |
| convite.prazo.30 | Opção | 30 dias |
| convite.acao | Botão | Gerar link |
| convite.copiar | Botão | Copiar link |
| convite.kicker | Eyebrow | Administração |
| convite.lista | Seção | Quem tem acesso |
| convite.exemplo | Aviso (itálico, sem chip) | Dados de exemplo |
| convite.remover | Link de texto | Remover |
| convite.remover.confirm | Confirmação | Remover acesso de …? |
| progresso.kicker | Eyebrow | Administração |
| progresso.titulo | H1 | Progresso |
| progresso.exemplo | Aviso no topo (itálico, sem chip) | Dados de exemplo |
| progresso.cobertura | KPI | 96 de 200 |
| progresso.cobertura.legenda | KPI · rótulo | Com pelo menos um rótulo |
| progresso.acordo | KPI | 40 gastos |
| progresso.acordo.legenda | KPI · rótulo | Dois rotuladores no mesmo gasto |
| progresso.top30 | KPI | 7 de 30 |
| progresso.top30.legenda | KPI · rótulo | Dos 30 primeiros do modelo, marcados como merece explicação |
| progresso.top30.vazio | KPI vazio | Aparece depois de 20 rótulos. Faltam N. |
| progresso.exportar.csv | Botão | Baixar CSV |
| progresso.exportar.json | Botão | Baixar JSON |
| vazio.titulo | Estado | Fila concluída |
| vazio.texto | Estado | Você rotulou todos os gastos desta leva. Obrigado. |
| vazio.acao | Link | Ver meu progresso |
| erro.titulo | Estado | Não foi possível abrir |
| erro.texto | Estado | A fila ou o gasto não carregou. Tente de novo. |
| erro.acao | Botão | Tentar de novo |
| aviso.vies | Nota discreta | A nota do modelo não aparece aqui de propósito. |

---

## 8. Acessibilidade (WCAG 2.2 AA)

- Alvos ≥44×44 px nos três rótulos (e em Desfazer no toast).
- Foco visível (`outline` slate).
- Ordem de foco: fatos → comentário → Normal → Merece → Não sei.
- Toque / teclas 1–2–3 salvam e avançam; toast “Rótulo salvo · Desfazer” por alguns segundos.
- Os três rótulos começam neutros e iguais — nada pré-selecionado.
- `aria-keyshortcuts` / texto de atalhos visível.
- Contraste texto ink/ink2 no bg `#F6F4F0`; Remover é link de texto terracota com confirmação (não botão pill).
- Sem pílulas de papel no header (não clicáveis parecendo botão).
- Sem informação só por cor: rótulo escolhido também com `aria-pressed` / texto.
- CNPJ, valor e data: `white-space: nowrap`. Em 360, fatos em rótulo em cima / valor embaixo.
- Coluna de rotulagem ≤ ~720px, centrada. Container com padding lateral 16px em 360.

---

## 9. Visual (portal)

| Token | Valor |
| --- | --- |
| bg | `#F6F4F0` |
| ink | `#1D2025` |
| slate / brand | `#34445A` |
| terracota | `#A13A2E` |
| ocre | `#B7791F` |
| espaçamento | 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64 |
| tipografia | Inter + Fraunces (display) |

Sem verde. Só controle clicável parece botão. Cards só onde há interação (lista da fila, bloco de ações).

---

## 10. Mockups entregues

| Arquivo | Tela |
| --- | --- |
| `mockups/rotulagem/index.html` | Índice |
| `mockups/rotulagem/fila.html` | Fila |
| `mockups/rotulagem/gasto.html` | Gasto em rotulagem |
| `mockups/rotulagem/convidar.html` | Convidar |
| `mockups/rotulagem/progresso.html` | Progresso admin |
| `mockups/rotulagem/vazio.html` | Fila concluída |
| `mockups/rotulagem/erro.html` | Erro |
| `mockups/rotulagem/entrar.html` | Entrar |

Prints: `/cursor/stores/self/rotulagem/` (360 e 1280).

---

## 11. Implementação (esta PR)

Serviço em `rotulagem/` (FastAPI), limpezas em `experimentos/anomalia/limpeza.py`, ranking em `data/rotulagem/<municipio>/ranking_<ano>.json`.

Bootstrap do admin: `python3 -m rotulagem bootstrap-admin --email … --senha …`.

Compose: serviço `rotulagem` no perfil `rotulagem` (site estático independente).
