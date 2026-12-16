# Sant-VI Next · Onda C

15/12/2026. Base `dacc6c05` (`sant/v075-full`). Commit da Onda C: **`05cb7953e258c3d22bae8370c31145a79117e7b8`**.

`SantVi.exe` instalado: **`54969afcb40a0d3bca6579e7b2700d25f226ea614391418f5611e335d1f11d47`** (31.241.728 bytes, `VODKA-BUILD-ID:sant-next-05cb7953…` embutido).

O jogo não foi aberto. Nenhuma mudança em `shaders/`, `crates/larp-shader/`, `shader-replace/` (os 196 arquivos instalados seguem idênticos), `settings.ini`, `bindings.ini`, `saves/`, `partida\cache\` ou `Lancador\app\`.

## O que entrou

Nenhum item muda shader, descrição de pipeline, LOD, resolução, distância de streaming ou simulação. Todos têm uma chave de desligar, e as chaves novas ficam em `RUNTIME_ONLY` do manifesto quente.

| # | Melhoria | Onde | Desligar |
|---|---|---|---|
| 1 | **Prioridade de residência WDDM em camadas.** Render targets e depth buffers committed (título, FG, sharpen, RR) ficam em HIGH. Texturas só UAV (twins de depth) ficam um nível acima de NORMAL. Texturas de streaming, geometria, RT e binding continuam em NORMAL. Upload, readback e diagnóstico em RAM do PC ficam em LOW. O alias pool mantém o HIGH próprio (`LARP_RESIDENCY_ALIAS_POOL`). Só committed e heaps inteiros, nunca recurso placed. | novo `crates/larp-gpu/src/respriority.rs`, ganchos em `hostmem.rs` (`committed`, `heap`) e `heaps.rs` (`grow`, `residency_pool`) | `LARP_RESIDENCY_PRIORITY=0` |
| 2 | **Heaps de geometria de 8 MiB em placas < 10 GiB** (re-porte limpo de `bff2f560`). Mapeamentos de geometria de 1 MiB em heaps de 8 MiB próprios (`Kind::GeometryTiles`), fora dos heaps de 64 MiB dos buffers do quadro e dos de RT. Muda só o lastro físico. Endereços, offsets, spans e fence da fila de cópia continuam iguais. | `heaps.rs`, `pieces.rs` (`geometry_chunk`) | `LARP_GEOMETRY_CHUNK_MB=4` |
| 3 | **Compactação das BLAS pré-construídas** (porte de Clancy `1e5bc4b` + `18ac0d6` + `8a597d7` + `c479420` sobre as gerações da VODKA). Só estruturas de rehydrate sem `ALLOW_UPDATE` ganham `ALLOW_COMPACTION`. A estrutura só é oferecida para compactar depois que a submissão que a construiu terminou na GPU (`BuiltMarks`, retirado atrás dela). A cópia COMPACT entra antes de uma construção de TLAS. O registro só passa à faixa nova depois que a submissão da cópia terminou na GPU, e só se ainda for a mesma geração (`publish_compacted`). Até lá toda TLAS usa a faixa antiga, retida pela lista. As duas faixas não recebem rebuild in-place enquanto a lista da cópia existe (`in_compaction`). Os slabs passam a committed para a memória voltar à placa. | `rt.rs` | `LARP_RT_COMPACT_PREBUILT=0` (padrão desligado em AMD) |
| 4 | **Leituras de constant buffer em peças protegidas** (LarpCity `641c812c`, extensão do `LivePiece` da B1). Depois da alocação de scratch, que pode chamar D3D12 e roda sem trava, a leitura confere de novo sob a trava das peças: mesma peça (id), ainda não escrita pela GPU e bytes dentro do usado. A cópia é tolerante a falha (`copy_known`). Se qualquer checagem falhar, vale a cópia da placa, com os mesmos bytes. | `pieces.rs` (`readable_constants`, `read_constants`), `draw.rs` (3 pontos) | — (correção) |
| 5 | **Driver cache residente com RAM ≥ 24 GiB.** O trim do working set do DXCache fica desligado por padrão no PC de 32 GB. Com ≤ 16 GiB, o trim automático continua. `LARP_DRIVER_CACHE_TRIM` explícito é respeitado como antes. | `drivercache.rs` (`chosen_schedule`) | `LARP_TRIM_DRIVER_CACHE=1` força ligado, `=0` desliga |
| 6 | **Perfil e catálogo limpos.** Saíram `LARP_TEX_BLOCK_MB=64` (a v0.7.5 escolhe 32 MiB sozinha em < 10 GiB), `LARP_PIPELINE_WORKERS=6` (8 no menu com 32 GB, 2 em jogo), `LARP_THIN_THREADS=4` (padrão 6) e as chaves mortas S3, S31, S32, `RT_INDEXED`, `TABLE_PAGES`, `EVENT_CAP` e `TITLE_PRESENT_RAW`. Ficam GPU_DETILE, COMPACT_TEXTURES, LAZY/WAIT_PIPELINES, PRELOAD_NO_DEPTH=drawn, TILES_AFTER_COPIES, NVPROFILE_READONLY, DLSS_PRESET=K, ALIAS_TILED e HEAP/OBJECT_DIRECT=0. | `scripts/next/perfil.json`, `verify.py`, `versoes.json` | — |

### Exceções conscientes

- **`LARP_S3_PLAN` e `LARP_S3_COST_EPOCH` ficam no catálogo.** O `jogar-sant-vi-next.ps1` os define sempre (linhas 85–86), e o `Hash-Ambiente` exige que o catálogo os tenha. O código da v0.7.5 não os lê.
- **`LARP_S32_FRONTIER=0` fica.** O `suporte\iniciar.py` instalado (versão local, com checagens de INI) lê `opts["LARP_S32_FRONTIER"]` direto. Removê-la quebraria essa rota avulsa com `KeyError`. A rota avulsa `Jogar Sant-VI Next.cmd --dry-run` já falhava antes da Onda C por causa do hash do `bindings.ini` (editado pelo João). Não foi mexida.

## Testes

Logs em `S:\Sant-VI-dev\engenharia\next\v075-full\`. Todos rodaram com `CARGO_TARGET_DIR=C:\Sant-VI-dev\Next-build\target`, prioridade abaixo do normal, `-j 4` e `--test-threads=1`.

| Suíte | Resultado | Log |
|---|---|---|
| Direcionados (residência, heaps, peças, compactação, gerações de RT, drivercache, manifesto) | 88 ok, 0 falhas | `C-tests-targeted.log` |
| `larp-gpu --lib` completo | **1109 ok, 1 falha, 45 ignorados**. A falha é `texevents::registry_tests::texture_reader_sizing_and_routing`, a mesma da v0.7.5 e da B1. Na B1 eram 1094 ok: +15 testes novos | `C-tests-full-gpu.log` |
| `larp-hle --lib` completo | **438 ok, 0 falhas, 4 ignorados** | `C-tests-full-hle-2.log` |

O comando combinado `-p larp-gpu -p larp-hle --lib` falhou no link do MSVC (`LNK1318`, PDB), sem relação com o código. Por isso as duas crates rodaram separadas.

Na primeira rodada de HLE, `bracket_steps_round_trip_at_low_sensitivity` falhou ao apagar a pasta temporária ("A pasta não está vazia"). O teste passou isolado e na rodada completa seguinte. A Onda C não toca HLE.

Testes novos:
- `respriority`: ordem dos níveis dentro da faixa garantida; HIGH para alias pool e render targets, NORMAL para o conjunto ativo, LOW para memória fria; chave de desligar.
- `heaps`: geometria 1 MiB → heaps de 8 MiB próprios; só heaps de upload e readback ganham nível.
- `pieces`: o mapeamento de 1 MiB cobre todo byte tocado e nunca mais que o de 4 MiB; leituras de constantes recusam peça escrita, reciclada, liberada no meio ou curta, e a liberação concorrente espera a leitura.
- `rt::prebuilt_compaction_tests`:
  - estruturas atualizáveis nunca ganham `ALLOW_COMPACTION` nem são compactadas;
  - só compacta tamanho escrito ≤ 90%;
  - a marca só aparece depois que a submissão terminou (ordem de fence);
  - o registro só muda uma vez e só se a geração não mudou (rebuild pendente, rebuild submetido, rebuild in-place, lista submetida duas vezes);
  - lista não submetida não publica;
  - faixas em compactação não recebem rebuild in-place.
- `drivercache`: política por RAM (24/31/32/64 GiB desligado; 8/15/16/23 GiB e desconhecido ligado) e precedência das chaves.

## Build e instalação

- Release: `cargo build --locked --offline --release -p larp --bin SantVi -j 4`, com `-C target-cpu=native`, LTO fat, `codegen-units=1`, `opt-level=3` e `VODKA_BUILD_ID=sant-next-05cb7953…`. O commit veio antes do build. Os avisos foram os mesmos da `dacc6c05` (`hdr.rs`, `overlay.rs`, `hudless.rs`). Log: `C-release.log`.
- Backup da `dacc6c05`: `S:\Sant-VI-dev\engenharia\next\v075-full\backup-dacc6c05\`, com `index.sha256` e `settings.ini.sha256`:
  - `bin\SantVi.exe` `079d34bf…`
  - `suporte\build.json` `d5a22527…`
  - `suporte\perfil.json` `b14fa0a6…`
  - `launcher\versoes.json` `9e7cbc09…`
  - `launcher\capacidades-builds.json` `43aab3ec…`
- Instalação atômica (`wave-c-install.py`): arquivo temporário + `os.replace`, conferência dos bytes de cada arquivo logo antes da troca e reversão automática em caso de falha. Arquivos trocados: `bin\SantVi.exe`, `suporte\perfil.json` (`6d6810fc…`), `suporte\build.json` (commit, `shaderCacheCommit`, epoch `a018883b…`), `versoes.json` (só a entrada `sant-vi-next`) e `capacidades-builds.json` (`builds[05cb7953]` copiado da `dacc6c05` com todos os campos, `installed.sant-vi-next.commit` atualizado e `builds[dacc6c05]` mantido). Recibo: `C-installed.json`.
- Dry-runs, ambos **ok**:
  - `jogar-versao.ps1 -Versao sant-vi-next -Seco` → `C-launcher-dry.json`
  - `jogar-sant-vi-next.ps1 -Config …\build.json -Modo seco` → `C-direct-dry.json`

  Os dois dão build `05cb7953`, `Hash-Ambiente` igual e 31 variáveis de lançamento, contra 54 antes. `cacheShadersPreparado` e `manifestoAnteriorEncontrado` mostram os mesmos valores de antes.
- `settings.ini`: SHA-256 `453f67a1…` antes e depois, inalterado.

## O que esperar na primeira partida

- Toda variável `LARP_*` fora de `RUNTIME_ONLY` entra na identidade do manifesto quente. Com a limpeza, o arquivo `warm-manifest-v2-<id>` muda uma vez. Os blobs continuam válidos, porque o nome segue a descrição do pipeline. Só o atalho de nomes é refeito nessa partida. Medir FPS só com "0 being made".
- Linhas novas no log: `residency: layered WDDM priorities`, `geometry: physical bytes per sparse mapping` (1 MiB esperado), `host ray tracing: prebuilt structures compacted…` (totais a cada 15 s: cópias, MB antes e depois, movidas, deixadas) e `driver shader cache: working-set trimmer` (`schedule=None` com 31 GiB).

## Riscos e reversão

- **Sem validação em jogo.** A compactação de RT é o item de maior risco, porque insere cópias na lista do título. O desenho só lê fontes cuja submissão terminou e só publica depois que a cópia terminou. Em travada, Xid ou TDR com RT, o primeiro A/B é `LARP_RT_COMPACT_PREBUILT=0`. Depois vêm `LARP_GEOMETRY_CHUNK_MB=4` e `LARP_RESIDENCY_PRIORITY=0`. Pelo lançador, uma chave nova precisa entrar junto no `suporte\perfil.json`, no hash do perfil em `suporte\build.json` e no `ambiente` do `versoes.json`. Sem isso, o `Hash-Ambiente` e a conferência de identidade recusam a partida.
- Reverter para `dacc6c05`: copiar os 5 arquivos de `backup-dacc6c05\` de volta, com o jogo fechado, e conferir pelo `index.sha256`.
