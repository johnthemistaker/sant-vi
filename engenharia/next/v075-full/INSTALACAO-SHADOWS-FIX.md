# Sant-VI Next v0.7.5 · correções de sombras e gravação paralela

Instalação local verificada em 15/12/2026 às 21h30. O jogo e a interface do Sant Launcher permaneceram fechados. Os dois modos secos PowerShell passaram. O verificador Python independente continuou recusando o mesmo arquivo de controles que já divergia antes.

## Identidade e arquivos instalados

- Branch `sant/v075-full` em `S:/Sant-VI-dev/engenharia/next/src`
- Base `130a87718083f1a615871d0cd813f4a846a5d854` com SHA-256 do executável `8a137a5f639e5df81dc4ee7500744ce8fb58cbd4cce0580dccbe0db1c351f5c6`
- Commit único `102ef1b742eafd389e34928dca80779383a068da` com 14 arquivos e `git diff --check` limpo
- Identificador lido na release e no executável instalado `VODKA-BUILD-ID:sant-next-102ef1b742eafd389e34928dca80779383a068da;`
- [SantVi.exe](C:/Sant-VI-dev/Sant-VI-Next/bin/SantVi.exe) com SHA-256 `e4e01a274974b0ecc3a51ad03c89890570f7067049afd4392b6fbc009419a34d`

| Passe | Arquivo em bin/shader-replace | SHA-256 novo |
|---|---|---|
| Half | `002e93a6cc2aa355.compute.dxil` | `4acb8c74c1ef58f8ac8c932005b8ff78b2d35c4418c2f721c3e4a527318206ff` |
| Full | `07c93bfb77fecebb.compute.dxil` | `892295ba195c17b764f8d2c6fbe281fdd094bd9204feaa1b4ead236ee704a9c8` |
| Quarter | `0e64f14fae060d04.compute.dxil` | `11a4b4eaf90f26e33d3834c4238827ab0f687c7b9e156a7c32878fdd6797abee` |
| Eighth | `96ccb14ef981fd85.compute.dxil` | `05c6552e8122994dd100fdb4096ab1f2b83803082714a51203714f00a01ab2cf` |
| FullAdaptive | `dbdbf36298727135.compute.dxil` | `8d8bf3bafef3137e2828fbe93189c31f4daf16491ce48d1b25976f169ba18ee7` |

## Integração

Diffs obtidos por `gh pr diff` no repositório `skuza-oss/vodka` — [#1614](shadows-fix/1614.diff), [#2460](shadows-fix/2460.diff), [#3051](shadows-fix/3051.diff), [#3186](shadows-fix/3186.diff), [#2438](shadows-fix/2438.diff), [#3009](shadows-fix/3009.diff).

- Atlas local RT. Half, Quarter, Eighth e FullAdaptive recebem a entrada do líder ativo de cada tile por operações de wave. Full combina as duas Wave32 de cada grupo de 64, inclusive o voto de histórico, antes da decisão de alocação. Os seis blobs de fonte conferem com os diffs.
- Lighting mantém quatro segmentos e o dimensionamento de seis workers da máquina. Viewports privados por papel, Past46 padrão, preservação de DIL em A2, prioridade do produtor no LPT e desconto da espera na EMA. No pop dinâmico Full, C respeita B também quando A2 já saiu. Há teste de regressão.
- P11 continua em duas partes. A reproduz EndRenderTargets e volta ao cleanup nativo. B solicita a UAV da cor da cena após o CBV de GI e antes do céu. A [inspeção do código da release](shadows-fix/tracker.log) confirma o temporário alinhado de oito bytes, a cópia de seis bytes com cauda zero, o marcador de alteração e o pedido 0x105. Os sete checks e dois pontos de chamada [coincidem com o PE local](shadows-fix/audit.log). A união textual antes dos refinamentos locais reproduziu o blob `10865759f20dfbfa457e7a0f2021b75a604833a5` do relatório B. `LARP_P11_SCENE_UAV` é runtime-only.
- `LARP_LEAN_SHADERS` permanece vazio por padrão. O guard solar NVIDIA tem precedência. A lista explícita segue participando da identidade do manifesto.
- Uploads de geometria em preparo e enfileirados contam separadamente. A submissão só descarrega os enfileirados e o cancelamento acorda quem aguarda. Permanecem o limite nominal de 256 MiB, a exceção de timeout e as proteções Wave C de geração e leitura de constantes.
- Sem mudanças no emissor, shader direcional 191ecaed66eea3b1, variante instalada nvidia-od, HUD-less, Frame Warp, RT, menu, parâmetros de qualidade, configurações ou saves.

## Testes e compilação

Comando comum `cargo test --offline --locked -p` seguido de cada alvo abaixo. O binário declarado é SantVi.

| Alvo e filtro | Aprovados | Ignorados | Falhas |
|---|---:|---:|---:|
| [larp --bin SantVi subrender](shadows-fix/subrender.log) | 27 | 0 | 0 |
| [larp-shader --test shadow_atlas](shadows-fix/shadow_atlas.log) | 6 | 0 | 0 |
| [larp-gpu --test v072_cache_compat](shadows-fix/v072_cache_compat.log) | 5 | 0 | 0 |
| [larp-gpu --lib pipeline::host](shadows-fix/pipelinehost.log) | 26 | 0 | 0 |
| [larp-gpu --lib pipeline::manifest](shadows-fix/pipelinemanifest.log) | 18 | 0 | 0 |
| [larp-gpu --lib pieces](shadows-fix/pieces.log) | 10 | 0 | 0 |
| [larp-gpu --lib framewarp](shadows-fix/framewarp.log) | 49 | 1 | 0 |
| [larp-gpu --lib rt::](shadows-fix/rt.log) | 68 | 4 | 0 |
| Total dos filtros | 209 | 5 | 0 |

Os cinco ignorados correspondem a quatro testes de dispositivo ou isolamento e um microbenchmark. A primeira chamada de compatibilidade não achou Get-FileHash. O [log inicial](shadows-fix/v072-first-psmodulepath.log) foi preservado. Repetição com PSModulePath do Windows PowerShell passou. Em uma cópia temporária via VODKA_SHADER_REPLACE_DIR, os 14 arquivos aposentados foram excluídos e 86 textos foram normalizados para LF, como no procedimento B1. Nenhum DXIL foi normalizado. As 182 linhas históricas continuam no teste, com cinco substituições exatas de SHA-256 e 177 hashes inalterados. BLAKE3 confirmado de fontes e opções `de1ed286d085f02992a2f37b5b621bece5bb234eb3b5a1faab2d39b7f06137dd`.

DXC 1.8.2502.11 do SDK 10.0.26100.0 x64 com `-T cs_6_6 -E main -HV 2021 -O3 -Qstrip_reflect`. Antes dos patches reproduziu [os controles 02737aba304c298a e Full](shadows-fix/controls.txt). O [dump dos cinco DXILs](shadows-fix/dxil.log) confirma Wave32. Conferência dos 196 arquivos na saída de teste, na release e na instalação contra o [inventário anterior](shadows-fix/original.json) e os [cinco hashes recalculados](shadows-fix/new.json). Os outros 191 arquivos permaneceram idênticos.

[Release offline](shadows-fix/release.log) em 5m 49s por `cargo build --offline --locked --release -p larp`, quatro jobs, CPU nativa, LTO fat, otimização 3 e uma unidade de geração de código. CARGO_TARGET_DIR, TEMP e TMP em `S:/Sant-VI-dev/engenharia/next/temp/target-shadowfix`. Diretório removido depois da verificação. O build.rs também mantém sua saída compartilhada habitual em `src/target/shader-replace`.

## Backup, instalação e verificação

[Índice SHA-256 do backup](backup-130a8771/index.sha256) em `S:\Sant-VI-dev\engenharia\next\v075-full\backup-130a8771`. Nove arquivos conferidos, incluindo executável, cinco DXILs originais, build.json, perfil.json e versoes.json. Ausência de SantVi, vodka e game_scarlett_master conferida antes e depois da troca. Arquivos preparados no mesmo volume, substituição atômica por arquivo com reversão em caso de falha. Sem transação única entre diretórios. Nenhuma reversão foi necessária.

Os dois JSONs não tinham campo próprio de build ID. Foi incluído `buildId` com o valor `sant-next-102ef1b742eafd389e34928dca80779383a068da` junto ao commit. Em build.json foram atualizados os seis hashes. Em versoes.json apenas a entrada sant-vi-next recebeu a nova identidade e o hash do executável. As 29 chaves de ambiente, as demais entradas, perfil.json, epoch `a018883b3991082352b04d5beb92725f7c089198646656e80aa538b79aa22ead` e shaderCacheCommit `05cb7953e258c3d22bae8370c31145a79117e7b8` ficaram iguais.

- [Catálogo](shadows-fix/post-launcher.log) — `jogar-versao.ps1 -Versao sant-vi-next -Seco`, código 0.
- [Rota direta](shadows-fix/post-direct.log) — `jogar-sant-vi-next.ps1 -Config C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json -Modo seco`, código 0. Ambos os planos coincidem e só diferem dos anteriores pelo commit. Series S, 1920×1080, DLSS FG 2×, RR ligado e Frame Warp desligado. manifestoAnteriorEncontrado=true e cacheShadersPreparado=false, como antes.
- [Python antes](shadows-fix/pre-python.log) e [depois](shadows-fix/post-python.log) — `python -B suporte/iniciar.py --dry-run`, código 1 em ambos. O arquivo bin/bindings.ini tem SHA-256 `bb6e346bcdd32b26c94e896bba97373e4617ade726fc5eda788b0b1d49562975` e o manifesto espera `e8e5cc000a42e822a9934f84888126dde2ce518d5196888a74f2d5ebe98aceb6`. Única divergência entre os arquivos do manifesto e o disco. O arquivo e a referência a ele foram preservados.
- `partida/data/7952987A/settings.ini` com SHA-256 `e9aca727db85d5568051852c9a4efdc1b052173a1945f64afff06e8a014087f9` antes e depois. Perfil com SHA-256 `6d6810fc8d9fede77a3986c1b6f60906b9b8b8ed714e9aa26876d20c76a5a2ad`.
- [Cache antes](shadows-fix/before.json) e [depois](shadows-fix/after.json) com 119291 arquivos, 5000115431 bytes e a mesma assinatura SHA-256 de diretórios, nomes, tamanhos, horários de modificação de arquivos e hashes individuais `d0a9d54d0bb0767d53dd773f4c261dc2604ad44dac6ed4bafa84afb795abc141`.

Os testes preservam VSH5, chave v2 e entradas do tradutor. Um executável novo muda a identidade do manifesto de aquecimento e os cinco DXILs podem exigir novos PSOs. A execução offline não mede hits futuros, a eliminação visual dos artefatos nem o impacto em FPS.
