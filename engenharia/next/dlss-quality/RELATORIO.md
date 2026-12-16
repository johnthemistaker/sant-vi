# DLSS, DLSS-G e Ray Reconstruction na Sant-VI Next: auditoria de qualidade visual

Data: 15/12/2026. Base instalada: `7cb5b2d9` (`sant/reflex2-fg-pacing`). Correção: branch local `sant/dlss-quality`, commits `0f1c3b73` e `f72e1d67` (sem push). O jogo não foi aberto.

Situação da instalação: ver [Instalação e verificação](#instalação-e-verificação) no fim.

## Resumo

| Sintoma / pedido | O que achei | O que mudou |
| --- | --- | --- |
| DLSS-G "mais feio" que o XeFG: bordas, halos e fantasmas, principalmente no HUD | **Causa principal.** O jogo desenha a interface (minimapa, marcadores, legendas, avisos) **dentro** da textura que apresenta, com um triângulo de composição (`0602c2384acbb3b2` + `a78d088fa55aa495`). A Next marcava como `HUDLessColor` uma cópia dessa textura, ou seja, **com o HUD dentro**. Para o DLSS-G, HUD-less e backbuffer eram iguais: ele não via interface nenhuma e movia o HUD com os vetores de movimento da cena. Daí os textos e o minimapa borrados, os halos na borda do HUD e os fantasmas onde o HUD fica sobre geometria em movimento. | Novo `hudless.rs` (porte do larp-more-better v0.5.0 / Clancy, mesmo jogo e mesmos hashes). A cor é copiada imediatamente antes da composição da interface e vai para o DLSS-G como `HUDLessColor`. São só uma cópia e as barreiras dela: nenhum shader ou PSO muda. `LARP_FG_HUDLESS=0` volta ao comportamento antigo. |
| Matrizes `clip_to_prev_clip` / `prev_clip_to_clip` e câmera | A convenção está **correta**: vetores-linha (`v * M`, como o `float4x4` row-major do Streamline), câmera destra (`w = -z`), Z invertido (perto = 1, longe = 0) e inversa exata. Um teste novo reprojeta um ponto do mundo entre duas câmeras (giro e translação), com Z invertido e normal. | Nada mudou no cálculo. A projeção virou uma função testável (`projection`). `LARP_DLSSG_CLIP_HISTORY=identity` continua disponível para A/B. |
| Por que o Clancy usa identidade | No Clancy HEAD (`0d66ded`, v1.9.1) a câmera é **opcional** (`CLANCY_SLFG_CAMERA=1`, desligada). O comentário do autor diz que um jogador viu rastro na placa do carro **sem** câmera, outro viu mais rastros **com** câmera, numa versão que também posicionava a imagem errado em janela com barras. Não é prova de erro de convenção: é um teste inconclusivo. A VODKA (HEAD `bd9b7c2`) passa as matrizes, como a Next. | Mantido o padrão com câmera: nenhum dado mostra que a identidade melhore as bordas no Streamline 2.14. Para comparar numa partida, use `LARP_DLSSG_CLIP_HISTORY=identity`. |
| `mvec_scale`, jitter, flags | Iguais aos das três referências: vetores normalizados pelo tamanho da textura de vetores (`scale / vectors_size`), jitter em pixels de render, `motion_vectors_jittered` pelo flag do FFX, `dilated = 0`, `depth_inverted` pelo flag, `camera_motion_included = 1`, `motion_vectors_3d = 0`. Profundidade marcada com extensão de render, vetores com a extensão deles e HUD-less com a da janela. | Nada a corrigir. |
| `LARP_DLSS_PRESET=K` com Ray Reconstruction | **Não chega ao RR.** O RR usa as chaves próprias `RayReconstruction.Hint.Render.Preset.*`, com `LARP_RR_PRESET`, padrão F (RR2, o padrão da NVIDIA em `nvsdk_ngx_defs_dlssd.h`). O K vai só para o SR. Achado menor: o parser do RR aceitava letras de SR (J, K, L, M) e as removidas (A, B, C). O NGX trata essas como "reverts to default". | O parser aceita só Default, D, E e F. Qualquer outro valor vira F, com um aviso no log. Teste novo. |
| Ultra Quality (0,77) no NGX | 0,77 vai como `PerfQualityValue = MaxQuality (2)` no SR e no RR. O NGX recusa `UltraQuality (4)` com `0xBAD00010`. A VODKA e o larp-more-better fazem o mesmo. O tamanho real de render vai em `Width/Height` e no subrect. | Correto. Teste novo para 1080p a 0,77. |
| Máscara reativa no DLSS SR | A Next passava a máscara reativa **do FSR** do jogo como `DLSS.Input.Bias.Current.Color.Mask` do SR. Essa máscara cobre transparências e folhagem, e o DLSS para de acumular histórico nessas áreas, o que dá bordas serrilhadas e cintilantes. O larp-more-better deixa isso opcional e desligado (`LARP_DLSS_REACTIVE`). Clancy e VODKA nunca passam a máscara ao SR. | Opcional e desligada por padrão (`LARP_DLSS_REACTIVE=1` religa). **O RR continua recebendo a máscara**, por causa do conserto dos vidros de carro (`08aa0a43`). |
| Exposição, sharpness, reset, parâmetros de avaliação do RR | `auto_exposure` liga quando o jogo pede ou quando falta a textura de exposição. `pre_exposure` só passa se for finito e maior que zero. `Exposure.Scale = 1`, `Sharpness = 0`. Guias, matrizes e `Reset` batem com o `dlssd.rs` do Clancy. O `Feature` é liberado só quando a última lista que o avaliou terminou (as listas seguram uma referência). É a mesma sincronização das referências. | Nada a corrigir. As correções "#37/#55" citadas no pedido não existem no código-fonte do larp-more-better v0.5.0 (não há essas referências no código nem nos docs). O que o v0.5.0 tem de RR (preset F, Ultra Quality como MaxQuality, preset 0 sem hints) já está na Next ou entrou agora. |
| HUD F9: Warp "indisponível" com FG | A pausa do Frame Warp durante a geração de quadros aparecia como falha. | Mostra **"pausado (FG)"**. |
| HUD F9: "thread mais ocupada 0%" | **Bug de offset.** O leitor de `SystemProcessInformation` lia o PID em `0x68` (`UniqueProcessKey`). O certo é `0x50` (`UniqueProcessId`). O processo nunca era encontrado. | Lê `0x50` e confere o `ClientId.UniqueProcess` de cada thread. Parser isolado e testado com buffers sintéticos. |
| HUD F9: rótulo "33,3 ms" sobre a curva | O rótulo ficava dentro da área do gráfico. | O rótulo fica numa calha de 48 px à esquerda e a curva começa depois dela. Teste de geometria. |
| Crash `0x887A0005` após 2 h (SantVi.exe sem perfil, heap de 512 MiB) | O comando antigo fazia `valor \| 0x40000000`, ou seja, ligava **1 GiB**. A partir de 1 GiB, um OR com 2 GiB daria 3 GiB. | `SantVi.exe nvprofile` grava **2048 MiB** por padrão. `--mb 1024` grava o menor. Um valor maior que já esteja no perfil é mantido. O `Configurar Shader Heap NVIDIA (Admin).cmd` continua igual e passa a aplicar 2048 MiB. **Ainda é preciso rodá-lo como administrador uma vez.** |

## A causa principal em detalhe: o HUD dentro da HUD-less

O Streamline descobre onde está a interface comparando o backbuffer com a `HUDLessColor`: o que difere é UI e não é interpolado. Na Next, a HUD-less era feita em `dlssfg.rs` copiando `shown.texture`, "a imagem do jogo antes dos planos de interface". Os planos (legendas e o painel F9) entram depois, então a diferença existia para eles. Mas o HUD do mundo (minimapa, marcadores, prompts, textos) é desenhado pelo próprio jogo **na mesma textura**, por um draw de um triângulo, antes do present. O larp-more-better e o Clancy já tinham identificado esse draw pelos hashes `0602c2384acbb3b2` e `a78d088fa55aa495`.

O XeFG da Next recebe a mesma entrada (`UI_MODE_BACKBUFFER_HUDLESS` com a mesma cópia), então também interpola o HUD. Mas ele interpola de outro jeito e o artefato é menos visível. Esta rodada corrige só o DLSS-G, que foi o pedido. Levar a mesma cópia ao XeFG é uma mudança pequena, listada para a Onda 2.

Como funciona agora (`hudless.rs`, `draw.rs`, `host.rs`, `dlssfg.rs`):

1. No present, enquanto o DLSS-G está pedido, a textura apresentada é registrada (`hudless::presented`).
2. Num draw de um triângulo, sem profundidade, para uma textura apresentada e com os dois hashes da composição, a textura é copiada antes do draw para uma de quatro texturas nossas. O layout vem de `HostList::layout_of_now` e a cópia fica entre barreiras de ida e volta (`barriers::around`). É uma cópia por lista.
3. Quando a lista é submetida, a cópia passa a ser candidata. O present seguinte pega a primeira cópia dessa textura e descarta as outras: uma cópia nunca sobra para o quadro seguinte.
4. No `streamline_frame`, a cópia substitui `shown.texture` como origem da HUD-less: cópia direta em 1080p, desenho esticado quando a janela tem outro tamanho. Se houver Frame Warp, tamanho diferente, nenhuma cópia ou `LARP_FG_HUDLESS=0`, vale o caminho antigo.
5. Log: a cada 10 s sai `hudless: DLSS-G colour without the interface` com `copies`, `tagged`, `missing`, `others` e `busy`. Na linha `DLSS frame generation: running` entram `interface_excluded` e os totais. Se o jogo desenhar a interface com outro pipeline, os hashes desse pipeline aparecem no log (`hudless: this pipeline draws into the texture the title presents`). É assim que se confere na primeira partida.

**O que conferir na primeira partida com DLSS-G:** `interface_excluded=true` e `tagged` perto do número de presents. Se `missing` dominar, a captura não está casando. Nesse caso volta o comportamento antigo, sem regressão, e os hashes no log dizem o porquê.

## Comparação com as referências

Fontes baixadas em `refs\`:

- `clancy` = `ka1qux/clancy-larp` HEAD `0d66ded` (v1.9.1);
- `vodka` = `skuza-oss/vodka` HEAD `bd9b7c2`;
- `lmb` = `larp-more-better-v0.5.0-source-cbcdac2.zip`, SHA-256 `94ff13d9…ee46731`, conferido com o `SHA256SUMS.txt` da release;
- `ngx\nvsdk_ngx_defs*.h` = cabeçalhos do NVIDIA/DLSS `main`, para os enums de preset.

| Item | Next (antes) | Clancy | VODKA | LMB v0.5.0 | Next (agora) |
| --- | --- | --- | --- | --- | --- |
| HUD-less do DLSS-G | cópia com HUD | cópia antes da composição | cópia com HUD | cópia antes da composição | cópia antes da composição |
| `clip_to_prev_clip` | câmera | identidade (câmera opcional) | câmera | câmera (NGX direto) | câmera (identidade por A/B) |
| `mvec_scale` | `scale/size` | `scale/size` | `scale/size` | `scale/size` | igual |
| Preset SR | K | M (Ada/Blackwell), K (Ampere/Turing) | K | M | K (do perfil) |
| Preset RR | F; letras de SR aceitas | F (0..15) | F | F, ou 0 sem hint | F; só Default/D/E/F |
| 0,77 → PerfQuality | 2 | 2 | 2 | 2 | 2 |
| Máscara reativa no SR | sempre | nunca | nunca | opcional (desligada) | opcional (desligada) |
| Máscara reativa no RR | sim | sim | — | opcional | sim |
| Heap de shader | `\| 1 GiB` | 1024/2048 exatos | `\| 1 GiB` | — | 2048 (nunca reduz) |

O preset K no SR com DLL 310.9.16 está certo para qualidade: o cabeçalho diz que K é "best image quality preset" para DLAA, Quality e Balanced. M e L são os padrões de Performance e Ultra Performance. Não mudei.

## Cache de PSOs: o que quase quebrou e como ficou

O índice quente (`partida\cache\pipelines\blobs\warm-manifest-v1.bin`) só é aceito por executáveis cuja identidade está na cadeia de pais (`pipeline/manifest.rs`, `video_identity`). Uma partida com o `7cb5b2d9` **regravou o índice às 00:24 de 15/12** com a identidade do próprio exe (blake3 `88a21160…`), e esse exe não estava na cadeia de nenhum build. Sem correção, o build novo descartaria o índice na primeira partida e descreveria de novo cada pipeline. Os blobs continuariam no disco, mas a partida seria lenta e com engasgos.

Correção (`f72e1d67`): a identidade exata do exe `7cb5b2d9` entra como pai, depois das mesmas verificações de tradução, substituições, módulos D3D12 e ambiente. O teste `video_cache_contract` confirma: `the installed index was written by: 7cb5b2d9`, `Matched 94566 entries`. São 94.566 entradas, não as 94.511 citadas no pedido: a partida de 00:24 acrescentou 55. `LARP_FG_HUDLESS` e `LARP_DLSS_REACTIVE` entraram na lista de variáveis só de runtime, então ligá-las não muda a identidade do cache.

## Onda 2 (não feito agora)

Nenhuma das melhorias abaixo exigiu shader do jogo ou `shader-replace`.

1. **HUD-less também no XeFG.** O XeFG recebe hoje a mesma imagem com HUD. Basta usar a cópia em `xefg::tag` quando ela existir. Fica para depois que a correção for validada no DLSS-G.
2. **`UIColorAndAlpha`.** A textura de interface que a composição lê pode ir marcada como UI, além da HUD-less. Antes é preciso confirmar o formato e o alfa pré-multiplicado.
3. **RR com mais guias.** Para usar o `DLSSD.DiffuseHitDistance` e um guia de profundidade de campo (que o preset E aceita), é preciso ler mais alvos do G-buffer. O conversor de guias da camada (`rr/convert`) é dela e não está no cache do jogo, mas exige validar visualmente.
4. **Afiamento.** O padrão é RCAS 0,2 sobre a saída do DLSS (`upscaler_sharpening = default`). Vale igualmente para DLSS-G e XeFG, então não explica a diferença entre os dois. Se sobrarem halos finos nas bordas, teste `upscaler_sharpening` em 0.

## Testes adicionados

| Teste | Cobre |
| --- | --- |
| `hudless::tests::*` (4) | Hashes da composição e "um triângulo", o desligamento por `LARP_FG_HUDLESS`, o rodízio das texturas e "sem DLSS-G, nada capturado" |
| `dlssfg::tests::dlssg_clip_history_reprojects_a_world_point` | Inversa da projeção, profundidade com Z invertido e normal, reprojeção de ida e volta entre duas câmeras |
| `dlssfg::tests::dlssg_hudless_input_is_the_capture_when_it_fits` | A cópia só é usada com o mesmo tamanho e sem Frame Warp |
| `rr::tests::rr_presets_are_only_rr_models` | Default/D/E/F aceitos; K, J, L, M, A, B, C, G e 11 caem em F |
| `dlss::tests::sr_reactive_bias_is_opt_in`, `ultra_quality_1080p_is_max_quality` | Máscara opcional; 0,77 em 1080p vira MaxQuality, nunca 4 |
| `overlay::perf::…::warp_paused_for_frame_generation_is_no_failure` | "pausado (FG)" e os demais estados |
| `overlay::perf::thread_tests::*` (2) | PID em `0x50`, a chave em `0x68` não casa, thread de outro processo fica de fora, buffers truncados não quebram |
| `overlay::sant::hud::tests::the_30_fps_label_stays_out_of_the_curve` | Rótulo fora da área da curva em vários topos; a faixa compacta não tem rótulo |
| `nvprofile::tests::*` (2) | `--mb` aceita 2048 (padrão) e 1024; o valor nunca diminui; 1 GiB vira 2 GiB, não 3 |
| `pipeline::manifest::video_cache_contract` (ignorado, roda no `proof.ps1`) | O índice instalado foi escrito pelo `7cb5b2d9`; 94.566 entradas; adulteração rejeitada |

`cargo test` (5 crates, `--test-threads=1`, `-j 4`, prioridade abaixo do normal): 821 passaram, 0 falharam (`logs\suite.log`).

## Instalação e verificação

O jogo não foi aberto. O `Sant Launcher.exe` (PID 46032) ficou aberto o tempo todo e não foi tocado. A instalação foi feita por `install.py`, que tem rollback automático se algum passo falhar.

| Item | Antes (`7cb5b2d9`) | Depois (`f72e1d67`) |
| --- | --- | --- |
| `C:\Sant-VI-dev\Sant-VI-Next\bin\SantVi.exe` | `5bc3d35e…bd803` | `4097a447…aa50ea` (`VODKA-BUILD-ID:sant-next-f72e1d67…`) |
| `suporte\build.json` | `7cb5b2d9` | `f72e1d67`, `4097a447…` |
| `Lancador\versoes.json` (`sant-vi-next`) | `7cb5b2d9` | `f72e1d67`, base "DLSS-G sem HUD interpolado, RR/SR revisados" |
| `Lancador\capacidades-builds.json` | `7cb5b2d9` | `f72e1d67` (os mesmos campos de INI; nenhuma opção nova no launcher) |

- **Build:** `release.ps1` (LTO fat, `target-cpu=native`, `C:\Sant-VI-dev\Next-build\target` reaproveitado, `-j 4`, prioridade abaixo do normal), 4 min 05 s.
- **Backup:** `backup-7cb5b2d9\` tem o exe, o `build.json`, os JSON e scripts do launcher, o `settings.ini`, o `bindings.ini` atual e o `.cmd` do shader heap, com `index.sha256`. Para voltar, copie esses arquivos de volta. Dá para reinstalar o `7cb5b2d9` sem perder o cache: ele mesmo escreveu o índice.
- **Modo seco:** a rota do launcher (`jogar-versao.ps1 -Seco`) e a direta (`jogar-sant-vi-next.ps1 -Modo seco`) deram o mesmo plano de antes, só com o `build` novo (`logs\launcher.json`, `logs\direct.json`). O `settings.ini` ficou intacto.
- **Cache de PSOs:**
  - `video_cache_contract` deu `Matched 94566 entries` antes e depois (`logs\proof-before.log`, `logs\proof-after.log`) e confirmou que o índice instalado foi escrito pelo `7cb5b2d9`;
  - o SHA-256 dos 105.939 arquivos de `partida\cache` é idêntico antes e depois (`cache-sha256-antes.txt` = `cache-sha256-depois.txt`, `2cce07d1…`);
  - nenhum arquivo de `crates/larp-shader`, `shaders`, `crates/larp-formats`, `shader_replace.rs` ou `pipeline/host.rs` mudou.
- **`nvprofile`** foi rodado sem administrador, que só lê. Resposta: `SantVi.exe ainda não tem um perfil próprio`, código 2. O executável **continua sem perfil, com o heap de 512 MiB**. Para aplicar os 2048 MiB, rode `C:\Sant-VI-dev\Sant-VI-Next\Configurar Shader Heap NVIDIA (Admin).cmd` com botão direito → Executar como administrador. `--mb 512` é recusado com código 1, como esperado.

### Observações

- O `settings.ini` atual tem `frame_generator = xess` e `upscaler_mode = quality` (0,667), não DLSS-G com 0,77. A correção da HUD-less só tem efeito com `frame_generator = dlss`. Não mexi no INI. Escolha DLSS-G no F10 ou no launcher.
- O atalho `Jogar Sant-VI Next.cmd` já recusava antes desta rodada, porque o `bindings.ini` foi editado no F10 → Controles (`logs\standalone.txt`). As rotas do launcher funcionam.
- Primeira partida com DLSS-G: confira no log a linha `hudless: DLSS-G colour without the interface` (`tagged` > 0, `missing` baixo) e `interface_excluded=true` em `DLSS frame generation: running`.
