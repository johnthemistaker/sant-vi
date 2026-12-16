# Next • vida útil de mips e concorrência no registro

- **Thread pai:** `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070` (Runtime Performance Reengineering)
- **Thread ID:** `thread:delegated-task:command%3Amcp%3A57da91a5-e9f3-4831-a1b5-8204787e4028%3Adelegate-task%3A9033d923-5392-40e9-bfe5-fded58a91288`
- **Provider / Modelo:** `codex_cf5a55a2-4654-4f59-a645-acaa99a89ec0` / `gpt-6.3-astra`
- **Status:** `completed`
- **Criado em:** `2026-12-13T22:37:49.181Z`
- **Atualizado em:** `2026-12-13T22:41:05.803Z`
- **Branch:** `teste-nvidia-fg2-vram`
- **Itens de texto copiados:** 1 prompt, 0 thinking/reasoning, 4 mensagens/respostas (de 32 itens totais na atividade)

---

## Prompt (item #0 · 2026-12-13T22:37:49.182Z)

Act as the review sub-agent for this task.

Revisão adversarial independente somente leitura em S:/Sant-VI-dev/engenharia/next/src. Audite git diff 2af5020 -- crates/larp-gpu/src/{mips.rs,host.rs,texevents.rs,ownedslab.rs}, com atenção a reuso de uploads lidos fora de lock, fila de helpers, notificações de handles_sent, lock inversion com descriptor::stage e renderopt, TDR, drops, imagens/mips e limite de 8GB. Busque bloqueios concretos e cite linhas e solução segura. Sem modificar, sem compilar, sem jogo/GPU, sem D: ou delegação. Retorne em até 6 minutos.

---

## Mensagem Intermediária #1 (item #2 · 2026-12-13T22:37:54.534Z)

Vou revisar o diff em modo somente leitura e rastrear os caminhos de upload, sincronização e descarte. Vou separar bloqueios demonstráveis de riscos que dependem de execução.

---

## Mensagem Intermediária #2 (item #13 · 2026-12-13T22:38:59.486Z)

A leitura fora de `MIPS` mantém uma referência ao recurso até terminar a cópia, e a arena só avança o offset. Encontrei uma janela em `ownedslab` em que o contador libera 16 MiB antes de o heap sair de memória. Vou conferir o efeito nas alocações concorrentes e nas falhas de criação de texturas.

---

## Mensagem Intermediária #3 (item #28 · 2026-12-13T22:40:38.906Z)

Confirmei que a compactação pode expor a textura nova a `level_image` antes de a cópia chegar à fila gráfica. Esse caminho já existia em `2af5020`. Vou destacá-lo separadamente das regressões do diff e indicar como fechar a janela sem esperar pela GPU sob lock.

---

## Resposta Final (item #30 · 2026-12-13T22:41:02.304Z)

**Recomendação de revisão — bloquear a promoção até corrigir os dois primeiros pontos.**

1. **P1 — Falha permanente de criação nos helpers.** Em [mips.rs:1341–1345](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/mips.rs:1341), os helpers chamam `texture(Maker::Drain)`, que grava até uma falha no `OnceLock` em [texevents.rs:779–800](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/texevents.rs:779). Sob pressão, uma recusa transitória antecipada impede nova tentativa no drain. [host.rs:7898–7922](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/host.rs:7898) pode então omitir uploads e cópias, mas publicar `Shows`. Usar `make_early()` com controle de pressão e preservar a tentativa definitiva no drain. Uma troca cuja cópia falhou deve manter a textura anterior.

2. **P1 — Orçamento físico subestimado em `ownedslab`.** [ownedslab.rs:190–210](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/ownedslab.rs:190) decrementa `kept` quando descarta `book`, mas conserva o heap em `retired` durante `CreateHeap`. Com quatro heaps de 16 MiB, sendo o último drenado, podem coexistir **80 MiB físicos para 64 MiB contabilizados**. A reserva também termina antes do descarte de candidatos perdedores em [ownedslab.rs:212–246](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/ownedslab.rs:212). Liberar o heap drenado fora do mutex antes de `make()` e manter a reserva até o descarte efetivo dos candidatos recusados. Os testes atuais verificam contadores e drops, sem medir esse pico físico.

3. **P1 preexistente — leitura durante compactação.** [mips.rs:2358–2360](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/mips.rs:2358) permite mover handles carregados. [mips.rs:2406–2413](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/mips.rs:2406) troca `r.shown` imediatamente e conserva `l.sent=true`. Um leitor concorrente em [mips.rs:3088–3118](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/mips.rs:3088) pode executar [host.rs:8950–8965](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/host.rs:8950) antes da submissão da migração, lendo a nova textura ainda em `COPY_DEST`. Solução conservadora imediata: excluir handles carregados da compactação. A solução completa mantém a fonte anterior disponível até confirmar a submissão da cópia.

**Demais verificações**

- Não identifiquei reuso prematuro do upload fora de `MIPS`. O clone COM cobre a leitura, a arena é incremental e a devolução da alocação depende da destruição do recurso.
- `handles_sent` preserva a ordem das trocas e notifica `stage::changed` após liberar o registro. Não encontrei inversão nova demonstrável com `descriptor::stage` ou `renderopt`.
- A fila dos helpers usa `try_send`, mas limita lotes e não bytes. Recomendo desativar a antecipação adicional próximo ao orçamento de VRAM.
- [card_runs.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/host/card_runs.rs) permanece não rastreado e é necessário para `host.rs`. Incluir na entrega.

Revisão estática somente leitura. `git diff --check` passou. Não executei compilação, jogo ou GPU. Nenhum TDR foi reproduzido.

---
