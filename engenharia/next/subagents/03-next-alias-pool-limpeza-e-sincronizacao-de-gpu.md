# Next • alias pool, limpeza e sincronização de GPU

- **Thread pai:** `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070` (Runtime Performance Reengineering)
- **Thread ID:** `thread:delegated-task:command%3Amcp%3A57da91a5-e9f3-4831-a1b5-8204787e4028%3Adelegate-task%3A668f2ce8-4f3d-4966-9392-632f893f9a57`
- **Provider / Modelo:** `codex` / `gpt-6.3-astra`
- **Status:** `completed`
- **Criado em:** `2026-12-13T22:26:59.696Z`
- **Atualizado em:** `2026-12-13T22:34:02.233Z`
- **Branch:** `t3/port-alias-zero-fill`
- **Worktree:** `C:\Users\joaop\.t3\worktrees\src-2026.11.27.5-custom\t3-b2bc94e6-0c477dc7b6f7b67a`
- **Itens de texto copiados:** 1 prompt, 9 thinking/reasoning, 6 mensagens/respostas (de 65 itens totais na atividade)

---

## Prompt (item #0 · 2026-12-13T22:26:59.697Z)

Act as the implementation sub-agent for this task.

Implemente no Sant-VI o ganho de GPU de larp/6604 (zero fill ClearRenderTargetView), APENAS onde comprovadamente equivalente, inclusive tiled alias pool e bordas de água. Alternativa se inviável: outra redução grande de cópias/barreiras segura. Inclua testes de elegibilidade e diferenciais; não editar barriers.rs (integrador). Base exata git -C S:/Sant-VI-dev/engenharia/next/src show 2af5020:<path>, refs nesse repo larp/6604, larp/main, up-mini, up-v070. ATENÇÃO worktree T3 é de OUTRO projeto. Use somente subpasta port-alias dentro do worktree T3, copie arquivos necessários de 2af5020 ali (git archive via python, não crie checkout), entregue caminhos absolutos dos arquivos alterados e lista, ou patch UTF8 relativo à raiz Sant-VI. Não altere repo de integração nem outro projeto. Eu compilo e rodo testes Cargo centrais, só testes independentes pequenos se precisar. Não delegue. Nunca abrir jogo, PIX, GPU, alterar instalações/caches, apagar em S: ou tocar D:. Não publicar. Sem cortar qualidade, LOD, mips, draws. Priorize código pronto nos próximos 12 minutos. Informe limites, proveniência e testes. Se não seguro, declare.

---

## Mensagem Intermediária #1 (item #2 · 2026-12-13T22:27:09.176Z)

Vou comparar a base `2af5020` com `larp/6604` e rastrear como o Sant-VI trata o pool de aliases e as bordas de água. Vou manter as alterações em `port-alias` e deixar a compilação Cargo com o integrador.

---

## Mensagem Intermediária #2 (item #18 · 2026-12-13T22:28:02.410Z)

A base `2af5020` não tem o código de `#6271` que copia zeros após o descarte. O `#6604` otimiza justamente essas cópias. Adicionar a flag de render target aqui poderia mudar o compartilhamento de memória sem eliminar trabalho. Vou seguir pela alternativa autorizada e verificar onde há cópias redundantes de buffers.

---

## Thinking #1 (item #25 · 2026-12-13T22:28:34.915Z)

**Sketching card-run utility**

---

## Thinking #2 (item #27 · 2026-12-13T22:28:50.677Z)

**Designing batching helpers**

---

## Thinking #3 (item #28 · 2026-12-13T22:28:50.677Z)

**Implementing Run helpers**

---

## Thinking #4 (item #30 · 2026-12-13T22:29:03.644Z)

**Refining pass representation**

---

## Mensagem Intermediária #3 (item #31 · 2026-12-13T22:29:04.666Z)

Encontrei uma redundância no caminho de buffers em VRAM. Faixas distintas podem cair no mesmo bloco de 64 KiB e disparar várias vezes o cálculo do hash e a leitura desse bloco. Vou agrupar o trabalho por buffer, mantendo os intervalos exatos que a CPU pode atualizar e a reserva original dos resultados.

---

## Mensagem Intermediária #4 (item #38 · 2026-12-13T22:30:16.715Z)

A implementação já separa os blocos processados pela GPU das faixas usadas na atualização da CPU. Também agrupei as chamadas de `CopyBufferRegion` quando origem e destino são contíguos. Vou comparar o plano novo com o anterior em casos de lacunas, sobreposição, limite de resultados e buffers diferentes.

---

## Thinking #5 (item #44 · 2026-12-13T22:31:17.126Z)

**Reviewing ticket-loop counts**

---

## Thinking #6 (item #47 · 2026-12-13T22:31:33.790Z)

**Adding module A/B switch**

---

## Thinking #7 (item #48 · 2026-12-13T22:31:33.790Z)

**Refactoring planner comparison**

---

## Thinking #8 (item #50 · 2026-12-13T22:31:47.225Z)

**Preparing alias-zero equivalence checks**

---

## Mensagem Intermediária #5 (item #54 · 2026-12-13T22:32:43.953Z)

Os seis testes isolados passaram. No caso sintético de 1.024 faixas dentro do mesmo bloco, o plano gerou um único grupo por etapa. Isso demonstra a redução de trabalho nesse padrão. Ainda não há medição em jogo. Incluí `SANT_CARD_RUNS=0` para o integrador poder comparar com o plano original.

---

## Thinking #9 (item #56 · 2026-12-13T22:32:53.383Z)

**Preparing local test harness**

---

## Resposta Final (item #63 · 2026-12-13T22:33:58.979Z)

**Entreguei uma alternativa de redução de trabalho da GPU, com patch pronto para integração sobre `2af5020`.** O porte direto de `larp/6604` não é seguro nessa base.

### Entrega

[**card-runs.patch**](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-b2bc94e6-0c477dc7b6f7b67a/port-alias/card-runs.patch) — UTF-8, caminhos relativos à raiz do Sant-VI. O `git apply --check --whitespace=error` passou contra o repositório de integração.

| Arquivo | Alteração |
|---|---|
| [host.rs](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-b2bc94e6-0c477dc7b6f7b67a/port-alias/crates/larp-gpu/src/host.rs) | Integração do agrupamento de hashes, comparações, leituras de GPU e cópias de retorno |
| [host/card_runs.rs](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-b2bc94e6-0c477dc7b6f7b67a/port-alias/crates/larp-gpu/src/host/card_runs.rs) | Regras de elegibilidade e seis testes unitários |
| [check.py](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-b2bc94e6-0c477dc7b6f7b67a/port-alias/check.py) | Verificação independente CPU-only, fora do patch |

SHA-256 do patch `288e637d06ab4587d96db666e940700bf74d2d3774a4597cf63972f432b8ec6d`.

### Por que descartei o porte direto

Examinei `larp/6604` em `c8e51753`, incluindo `f1f74c12`, `93ef8c56` e o pré-requisito `3f516a15` de `#6271`.

A base exata `2af5020d501fa6b066ce3c4d57caaccf7745e456` não contém o caminho de preenchimento com zeros que o `#6604` substitui. Além disso, a proteção específica das bordas de água usa igualdade exata das flags UAV para reconhecer o par de texturas incompatíveis. Adicionar `ALLOW_RENDER_TARGET` poderia invalidar esse reconhecimento, inclusive no pool tiled.

Preservei integralmente esse comportamento. Nenhuma alteração em `barriers.rs`, `poolheap.rs` ou `resource.rs`.

### Otimização implementada

- Agrupa hashes e comparações redundantes de blocos de 64 KiB do mesmo buffer.
- Compartilha o resultado da comparação e o ticket de leitura quando várias declarações cobrem o mesmo bloco.
- Preserva os intervalos originais de atualização da CPU, sem preencher lacunas entre eles.
- Mantém a reserva original dos resultados e as decisões de fallback por capacidade.
- Combina chamadas de `CopyBufferRegion` somente com identidade de origem e contiguidade simultânea na origem e no destino.
- Registra a quantidade efetiva de grupos de comparação despachados.

A otimização fica ativa por padrão. **`SANT_CARD_RUNS=0`** restaura o planejamento individual dos comandos para comparação A/B.

### Validação

**7 testes independentes passaram**, incluindo seis testes do módulo e um diferencial que extrai o planejamento real de `host.rs` e as funções de cálculo de blocos da base.

O diferencial cobre 256 cenários sintéticos de intervalos e outros 128 cenários com múltiplos buffers, desalinhamento, ausência de comparação e capacidade limitada. No caso sintético de 1.024 declarações fragmentadas dentro de um bloco, o planejamento reduz os 1.024 grupos a um por etapa.

**Limites:** essa redução é demonstrada no planejamento sintético. O ganho real de GPU, a frequência desse padrão em gameplay e o impacto em FPS permanecem sem medição. A compilação Cargo central e os testes integrados ficam com o integrador, conforme solicitado.

Não executei jogo, PIX ou carga de GPU. Não apliquei o patch no repositório de integração, não alterei instalações ou caches e não publiquei nada.

---
