# Sant-VI Next · instalação dos pacotes A, B e C

Instalação conferida em 2026-12-16T18:38:23-03:00. Branch `sant/v075-full`. Commit local `91540b50d14db9d06dbc6c141ff567473ac9bfca` sobre `d0f1dc52393466bcf4bf04b8b89a4ac9e7e46415`, sem push. Árvore limpa e `git diff --check HEAD^ HEAD` sem erros. O GTA VI permaneceu fechado durante o trabalho.

**Resultado offline** — 1.633 testes aprovados, 50 ignorados e nenhuma falha na rodada final. Mudaram dois DXILs entre 196 arquivos. Cache integral conferido, sem reconstrução global VSH5. A fidelidade visual, o desempenho e o comportamento em falha real de GPU continuam sem medição em partida. Não há garantia experimental de zero regressão de FPS ou de imagem.

## A · estabilidade, diagnóstico e DS4

- DRED em `host::fail` quando o dispositivo foi removido e o diagnóstico de hardware já está ativo, inclusive em modo `hw`. A coleta adicional evita textos repetidos, usa a fila sem esperar por sua trava e aceita listas vazias. Sem forçar instrumentação DRED na inicialização. Com DRED desligado não se recuperam breadcrumbs que o driver não registrou. Sem TDR provocado.
- `fixup_miss` na versão conhecida 1.0.2.1. Confere a identificação da imagem e os bytes do trap e do chamador, lê memória pelo mecanismo de diagnóstico do Next e registra a primeira ocorrência, sem alterar o tratamento da exceção. Pode ser desativado por `LARP_FIXUP_MISS_REPORT=0`.
- HAGS consultado por LUID do adaptador escolhido e WDDM 2.7. A preferência HwSchMode é somente leitura. Estado efetivo desconhecido quando a consulta falha. O log de sessão explica `pso_wait_ms` e o limiar de hitch já existente. Nenhuma mudança na compilação de PSOs.
- SDL limpa o pedido dos motores junto com a desconexão, ignora pedidos durante a vacância e preserva os outros slots. Teste de substituição imediata no mesmo índice. A ajuda de Automático no F10 contém o texto pedido. Sem ensaio físico de DS4.
- Paginação #120 com prazo compartilhado de 2 s para o fallback de CPU de um lote, evento não nulo, alternativa de consulta de 1 ms e tratamento separado de remoção do dispositivo. Se a espera falhar, a lista não é enviada. O prazo não limita chamadas internas do driver nem uma espera já enfileirada na GPU.
- Publicação bindless com espera de até 50 ms, suspensão de novas admissões assíncronas após timeout até a drenagem e uso da amostra de orçamento já existente. O ticket por heap e slot conserva a fence, revalida registro e geração e refaz o descritor depois da cópia. Uma promoção do mesmo registro pode manter o recurso anterior. Um slot novo pendente usa nulo tipado até a republicação, com possibilidade de ausência temporária da textura em caso de atraso. Slots de lista sem republicação têm espera final limitada. O caminho rápido `made_ready` continua ativo. A promoção de mips invalida o histórico por endereço e a geração do SRV colocado.
- Sombras RT locais usam o nível efetivo na primeira aplicação. Quando o início em Baixo não garante o pool maior, o F10 salva a opção e exibe aplicação ao reiniciar. Médio ou superior no início mantém mudanças ao vivo. Correções P0 do atlas preservadas.
- Registro de 48 bytes em `heap_events.rs`. Quando a lista livre contém a sentinela de 17 bits, mantém o índice anterior com a máscara do título e deixa o pedido de reconstrução pendente. A leitura é preventiva e não reserva o slot atomicamente. Pode haver material antigo até a próxima tentativa. Não foi importado o descarte de registros.
- `bufahead.rs` ficou fora. O worker especulativo poderia reter cópias adicionais e disputar CPU em 6C/12T, sem evidência de segurança na reutilização de endereços ou de benefício na placa de 8 GB.

## B · duas substituições e um diagnóstico passivo

[Compilação seletiva](portes-abc/compile.py) com `C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/dxc.exe`, [versão](portes-abc/dxc-version.txt) 1.8.2502.11, `-T cs_6_6 -E main -HV 2021 -O3 -Qstrip_reflect`. Só foram recompilados os dois HLSLs abaixo. [Verificação DXIL](portes-abc/proof.json) com `dxc -dumpbin`, [inventário inicial](portes-abc/original.json) e [inventário final](portes-abc/after-shaders.json).

- [Água W1](portes-abc/6871d6e4b3ac9a10.compute.dxil.txt) exclui NaN e infinito das seis somas e do denominador, protege as saídas e limita as fatias ao intervalo inclusivo 0–67. Mantém a eleição por `inc` para entradas finitas e as opções matemáticas originais. A mudança do Darner para `go` alteraria participantes mesmo com dados válidos. As 19 barreiras e 26 operações de gravação de textura se mantêm. Os novos predicados têm custo GPU não medido.
- [Sombra fullres](portes-abc/4e816e1ef600ddcf.compute.dxil.txt) reúne as duas Wave32 no grupo de 64. Mínimo, somas e uniformidade usam 32 bytes compartilhados e reaproveitam a barreira existente, sem as três barreiras adicionais do Darner. O dump confirma oito palavras lidas e o recíproco de 64. Cinco barreiras e quatro gravações de textura antes e depois. Sem mudanças nos limites de heap ou nas interfaces.
- Espelho `f0c91b4d2578f5bf` somente registra se o pipeline foi criado e se usou replacement, fallback ou lean. Nenhuma mudança de máscara, shader, bindings ou classificação visual.

`validate_shaders` aprovou o pacote, inclusive a variante NVIDIA. Os 194 arquivos restantes mantiveram seus SHA-256, incluindo todos os sidecars. O teste de compatibilidade usou uma cópia temporária com 182 itens ativos, sem os 14 aposentados e com normalização LF apenas de texto. O BLAKE3 das fontes de substituições e opções mudou para `dcc0fe32ba0f98d0bb960fa3517e489f511dce2d3e1bad745f43d7013c6c0c5f`. Os testes de versão, emissor e chaves de pipeline permaneceram intactos. O driver pode criar PSOs específicos dos dois programas.

## C · limpeza restrita

Removidos o contador, o bucket e o getter sem consumidor de `respriority.rs` e as gravações e declaração de `XELL_OK`. `parse_off` em `hudless.rs` ficou sob `cfg(test)`. Mantidos prioridade WDDM, XeLL, as quatro chaves do manifesto v2 (`LARP_NVPROFILE_READONLY`, `LARP_S32_FRONTIER`, `LARP_S3_PLAN` e `LARP_S3_COST_EPOCH`), VSync, entrada e qualidade. Sem VSH4, #133, #83 integral, novos limites de qualidade ou desligamento automático de RT. A política adaptativa de mips preexistente foi preservada.

## Validação

Comando comum `cargo test --offline --locked`, `RUST_TEST_THREADS=1`, no diretório de compilação temporário pedido. As contagens excluem repetições e subprocessos internos.

| Execução | Aprovados | Ignorados |
|---|---:|---:|
| [larp-gpu --lib](portes-abc/final.log) | 1136 | 45 |
| [larp-hle --lib](portes-abc/final.log) | 441 | 4 |
| [larp-loader --lib](portes-abc/final.log) | 39 | 0 |
| [larp --bin SantVi heap_events](portes-abc/records.log) | 2 | 1 |
| [larp-gpu --test v072_cache_compat](portes-abc/compat.log) | 5 | 0 |
| [larp-shader --test shadow_atlas](portes-abc/atlas.log) | 8 | 0 |
| [larp-shader --test texture_repairs](portes-abc/repairs.log) | 2 | 0 |

[Primeiro ensaio](portes-abc/paging.log) corrigido com o registro de um objeto real na montagem de teste de SRV colocado. As regressões usam fences D3D12 controladas, inclusive após poda, sobrescrita, liberação e destruição do heap. [Primeira suíte](portes-abc/all.log) reproduziu duas falhas anteriores. A expectativa de leitores em 16 CPUs lógicas foi alinhada à política de `mips::pool_workers`, com testes adicionais em 17 e 24 e sem mudar o número de workers. A limpeza do diretório de teste de teclado retornou erro 145 em S. A repetição integral com o TEMP padrão passou sem alterar o teste de teclado. Os testes HLSL verificam o código e modelos numéricos offline, sem capturas do jogo.

## Release, backup e instalação

[Release](portes-abc/release.log) após o commit, `cargo build --offline --locked --release -p larp --bin SantVi`, CPU nativa, LTO fat, nível 3, uma unidade de geração e quatro jobs. Finished `release` profile [optimized + debuginfo] target(s) in 7m 14s. Marcador conferido na release e no binário instalado `VODKA-BUILD-ID:sant-next-91540b50d14db9d06dbc6c141ff567473ac9bfca;`. O diretório `S:/Sant-VI-dev/engenharia/next/temp/build-abc-20261216` foi removido.

[Índice SHA-256 do backup](backup-d0f1dc52/index.sha256) e [instalador](portes-abc/install.py). Seis arquivos guardados e conferidos antes das trocas. A substituição é atômica por arquivo no mesmo volume, com reversão em caso de falha. Sem transação única entre arquivos. Nenhuma reversão necessária. Destinos no runtime `C:/Sant-VI-dev/Sant-VI-Next` e para as linhas launcher em `C:/Users/joaop/Projetos/Lancador`. O aplicativo e o executável do launcher ficaram fora do procedimento.

| Arquivo | SHA-256 anterior | SHA-256 instalado |
|---|---|---|
| bin/SantVi.exe | ae10b832e6111207a0014231d4685a720a5637db465aa26798e3bee6419e9ef6 | 1220a7128530f262832578a24eb5e5dc7561042cf05bfbbe45761d7b55347921 |
| bin/shader-replace/4e816e1ef600ddcf.compute.dxil | c232d4ad6225e4bcb44b192019a98d8cc4bd3d850b1badd0279170d49dfd0cbb | 4dfe2d8c92c4eafed18509c5e3e14eb4bdd9561f06d265d8c848bb5450b321c2 |
| bin/shader-replace/6871d6e4b3ac9a10.compute.dxil | f8413fd5efafc3055aba1c6f06e315f3e8ec3d240523239729d18e6cb66129f8 | 0177e87a6ca3e471e8e9bd4c1e9420679aa339d35990508eb0926d94157f5c4d |
| suporte/build.json | a04d254566ac59b9636259b897f315cd1375423b7fd54831a302e9d024081641 | 896d58d57a6a8c668118fdf4d9af56b28ac06e26135d4fac3db539b60d2d5df1 |
| launcher/versoes.json | a66dda831210a6502b17dfa3261385e0789db149a82b520b0e104655e2817dc7 | d908e5dc7971ff9aeb0e16c7dd0e75d970b92e2c332ba6a676cb609bdd54e2b1 |
| launcher/capacidades-builds.json | 7bec7b9c8abe730d25944eed10248325e212afcc28343df828aa4ad0894de725 | ece0b727138bbbe586185ed80bf0208065ed3e1f7d1b2ec0409ae48a36b1ad02 |

`build.json` manteve `bin/dlss/nvngx_dlssnr.dll` com SHA-256 `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f`. `versoes.json` recebeu apenas a identidade e o hash do runtime Next. Em `capacidades-builds.json`, `installed.sant-vi-next.commit` aponta ao novo commit e `builds` contém uma cópia exata das capacidades anteriores. A divergência anterior do hash de `bin/bindings.ini` em relação ao manifesto foi preservada. SHA-256 real `bb6e346bcdd32b26c94e896bba97373e4617ade726fc5eda788b0b1d49562975` e cadastrado `e8e5cc000a42e822a9934f84888126dde2ce518d5196888a74f2d5ebe98aceb6`.

[Perfis, saves, configurações e mods antes](portes-abc/preserved-before.json) e [depois](portes-abc/preserved-after.json) idênticos. [Cache antes](portes-abc/before.json) e [depois](portes-abc/after.json) com 119514 arquivos e 5791894718 bytes. SHA-256 da árvore, incluindo caminhos, tamanhos, horários de modificação e SHA-256 dos conteúdos, `7d3154e979d2653be6084b32c8dfcec4f0e9aee27f4ea3d97f2484267fbd1d05`. Epoch `a018883b3991082352b04d5beb92725f7c089198646656e80aa538b79aa22ead` e shaderCacheCommit `05cb7953e258c3d22bae8370c31145a79117e7b8` preservados.

## Launcher em modo seco

`jogar-sant-vi-next.ps1 -Config C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json` com [`-Console series-s -Modo seco`](portes-abc/post-series-s.log) e [`-Console series-x -Modo seco`](portes-abc/post-series-x.log). Ambos retornaram 0, `manifestoAnteriorEncontrado=true` e `cacheShadersPreparado=false`. Os [planos anteriores](portes-abc/pre-plans.json) e [posteriores](portes-abc/post-plans.json) de cada console diferem apenas pelo commit. Nenhuma partida iniciada.
