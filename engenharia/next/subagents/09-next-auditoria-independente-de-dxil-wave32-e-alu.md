# Next • auditoria independente de DXIL Wave32 e ALU

- **Thread pai:** `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070` (Runtime Performance Reengineering)
- **Thread ID:** `thread:delegated-task:command%3Amcp%3A57da91a5-e9f3-4831-a1b5-8204787e4028%3Adelegate-task%3A7fca8c35-02aa-4c20-bc6a-d7db38ec46ab`
- **Provider / Modelo:** `codex` / `gpt-6.3-astra`
- **Status:** `completed`
- **Criado em:** `2026-12-13T22:35:28.834Z`
- **Atualizado em:** `2026-12-13T22:37:31.440Z`
- **Branch:** `teste-nvidia-fg2-vram`
- **Itens de texto copiados:** 1 prompt, 0 thinking/reasoning, 3 mensagens/respostas (de 23 itens totais na atividade)

---

## Prompt (item #0 · 2026-12-13T22:35:28.835Z)

Act as the review sub-agent for this task.

Revisão adversarial somente leitura no repositório S:/Sant-VI-dev/engenharia/next/src. Verifique mudanças DXIL em git diff 2af5020 -- crates/larp-shader incluindo arquivos novos untracked emit/bitcode/mesh_wave32.rs e tests.rs. Corrupção de imagem, erros de emissão ou semântica LLVM, bitfield e wave32, UB e seleção. Avalie também risco de otimizações nunca ativarem em produção. Informe bloqueios concretos ou justificativa com linhas em até 6 min. Não editar nada, não compilar, não rodar jogo/GPU, não tocar D:, nem delegar.

---

## Mensagem Intermediária #1 (item #1 · 2026-12-13T22:35:34.517Z)

Vou revisar o diff e os dois arquivos novos em modo somente leitura, seguindo a emissão do DXIL até a seleção em produção. Vou separar falhas demonstráveis de riscos que exigiriam validação em GPU.

---

## Mensagem Intermediária #2 (item #14 · 2026-12-13T22:36:31.464Z)

Encontrei um caso em que o otimizador pode calcular `Ubfe` incorretamente quando a largura vira constante depois da emissão. Vou conferir o caminho com um exemplo numérico e revisar as condições que podem deixar o Wave32 sem uso em produção.

---

## Resposta Final (item #21 · 2026-12-13T22:37:27.630Z)

**Revisão adversarial concluída. Encontrei um bloqueio de correção no `Ubfe` e um risco de cobertura do Wave32 em produção.** Não recomendo promover a candidata antes de corrigir o primeiro.

## P1 — Resultado incorreto no constant folding de `Ubfe`

A nova emissão em [lower.rs:43–74](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/lower.rs:43) repassa a largura dinâmica diretamente para `dx.op.tertiary.i32`, opcode 52. A implementação anterior aplicava `& 31` antes de baixar o BFE vetorial.

O problema aparece quando a largura vira constante durante a otimização. Em [opt.rs:2955–2984](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode/opt.rs:2955), o otimizador verifica somente `w < 32 && off < 32`. Como as constantes são armazenadas com extensão de sinal em [bitcode.rs:401–403](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode.rs:401), valores negativos passam por essa condição e são convertidos para `u32` sem normalização.

**Contraexemplo demonstrável por inspeção estática.**

```text
a     = 0xFFFFFFFF
off   = 0
width = sub i32 0, 32
```

1. Na emissão, `width` ainda é uma instrução SSA. O novo lowering emite `Ubfe(width, 0, a)`.
2. O passe `FOLD` resolve a subtração para `-32`, conforme [opt.rs:2217–2235](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode/opt.rs:2217).
3. O `Ubfe` recebe `w = -32`, satisfaz `w < 32` e converte para `0xFFFFFFE0`.
4. A expressão de [opt.rs:2967–2972](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode/opt.rs:2967) retorna `a >> 0`, ou seja, `0xFFFFFFFF`.
5. O resultado correto é **`0`**, pois a largura efetiva é `0xFFFFFFE0 & 31 = 0`.

Há ainda combinações negativas que provocam overflow aritmético ou deslocamento inválido no próprio otimizador Rust quando as verificações estão habilitadas.

**Correção recomendada** em `simplify`, normalizando ambos os controles antes de qualquer operação aritmética do `Ubfe`.

```rust
if opcode == 52
    && let (Some(w), Some(off)) = (self.int_value(a), self.int_value(b))
{
    let (w, off) = ((w as u32) & 31, (off as u32) & 31);
    // restante do folding
}
```

Adicionar regressão com largura e offset produzidos por instruções SSA que posteriormente se tornam constantes, entrada também constante e resultado mantido por um `Store`. Cobrir `-32`, `-1`, `0x80000001` e campos que cruzam o bit 31.

Os testes novos em [opt.rs:8282](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode/opt.rs:8282) usam controles provenientes de `Load`, enquanto [opt.rs:8345](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode/opt.rs:8345) usa controles já constantes na emissão. Ambos deixam esse caso intermediário descoberto.

## P2 — Wave32 pode ter cobertura muito baixa em produção

A transformação está conectada à release em [shader.rs:914–919](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/shader.rs:914). `FOLD` integra os passes padrão e o runtime registra `WaveLaneCountMax` em [host.rs:1844](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/host.rs:1844).

Entretanto, há uma interação importante com `LARP_MESH_EXACT`.

- [meshexact.rs:60–70](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/meshexact.rs:60) ativa `Live` por padrão.
- [lower.rs:7277–7291](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/lower.rs:7277) deixa de emitir as contagens máximas constantes quando existe um plano exato.
- [meshcounts.rs:85–98](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/meshcounts.rs:85) emite as contagens calculadas pelo programa.
- [mesh_wave32.rs:54–69](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode/mesh_wave32.rs:54) exige contagens constantes no bloco zero.

Portanto, programas com contagens exatas que continuam dinâmicas após a otimização são excluídos. LDS, operações entre lanes, determinados índices uniformes e os modos `report` e `verify` também podem impedir a transformação.

O teste GFX10 de [tests.rs:476–523](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode/mesh_wave32/tests.rs:476) constrói um programa sem a solicitação de alocação que permitiria reconhecer um plano exato, exercitando o caminho de contagens máximas.

O contador recém-adicionado em [mod.rs:123–127](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/mod.rs:123) e [translate.rs:311](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/translate.rs:311) permite verificar cobertura offline. Recomendo exigir contagem positiva no corpus real com as configurações padrão de produção antes de atribuir ganho ao Wave32. A análise estática não permite concluir quantos shaders serão elegíveis.

## Demais verificações

| Área | Parecer |
|---|---|
| BFE escalar | Máscara dos bits 21 e 22 preserva a condição de largura ≥ 32. Os deslocamentos LLVM explícitos usam contagens limitadas. |
| BFE vetorial assinado | Não encontrei divergência adicional na emissão ou no tratamento dos campos que cruzam o bit 31. |
| Bases de tabelas | [lower.rs:104–122](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/lower.rs:104) compartilha apenas shifts de valores registrados e definidos na entrada. Endereços locais mantêm a emissão no bloco de origem. |
| CFG e SSA Wave32 | [mesh_wave32.rs:147–229](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/bitcode/mesh_wave32.rs:147) preserva a dominância aparente, remapeia predecessores de PHIs, substitui IDs nas condições e encaminha retornos ao latch comum. Não identifiquei referência inválida concreta. |
| Saídas e culling | O índice lógico `pass * 32 + lane` preserva a numeração original. As emissões atuais usam o ID lógico e mantêm os limites de saída originais. |
| Cache | A inclusão de `mesh_wave32.rs` em [lib.rs:55](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/lib.rs:55) apareceu durante a revisão e resolve a omissão inicial da identidade do tradutor. |
| Entrega Git | `mesh_wave32.rs` e `mesh_wave32/tests.rs` continuavam untracked na última inspeção. Ambos precisam integrar a candidata entregue. |

**Veredito final:** bloquear a promoção pelo erro reproduzível de constant folding do `Ubfe`. O Wave32 merece validação de cobertura e de DXIL real, sem outro bloqueio concreto de semântica identificado nesta revisão.

Revisão exclusivamente estática, sem edição, compilação, execução de testes, jogo, GPU ou acesso ao D:. Os arquivos sofreram alterações concorrentes durante a inspeção, consideradas na última leitura.

---
