# Sant-VI Next · Wave B1

Branch `sant/v075-full` de `ced4b07b` até `e968e49f07f484e62e09db54dc955c34d7a9bdcc`. Sem push, instalação ou abertura do jogo.

- `177198d1` protege a leitura de peças recicladas, o envio de cópias, os bindings, a vida útil dos descritores, as barreiras e as matrizes de instância.
- `86b28792` preserva categorias menores que 64 MiB, pausa o trim durante compilações e libera até um par ocioso por segundo sob pressão do orçamento local. Mantém blocos de 64 MiB.
- `6501c223` habilita Off ↔ 2× para quem inicializou com o proxy XeFG. XeLL mantém a cadência. O Frame Warp direto pode voltar com a geração desligada. Uma reativação requer guias válidas e reinicia o histórico. A seleção do gerador continua sendo de inicialização.
- `e968e49f` adiciona testes de retenção por lista e de liberação após submissão simulada.

## Resultado por crate

Contagens do [workspace completo](S:/Sant-VI-dev/engenharia/next/v075-full/B1-final.log), incluindo testes de integração. Cada processo de teste conta uma vez.

| Crate | Passaram | Falharam | Ignorados |
|---|---:|---:|---:|
| larp | 110 | 0 | 1 |
| larp-core | 23 | 0 | 0 |
| larp-deflate | 1 | 0 | 0 |
| larp-formats | 98 | 0 | 2 |
| larp-game | 85 | 0 | 0 |
| larp-gpu | 1099 | 1 | 45 |
| larp-hle | 436 | 2 | 4 |
| larp-loader | 32 | 0 | 0 |
| larp-opus | 2 | 0 | 0 |
| larp-pe | 0 | 0 | 0 |
| larp-pipeline | 8 | 0 | 0 |
| larp-shader | 293 | 0 | 7 |
| larp-tracy | 0 | 0 | 0 |
| larp-ultrawide | 34 | 0 | 0 |
| Total | 2221 | 3 | 59 |

### Falhas na rodada completa

- `texevents::registry_tests::texture_reader_sizing_and_routing`
- `settings::menu::fov::tests::fov_previews_cancel_save_and_reset_without_changing_camera_mode`
- `settings::tests::bom_is_not_part_of_a_section_or_the_first_key`

A falha em texevents já estava documentada. Os testes de pipeline::blobs foram intermitentes no diretório temporário padrão. A [rodada GPU com temporários separados](S:/Sant-VI-dev/engenharia/next/v075-full/B1-gpu-isolated.log) registrou 1.094 aprovações, uma falha em texevents e 45 ignorados.

Os dois casos de HLE vêm da base da Wave A. O teste de FOV procura “Could not save” embora a mensagem esteja em português. O teste de BOM espera substituir a chave inicial sem seção, e a gravação atual adiciona outra em [picture]. Não houve edição de HLE na B1.

## Verificações adicionais

- [F10 com LARP_NEXT_INI=1](S:/Sant-VI-dev/engenharia/next/v075-full/B1-ini.log) passou isoladamente.
- [GPU com diagnostics](S:/Sant-VI-dev/engenharia/next/v075-full/B1-diag-final.log) teve 1.117 aprovações, uma falha em texevents e 45 ignorados.
- Passaram seis testes isolados de D3D12 para descritores, barreiras, publicação e upload. Na RTX 5060 Ti passaram os testes de unmap com filas sobrepostas e LARP_TILES_AFTER_COPIES em 0 e 1. O padrão global foi preservado.
- [Readback de RT](S:/Sant-VI-dev/engenharia/next/v075-full/B1-decode_and_positions_enforce_bounds_and_nan_sanitize_on_gpu.log) passou. Sem validação visual em gameplay, medição de FPS ou alternância em sessão real.

## Ambiente dos testes

Cargo offline e locked, quatro jobs, uma thread de testes, prioridade abaixo do normal. A execução completa usou --no-fail-fast para continuar após as falhas. CARGO_TARGET_DIR apontou para `C:\Sant-VI-dev\Next-build\target`.

Para executar a integração com o nome atual do binário, CARGO_BIN_EXE_vodka apontou para o SantVi.exe de debug. O teste de compatibilidade usou o PSModulePath do Windows PowerShell e VODKA_SHADER_REPLACE_DIR apontando para a cópia de teste B1-compat-lf. O pacote do diretório de debug tinha 86 arquivos de texto com CRLF. Após normalização para LF apenas nessa cópia e exclusão dos itens aposentados segundo a lista do projeto, os 182 hashes coincidiram, todos os DXIL sem mudanças. [Os cinco testes de compatibilidade passaram](S:/Sant-VI-dev/engenharia/next/v075-full/B1-compat-verified.log).

## Arquivos alterados

- [crates/larp-gpu/src/descriptor.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/descriptor.rs)
- [crates/larp-gpu/src/descriptor/host.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/descriptor/host.rs)
- [crates/larp-gpu/src/descriptor/stage.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/descriptor/stage.rs)
- [crates/larp-gpu/src/dlssfg.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/dlssfg.rs)
- [crates/larp-gpu/src/draw.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/draw.rs)
- [crates/larp-gpu/src/drivercache.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/drivercache.rs)
- [crates/larp-gpu/src/framewarp.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/framewarp.rs)
- [crates/larp-gpu/src/heaps.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/heaps.rs)
- [crates/larp-gpu/src/host.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/host.rs)
- [crates/larp-gpu/src/list.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/list.rs)
- [crates/larp-gpu/src/overlay/perf.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/overlay/perf.rs)
- [crates/larp-gpu/src/pager.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/pager.rs)
- [crates/larp-gpu/src/pieces.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/pieces.rs)
- [crates/larp-gpu/src/reflex.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/reflex.rs)
- [crates/larp-gpu/src/resource.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/resource.rs)
- [crates/larp-gpu/src/rt.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/rt.rs)
- [crates/larp-gpu/src/shadow.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/shadow.rs)
- [crates/larp-gpu/src/xefg.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/xefg.rs)
