# Next • DXIL aritmética e cargas uniformes

- **Thread pai:** `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070` (Runtime Performance Reengineering)
- **Thread ID:** `thread:delegated-task:command%3Amcp%3A57da91a5-e9f3-4831-a1b5-8204787e4028%3Adelegate-task%3Af681e3b5-0351-4668-89d8-cf0274da59d5`
- **Provider / Modelo:** `codex_3ca7bf0c-9e80-4a9f-8e94-ec0ad0ef6e8d` / `gpt-6.3-astra`
- **Status:** `completed`
- **Criado em:** `2026-12-13T22:27:14.404Z`
- **Atualizado em:** `2026-12-13T22:32:02.101Z`
- **Branch:** `t3/dxil-translator-optimizations`
- **Worktree:** `C:\Users\joaop\.t3\worktrees\src-2026.11.27.5-custom\t3-a1b13f91-38ae45a105940029`
- **Itens de texto copiados:** 1 prompt, 0 thinking/reasoning, 5 mensagens/respostas (de 42 itens totais na atividade)

---

## Prompt (item #0 · 2026-12-13T22:27:14.404Z)

Act as the implementation sub-agent for this task.

Implemente no Sant-VI otimizações GPU de tradutor DXIL com equivalência rigorosa. Avalie e combine #5516, #1509, #1511, #1635, #2805 ou equivalentes up-mini #660, apenas peças comprováveis com testes diferenciais e geração de casos de DXIL para validar com dxil.dll. Não edite mesh folding (outro worker), identidade de cache nem GPU host. Base exata git -C S:/Sant-VI-dev/engenharia/next/src show 2af5020:<path>, refs nesse repo larp/main, up-mini, up-v070. ATENÇÃO worktree T3 é de OUTRO projeto. Use somente subpasta port-alu dentro do worktree T3, copie arquivos necessários de 2af5020 ali (git archive via python, não crie checkout), entregue caminhos absolutos dos arquivos alterados e lista ou patch UTF8 relativo à raiz Sant-VI. Não altere repo de integração nem outro projeto. Eu compilo e rodo testes Cargo centrais, só testes independentes pequenos se precisar. Não delegue. Nunca abrir jogo, PIX, GPU, alterar instalações/caches, apagar em S: ou tocar D:. Não publicar. Sem cortar qualidade, LOD, mips, draws. Priorize código pronto nos próximos 12 minutos, informe limites, proveniência e testes.

---

## Mensagem Intermediária #1 (item #3 · 2026-12-13T22:27:23.904Z)

Vou conferir a base `2af5020` e os candidatos nas referências locais. Vou manter as alterações em `port-alu` e separar o que eu conseguir validar aqui do que depender dos testes centrais.

---

## Mensagem Intermediária #2 (item #16 · 2026-12-13T22:28:25.392Z)

A base já implementa parte de #5516, #1635 e #2805. Encontrei duas extensões que preservam os operandos originais e permitem testes diretos. Vou usar BFE nativo para larguras dinâmicas e compartilhar o cálculo da base de tabela apenas quando o endereço vier comprovadamente da entrada do shader.

---

## Mensagem Intermediária #3 (item #24 · 2026-12-13T22:29:28.379Z)

A emissão já trata separadamente as larguras escalares de 32 a 127 bits, que precisam preservar toda a palavra deslocada. Encontrei o `dxil.dll` do SDK local e vou testar os casos com um executável pequeno e isolado, sem usar a GPU nem rodar o Cargo central.

---

## Mensagem Intermediária #4 (item #37 · 2026-12-13T22:31:31.587Z)

Os testes isolados passaram. Comparei o grafo original com o novo em 262.144 extrações aleatórias e o `dxil.dll` aceitou os 12 casos com as otimizações ligadas e desligadas. Vou fechar a verificação do patch contra os arquivos exatos de `2af5020`, controlando a conversão de quebras de linha do Git no Windows.

---

## Resposta Final (item #40 · 2026-12-13T22:31:58.668Z)

**Patch pronto e validado offline** sobre `2af5020`.

- [Patch UTF-8 relativo à raiz Sant-VI](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-a1b13f91-38ae45a105940029/port-alu/port-alu.patch)
- [lower.rs](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-a1b13f91-38ae45a105940029/port-alu/crates/larp-shader/src/emit/lower.rs)
- [bitcode/opt.rs](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-a1b13f91-38ae45a105940029/port-alu/crates/larp-shader/src/emit/bitcode/opt.rs)
- [Teste independente reproduzível](C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-a1b13f91-38ae45a105940029/port-alu/smoke.py)

Adaptei #5516 e #2805 de `up-mini` #660, commit `8b03945f`. O BFE dinâmico vetorial passa de 9–16 instruções emitidas para uma, e o escalar de 10–17 para sete. A base de tabela compartilha apenas deslocamentos de valores comprovadamente definidos na entrada.

**Validação concluída**

- Cinco testes independentes passaram, incluindo 262.144 comparações aleatórias contra o grafo original.
- `dxil.dll` aceitou os 12 casos sintéticos com otimizações ligadas e desligadas.
- Patch aplicado sobre cópias exatas da base e conferido byte a byte.

Mantive #1635 existente. Não identifiquei #1509 e #1511 nas referências disponíveis. Nenhuma alteração em mesh folding, identidade de cache, GPU host ou repositório de integração.

Para a validação central, `cargo test -p larp-shader --lib alu_ -- --include-ignored`. Compilação integral e ganho em gameplay permanecem sem medição.

---
