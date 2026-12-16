# Sant-VI Next · sombras RT locais e pilha dos workers

Instalação verificada em 2026-12-15T22:40:34-03:00. Branch `sant/v075-full`, base `102ef1b742eafd389e34928dca80779383a068da`, commit local `d0f1dc52393466bcf4bf04b8b89a4ac9e7e46415`. Árvore limpa e `git diff HEAD^ HEAD --check` sem erros. O processo que estava ativo na inspeção inicial terminou por conta própria. Não iniciei o jogo nem encerrei processos.

## Arquivos instalados

[SantVi.exe](C:/Sant-VI-dev/Sant-VI-Next/bin/SantVi.exe) com SHA-256 `ae10b832e6111207a0014231d4685a720a5637db465aa26798e3bee6419e9ef6`. Marcador conferido no executável da release e após a cópia `VODKA-BUILD-ID:sant-next-d0f1dc52393466bcf4bf04b8b89a4ac9e7e46415;`.

| DXIL e dump | SHA-256 |
|---|---|
| [002e93a6cc2aa355.compute.dxil](rtlocal-p0/002e93a6cc2aa355.compute.dxil.txt) | `0fa53036a60460cbb03952dc61020177f601e16490b59bdeea9fb5cc96bbc6bc` |
| [0e64f14fae060d04.compute.dxil](rtlocal-p0/0e64f14fae060d04.compute.dxil.txt) | `52fb7dc0720346d5f83230e47fc9ee2e230772f93c373e5274e88edbb14f8b40` |
| [96ccb14ef981fd85.compute.dxil](rtlocal-p0/96ccb14ef981fd85.compute.dxil.txt) | `03c71d9b1c7806409be52d1ca1b344eeea5bc66338c4640f652748a0b5d5c4ac` |
| [dbdbf36298727135.compute.dxil](rtlocal-p0/dbdbf36298727135.compute.dxil.txt) | `599776a481d678f90631c663115e190b77bb4cf02db59f871d1f8e21ff744eea` |

O pacote de testes, a release e a instalação contêm 196 arquivos. A comparação com o [inventário anterior](rtlocal-p0/original.json) preservou 192 arquivos byte a byte, incluindo Full `07c93bfb77fecebb` recompilado com SHA-256 `892295ba195c17b764f8d2c6fbe281fdd094bd9204feaa1b4ead236ee704a9c8`, os dois filtros e a variante direcional.

## Prova no DXIL

[DXC 1.8.2502.11](rtlocal-p0/dxc-version.txt), SDK 10.0.26100.0 x64, `-T cs_6_6 -E main -HV 2021 -O3 -Qstrip_reflect`. [Verificação](rtlocal-p0/proof.py) com `dxc -dumpbin` em cada binário e [resultados por linha](rtlocal-p0/proof.json).

- Half, linhas 7954–7963, e FullAdaptive, 14646–14655. Duas leituras `waveReadLaneFirst`, seguidas por dois conjuntos de duas comparações, `and i1` e `dx.op.waveAllTrue`. Nenhum desvio nesse trecho. Votos nas linhas 7959 e 7963, 14651 e 14655.
- Quarter tem XOR 1, 2, 4 e 16 nas linhas 9758, 9772, 9786 e 9800. Eighth tem XOR 1, 2 e 4 nas linhas 12843, 12857 e 12871. Há seis `waveReadLaneAt` por passo e zero `atomicrmw` em `addrspace(3)` nos dois módulos. Os testes de zero dos momentos foram preservados.
- Só o líder já usado para o atlas grava o parâmetro de filtro +512. Mantive as flags de histórico +672 porque há leituras e limpezas em caminhos distintos. Descritor +384, empacotamento do atlas e emissor Rust intactos.
- A reserva padrão da pilha nativa passou de 8 para 32 MiB. Wine continua com 64 MiB e os valores explícitos continuam válidos, inclusive 0. O código de saída informado, −1073741819 (0xC0000005), isoladamente não comprova estouro de pilha. A causa do crash, o FPS e o resultado visual aguardam evidência em jogo.

## Validação offline

Comando comum `cargo test --offline --locked -p`. Os quatro filtros concluíram com 181 aprovações, 2 ignorados e nenhuma falha na rodada final.

| Alvo | Aprovados | Ignorados |
|---|---:|---:|
| [larp-shader --test shadow_atlas](rtlocal-p0/atlas.log) | 8 | 0 |
| [larp-gpu --test v072_cache_compat](rtlocal-p0/compat.log) | 5 | 0 |
| [larp-gpu --lib pipeline](rtlocal-p0/pipeline-serial.log) | 141 | 2 |
| [larp --bin SantVi subrender](rtlocal-p0/subrender.log) | 27 | 0 |

Na [primeira execução](rtlocal-p0/pipeline.log), `flush_waits_for_writes_on_every_shard` observou 30 gravações pendentes após o limite de dois segundos. A suíte integral passou com `RUST_TEST_THREADS=1`, sem modificar o teste ou o timeout. Os dois ignorados dependem de recursos privados de teste. [Cargo recusou --bin larp](rtlocal-p0/subrender-requested.log) e indicou o binário declarado SantVi.

BLAKE3 das fontes de substituição e opções `9f3592a551ad93f3f8668a8bbb3065d7f060998a56fbe2f15ffb5cac003d4ed2`. Na cópia de compatibilidade, 14 arquivos aposentados foram excluídos e 86 textos normalizados para LF. Os DXILs ficaram binários. De 182 hashes esperados, mudaram somente quatro. O teste de tradução VSH5 passou. A identidade do executável mudou e a aceitação de PSOs pelo driver não foi medida.

[Release](rtlocal-p0/release.log) com `cargo build --offline --locked --release -p larp`, após o commit, CPU nativa, LTO fat, otimização 3 e uma unidade de geração. Finished `release` profile [optimized + debuginfo] target(s) in 6m 42s. Removi o diretório temporário `S:/Sant-VI-dev/engenharia/next/temp/target-rtlocalfix` após a auditoria.

## Backup e launcher

[Índice do backup](backup-102ef1b7/index.sha256) com oito arquivos verificados, incluindo o executável anterior `e4e01a274974b0ecc3a51ad03c89890570f7067049afd4392b6fbc009419a34d`. O [instalador local](rtlocal-p0/install.py) conferiu a ausência de SantVi, vodka e game_scarlett_master por Get-Process, preparou arquivos no mesmo volume, substituiu cada destino atomicamente com reversão em caso de erro e validou os hashes. A atomicidade é por arquivo. Não houve reversão.

- [build.json](C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json) com SHA-256 `69ef7a3750c4e08ef18cd339cc4d6e3bb5af738c540abd6f5f35a202a3769f38`
- [versoes.json](C:/Users/joaop/Projetos/Lancador/versoes.json) com SHA-256 `a66dda831210a6502b17dfa3261385e0789db149a82b520b0e104655e2817dc7`
- [capacidades-builds.json](C:/Users/joaop/Projetos/Lancador/capacidades-builds.json) com SHA-256 `7a64c28e16a9659b6e25afad251fb6b73619b3b983857f5643e16a8ae467b8f3`

Em build.json mudaram commit, buildId e cinco hashes. Em versoes.json mudaram somente commit, buildId e SHA-256 de sant-vi-next. Em capacidades-builds.json o commit instalado aponta para a nova revisão e a nova entrada em builds é idêntica à da base, que foi preservada. Comparei os três JSONs com o backup. A divergência anterior de bin/bindings.ini permanece, com SHA-256 real `bb6e346bcdd32b26c94e896bba97373e4617ade726fc5eda788b0b1d49562975` e esperado `e8e5cc000a42e822a9934f84888126dde2ce518d5196888a74f2d5ebe98aceb6`.

- [Catálogo](rtlocal-p0/post-launcher.log) com `jogar-versao.ps1 -Versao sant-vi-next -Seco` retornou 0.
- [Direto](rtlocal-p0/post-direct.log) com `jogar-sant-vi-next.ps1 -Config C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json -Modo seco` retornou 0.
- Planos idênticos entre si, com apenas o commit diferente dos [planos anteriores](rtlocal-p0/pre-plans.json). Console `series-s`, `manifestoAnteriorEncontrado=true` e `cacheShadersPreparado=false`. Epoch `a018883b3991082352b04d5beb92725f7c089198646656e80aa538b79aa22ead` e shaderCacheCommit `05cb7953e258c3d22bae8370c31145a79117e7b8` preservados.
- [Antes](rtlocal-p0/before.json) e [depois](rtlocal-p0/after.json) idênticos. SHA-256 de settings.ini `e9aca727db85d5568051852c9a4efdc1b052173a1945f64afff06e8a014087f9`. Cache com 119314 arquivos, 5435592205 bytes. Assinatura SHA-256 de diretórios, nomes, tamanhos, horários de modificação e SHA-256 de cada arquivo `19519a180b1769b4795026389b67650f195f2700f4e22daaa95e9393c1a7d9d2`. Perfil intacto.
