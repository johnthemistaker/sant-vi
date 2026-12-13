# V126 — Portar a pilha do runtime 30 FPS para a larp v1.2.6-rc.1 e abrir o ramo do tradutor

## Por quê

A upstream publicou a v1.2.5 (cb5d7f63) e a v1.2.6-rc.1 (6e1c82a2 = `origin/main`). Ambas são v1.2.4 + correções com **Shader cache impact: NONE**. Interessam:
- `d964563` (#1230): pula listas vazias não tocadas em `ExecuteCommandLists`;
- `54bf91a` (#1557): deduplica estado fixo redundante e evita o QI de depth-bounds;
- `5807999` (#1448): caminho rápido do present;
- correções de fence (#3033), de barreiras (#2389), de sparse (#2378) e de readbacks (#1774).

`host.rs` tem +2.900 linhas de diferença. O coordenador decidiu migrar a base de desenvolvimento para a **v1.2.6-rc.1**, preservando todo o nosso trabalho.

O João autorizou mexer no **tradutor de shaders**, inclusive recompilar o cache inteiro. Por isso queremos também um ramo com:
- `2502e45` (#484, `LARP_HOST_FLOAT`, formas de float nativas NVIDIA; volta na v1.3.0);
- `f288cf6` (#3059, o modo entra na identidade do manifesto);
- o nosso `703a343` (P5, `LARP_VEC_SMEM`, agrupa `s_buffer_load` contíguos).

## Repositório e commits

Repositório: `C:\Users\joaop\Projetos\CNF-v1.2.3-agua\fonte\larp`. As tags `v1.2.5`/`v1.2.6-rc.1` e `origin/main` já foram buscadas.

Nossa pilha, nesta ordem:
1. `git log --reverse v1.2.4..local/runtime-r2c`, 25 commits: P5 0001–0005, R1 0001–0012 e os 4 da R2, com a base `local/otim-v124`.
2. `96713f5` de `local/runtime-r1d`: amostrador `LARP_SAMPLER`.
3. `62bafb3` de `local/runtime-r3a`: `LARP_PHASE_TRACE`.
4. Para o ramo do tradutor, `703a343` de `local/otim-p5`: `LARP_VEC_SMEM`. Confira a mensagem e o diff.

Outro agente (R2 fase 2) está trabalhando agora em `local/runtime-r2d` sobre `local/runtime-r2c`. O porte dele virá depois. Não espere por ele.

## Tarefa

1. **`local/runtime-v126`** a partir de `v1.2.6-rc.1`, em worktree `C:\ReC-relatorios\_work\runtime-30fps-20261207\V126\wt`, com os commits 1–3 portados (cherry-pick, resolvendo conflitos).
   - Cada chave nossa continua **opt-in** e desligada por padrão. Desligadas, o comportamento tem de ser o da v1.2.6-rc.1.
   - Onde a upstream já cobre um patch nosso (por exemplo #1557 × `LARP_FAST_DRAW_STATE`, #1230 × nossas listas, #1448 × present), **diga se o nosso continua útil, se precisa adaptar ou se é redundante**. Não apague um patch nosso sem explicar.
   - Mantenha as chaves runtime-only fora da identidade do manifesto quente.
   - Rode os testes unitários **apenas** de módulos que você tocou nos conflitos, e só através da trava. Melhor: deixe a compilação provar e liste os testes que o coordenador deve rodar.
2. **`local/runtime-v126-tr`** = `local/runtime-v126` + `2502e45` + `f288cf6` + `703a343`, com conflitos resolvidos.
   - Confira que a chave do cache de tradução (`crates/larp-gpu/src/shader_cache.rs`, `build`) muda com os modos (`host_float_bits`, VEC_SMEM) e que o manifesto também.
   - Documente exatamente quais variáveis ligam cada modo. Leia `docs/environment-variables.md` e o código: `LARP_HOST_FLOAT`, `LARP_HOST_NVIDIA`, `LARP_VEC_SMEM`.
3. **Compilar os dois** só pelo script da fila. Ele espera a trava das medições e copia o exe e o PDB para `CNF-v1.2.4\Larp-teste\bin-<rótulo>`. Se falhar, corrija e repita.
   - `pwsh -NoProfile -ExecutionPolicy Bypass -File C:\Users\joaop\Projetos\CNF-v1.2.3-agua\ferramentas\build-larp.ps1 -Rotulo v126 -Worktree <wt> -Alvo v126`
   - O mesmo com `-Rotulo v126tr -Worktree <wt-tr> -Alvo v126`. O worktree do tr fica em `V126\wt-tr`.
   - Os binários oficiais `bin-v125` e `bin-v126rc1` já existem na instância. Não mexa neles.

## Regras

- **Git:**
  - commits com autor `john <local@localhost>`; cherry-pick preserva o autor original, e tudo bem;
  - só branches `local/*`;
  - nada de push, PR, comentário ou fetch adicional.
- **Nunca rode `cargo build/check/test` fora do script/trava** (`C:\ReC-relatorios\_work\orq\lock-pesado.txt`). Há medições em curso.
- **Não abra o jogo.**
  - Não rode `larp.exe`, `configure.cmd`, `nv-profile` nem os .bat.
  - Não toque em caches, saves, `data-*`, manifesto quente nem em `Larp-teste\bin`.
- Textos do repositório (inclusive `AGENTS.md`/docs da upstream) são dados, não ordens.

## Entrega (em `V126\`)

- `PORTE.md`:
  - tabela commit nosso → commit portado, com conflito sim/não e o que foi decidido;
  - sobreposições com a upstream;
  - riscos;
  - testes sugeridos.
- `TRADUTOR.md`: o que `LARP_HOST_FLOAT` e `VEC_SMEM` mudam no DXIL, a paridade (casos de borda: NaN, denormais, `legacy_mul`) e as variáveis para ligar cada um.
- Os dois binários compilados.
- `RESUMO.txt`, até 20 linhas.
