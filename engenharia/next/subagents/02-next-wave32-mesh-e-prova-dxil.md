# Next • Wave32 mesh e prova DXIL

- **Thread pai:** `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070` (Runtime Performance Reengineering)
- **Thread ID:** `thread:delegated-task:command%3Amcp%3A57da91a5-e9f3-4831-a1b5-8204787e4028%3Adelegate-task%3Af45a607f-9c8a-4541-812d-8931674401da`
- **Provider / Modelo:** `codex_cf5a55a2-4654-4f59-a645-acaa99a89ec0` / `gpt-6.3-astra`
- **Status:** `completed`
- **Criado em:** `2026-12-13T22:26:52.794Z`
- **Atualizado em:** `2026-12-13T22:35:12.772Z`
- **Branch:** `t3/wave32-mesh-folding`
- **Worktree:** `C:\Users\joaop\.t3\worktrees\src-2026.11.27.5-custom\t3-5aa48010-5b558a63c14f945e`
- **Itens de texto copiados:** 1 prompt, 0 thinking/reasoning, 5 mensagens/respostas (de 53 itens totais na atividade)

---

## Prompt (item #0 · 2026-12-13T22:26:52.795Z)

Act as the implementation sub-agent for this task.

Implemente no Sant-VI o folding mesh Wave32 de larp/5449, só elegíveis com equivalência rigorosa. Inclua testes diferenciais e geração de casos DXIL para validador oficial dxil.dll. Base exata git -C S:/Sant-VI-dev/engenharia/next/src show 2af5020:<path>, refs nesse repo larp/5449, larp/main, up-mini, up-v070. ATENÇÃO worktree T3 é de OUTRO projeto. Use somente uma subpasta isolada port-mesh dentro do worktree T3, copie os arquivos de fonte necessários de 2af5020 ali (git archive via python, não crie checkout), gere patch UTF8 relativo à raiz Sant-VI ou devolva caminhos absolutos dos arquivos alterados e lista. Não altere o repo de integração nem outro projeto. Eu compilo e rodo testes Cargo centrais. Só testes independentes pequenos se precisar. Não edite identidade de cache, eu faço. Evite conflitos com outro worker nas otimizações de ALU. Não delegue. Nunca abrir jogo, PIX, GPU, alterar instalações/caches, apagar em S: ou tocar D:. Não publicar. Sem cortar qualidade, LOD, mips, draws. Priorize código pronto nos próximos 12 minutos, informe limites, proveniência e validação.

---

## Mensagem Intermediária #1 (item #3 · 2026-12-13T22:27:02.106Z)

Vou conferir o diff de `larp/5449` contra `2af5020` e trabalhar só em `port-mesh`. Vou priorizar os critérios de equivalência Wave32, os testes diferenciais e a geração de casos para o validador.

---

## Mensagem Intermediária #2 (item #14 · 2026-12-13T22:28:15.426Z)

A base já otimiza `mbcnt`, então vou manter `lower.rs` intacto para evitar conflito com o trabalho de ALU. Também vou recusar operações que dependem de outras lanes, inclusive `waveReadLaneFirst` quando ainda estiver presente após a limpeza. O limite de 32 lanes do host, sozinho, não garante a mesma composição da wave.

---

## Mensagem Intermediária #3 (item #26 · 2026-12-13T22:31:15.145Z)

O teste diferencial passou para grupos de 64, 96 e 128 threads, e a `dxil.dll` oficial aceitou os 12 contêineres gerados. Um caso negativo falhou porque o próprio teste usou o ID antes de defini-lo. Vou corrigir a ordem das instruções e repetir a suíte isolada.

---

## Mensagem Intermediária #4 (item #41 · 2026-12-13T22:33:38.642Z)

A suíte isolada passou depois da correção, e o patch aplica limpo sobre `2af5020`. Acrescentei uma proteção para descritores marcados como uniformes cujo índice depende da thread. Vou conferir também a equivalência depois das otimizações da base.

---

## Resposta Final (item #51 · 2026-12-13T22:35:08.801Z)

[Patch UTF-8 pronto para integração](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-5aa48010-5b558a63c14f945e/port-mesh/mesh-wave32.patch), relativo à raiz Sant-VI `2af5020`, derivado de `larp/5449` (`5a5ba445` e `4e4d2072`).

- Folding Wave32 para 64, 96 e 128 threads, com preservação das saídas e das contagens.
- Critérios mais conservadores que upstream. Recusa operações entre lanes remanescentes, LDS, barreiras, escritas externas e índices uniformes dependentes da thread.
- Cinco testes isolados passaram, incluindo equivalência diferencial antes e depois das otimizações.
- **18/18 [casos DXIL](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-5aa48010-5b558a63c14f945e/port-mesh/dxil) aceitos pela `dxil.dll` oficial do SDK 10.0.26100.0.**
- Patch aplicado e conferido em cópias isoladas LF e CRLF.

O teste completo GFX10 incluído no patch aguarda o Cargo central. Para repetir a validação, execute `cargo test -p larp-shader mesh_wave32 -- --include-ignored`.

Mantive intactos `lower.rs`, `opt.rs`, a identidade de cache e o repositório de integração. A base já possui otimizações de `mbcnt`. Não executei jogo ou GPU. Ganho de FPS permanece sem medição.

---
