# Reflex 2, DLSS-G e XeFG na Sant-VI Next: causas e correções

Data: 14/12/2026. Base instalada: `ea2798cc` (`sant/hud-f10`). Correção: commit local `7cb5b2d9` na branch `sant/reflex2-fg-pacing` (sem push). Arquivos alterados: `framewarp.rs`, `xefg.rs`, `reflex.rs`, `dlssfg.rs`, `pipeline/manifest.rs` e `README.md`. A tradução DXIL, o `shader-replace` e a descrição de pipelines não foram tocados.

Situação da instalação: ver a seção [Instalação e verificação](#instalação-e-verificação) no fim.

## Resumo

| Sintoma | Causa raiz | Correção |
| --- | --- | --- |
| 1. Câmera tremendo com Reflex 2 | (a) Em todas as sessões com Reflex 2 a geração de quadros estava ligada. A rota INI do launcher forçava `WITH_FG=true` e o gerador interpolava quadros deformados com profundidade, vetores e câmera não deformados. (b) O analógico era lido no instante do último poll, não no instante do quadro. Isso dava um erro aleatório de até um intervalo de poll a cada quadro. (c) Um limiar único de 0,02° alternava entre o quadro deformado e o nativo. | (a) O Frame Warp pausa enquanto DLSS-G ou XeFG geram quadros. (b) A integral do analógico é contínua no tempo. (c) Histerese de 0,08°/0,03°. |
| 2. Personagem duplicando e deixando rastro com DLSS-G | O DLSS-G recebia a cor deformada pelo Frame Warp e os vetores, a profundidade e as matrizes do quadro sem deformação. Secundário: no `reset`, o histórico de câmera usava a câmera anterior ao corte. | O Frame Warp sai do caminho do DLSS-G. O histórico usa a câmera atual no reset. Seletor A/B `LARP_DLSSG_CLIP_HISTORY=identity`. |
| 3. XeFG 2x marcando 60 FPS mas sem fluidez de 60 | O XeLL rodava só no thread de present e nunca dormia (0,0 ms em todos os relatórios). O thread de atualização do jogo ficava sem nenhum controle de ritmo, porque o Reflex é pausado com XeFG. Além disso, `frameRenderTime` ia sempre 0. | O XeLL passa a usar os ganchos de quadro do Reflex: espera antes do tick do jogo e marcadores nos pontos que a Intel indica. `frameRenderTime` recebe o intervalo real dos quadros do jogo. Nova telemetria de cadência a cada 5 s. |

## O que os logs mostram

Foram lidas as três sessões indicadas e a lista das sessões da Next de 14/12 (`C:\Users\joaop\Projetos\Lancador\sessoes\sant-vi-next\`):

- `20261214-204201-165-6884` é **XeFG** com Reflex 2, não DLSS-G. O log tem `XeFG + Reflex 2: warped frame tagged and interpolation confirmed` (ids 7650 e seguintes).
- `20261214-204724-264-42336` é **DLSS-G 2x** com Reflex 2 (`frame warp (Reflex 2): telemetry … warped=322`, `DLSS frame generation: running … presented_each=2`).
- `20261214-205237-762-11864` é **XeFG 2x** sem Frame Warp.
- Nenhuma sessão de 14/12 usou Reflex 2 **sem** geração de quadros. Todo o tremor observado aconteceu com o Frame Warp combinado a um gerador.

Pacing do XeFG em `205237`, nos trechos de jogo:

```
29.5 presents a second, 59.1 pictures shown; between presents longest 58.0 ms, 1 over 50 ms … XeLL waited 0.0 ms a present, longest 0.1
27.1 presents a second, 54.1 pictures shown; between presents longest 76.8 ms, 9 over 50 ms … XeLL waited 0.1 ms a present, longest 0.2
host: 27.7 fps, 36.1 ms/frame … / 32.2 fps, 31.1 ms/frame … / 29.2 fps, 34.2 ms/frame
```

A base é de 27 a 32 quadros por segundo, com intervalos entre 31 e 36 ms em média e vários acima de 50 ms a cada 5 s. O XeLL nunca esperou.

Os avisos do Streamline nas sessões de DLSS-G foram analisados um por um. Nenhum explica o rastro:

| Aviso | Origem | Efeito |
| --- | --- | --- |
| `Invalid backbuffer resource extent … (0 x 0) … Resetting extent to full backbuffer (1920 x 1080)` | A extensão opcional do back buffer não é marcada. | Nenhum: a Next sempre apresenta o back buffer inteiro, que é o que o Streamline adota. |
| `slDLSSGGetState must be synchronized with the present thread` | Uma única chamada aos 6,1 s, na consulta de capacidade (`dlssfg::prepare` → `available_dlss`), no thread 11516, antes de qualquer present. As chamadas por quadro saem do thread de present (11884, o mesmo de `dlfgPresent`). | Nenhum: a Next não usa a fence de processamento de entradas. |
| `cloneResource … alignment 65536 … overridden to 0` | O Streamline clona a profundidade marcada como volátil. | Informativo. |
| `Frame rate over 100.00ms, reseting frame timer` | Coincide com os hitches de `thin_wait` (tradução de listas) da mesma sessão. | É travada do quadro base, não erro do DLSS-G. |

Também foram conferidos os demais parâmetros do DLSS-G, todos coerentes com o que Vodka, Clancy e Darner passam:

- `mvec_scale`: escala do upscaler dividida pelo tamanho da textura de vetores, como o Streamline pede.
- `jitter`: em pixels da resolução de render.
- `depth_inverted`: vem das flags FFX 0x29 = HDR | DEPTH_INVERTED | AUTO_EXPOSURE.
- Vetores sem jitter: não há a flag `JITTER_CANCELLATION`.
- HUD-less marcado no tamanho da janela.
- A câmera é lida no thread do título que grava o dispatch do upscaler (`dlss::dispatch` → `dlssfg::dispatched` → slot de render do viewport). Portanto é a câmera do próprio quadro, sem a corrida de slot que o Clancy corrige no Latewarp dele.

## Sintoma 1: tremor de câmera com Reflex 2

### (a) Frame Warp forçado junto com a geração de quadros

Em `ea2798cc`, `framewarp.rs:101` fazia:

```rust
if std::env::var("LARP_NEXT_INI").as_deref() == Ok("1") { WITH_FG.store(true, …) }
```

O launcher sempre lança a Next com `LARP_NEXT_INI=1` (`video-next.ps1`, `Montar-AmbienteVideoNext`). Com isso, `fg_compatible()` liberava o Warp junto com os dois geradores:

- **XeFG** (`host.rs:15089-15106`): o quadro era deformado e a câmera entregue ao XeFG era trocada pela câmera **deformada** (`input.camera = …camera.from_world…`). A profundidade e os vetores continuavam os do render. O XeFG reprojeta com câmera, profundidade e vetores incoerentes entre si. Cada quadro real tem uma deformação diferente da do anterior, então o quadro gerado fica fora do lugar em relação ao real. O resultado é uma alternância a 60 Hz entre o real deformado e o gerado deslocado: um tremor.
- **DLSS-G**: ver o sintoma 2.

A NVIDIA lista o Reflex 2 Frame Warp como incompatível com DLSS Frame Generation. A única integração oficial é o *Bidirectional Distortion Field* do Streamline 2.14+, que a Next não tem; a Vodka tem como experimento atrás de duas variáveis. O Clancy pausa o Latewarp com qualquer geração de quadros (`latewarp.rs`, "paused (frame generation is on)"). A Vodka deixa a combinação desligada por padrão (`LARP_FRAME_WARP_WITH_FG=0`).

**Correção:** `init_from_env` só liga a combinação com `LARP_FRAME_WARP_WITH_FG=1` explícito (`with_fg_opt_in`). `LARP_NEXT_INI` não a liga mais. Com DLSS-G ou XeFG gerando, `blocked()` devolve "Pausado com geração de quadros" no F10, `active()` fica falso e nada é deformado.

### (b) Erro de fase do analógico (tremor também sem geração de quadros)

O controle é lido a cada 8 ms (`gameinput.rs`, `POLL`; com a resolução do timer do Windows, até cerca de 16 ms). A integral do analógico só avançava no poll. O snapshot do quadro (`snapshot_consumed`, no dispatch do upscaler) copiava a integral **do último poll**, não a do instante do quadro. Na apresentação, o resíduo era:

```
pad = integral(último poll antes do present) − integral(último poll antes do snapshot) + deflexão × (agora − último poll)
    = deflexão × (agora − último poll antes do snapshot)
```

O valor esperado é `deflexão × (agora − instante do snapshot)`. O erro, `deflexão × (snapshot − último poll)`, fica entre 0 e um intervalo de poll e muda a cada quadro conforme a fase dos polls. Num giro de 120°/s isso dá até 1–2° de erro. Esse erro é limitado pelo teto do Warp (1,9° × 0,68 em 3ª pessoa × orçamento de 0,45–1 a 30 FPS), ou seja, o ângulo deformado oscilava praticamente pelo teto inteiro de um quadro para o outro: dezenas de pixels a 1080p. Pelo mesmo motivo, os deltas por quadro do calibrador do analógico tinham ±1 poll de ruído (25–50% de um quadro de 33 ms). Isso derrubava a confiança (critério de 15%) e fazia o `weighted_scale` oscilar.

**Correção:** a integral passa a morar no `PoseTracker`, sob o lock dele, em vez de em atômicos globais (`poll_stick`). `stick_at(t)` devolve a integral no instante `t`, mantendo a última deflexão até `t` com o mesmo limite de 50 ms da integração. Assim, o valor lido num instante é o que o próximo poll vai integrar. O snapshot do quadro e a predição no present leem a integral nos **próprios** instantes.

O teste `stick_residual_is_independent_of_poll_phase` comprova as duas coisas. Com cinco fases diferentes dos polls, o resíduo novo é o esperado (erro < 2·10⁻⁶ unidades de analógico). A fórmula antiga varia mais de 5 ms de giro entre as fases.

### (c) Alternância entre quadro deformado e nativo

Com um único limiar de 0,02°, a câmera quase parada alternava entre a imagem reamostrada pelo NGX e a nativa, uma cintilação de nitidez e posição. **Correção:** o Warp começa em 0,08° e, já deformando, continua até 0,03° (`warp_gate`). É a mesma faixa do Latewarp do Clancy. A 1080p, 0,08° fica abaixo de 2 px.

Mantido da Next:

- a órbita em 3ª pessoa, com translação limitada a 5 cm, igual à Vodka;
- o raio zero com XeFG (só vale no experimento);
- o resto do calibrador e das matrizes.

As matrizes de deformação usam a projeção sem jitter (`View::of`) e as convenções testadas em `target_view_rotation_matches_observed_delta` e `orbit_preserves_pivot_and_rejects_unrelated_translation`.

## Sintoma 2: personagem duplicando e deixando rastro com DLSS-G

Com a combinação forçada, `streamline_frame` deformava a cor HUD-less e a enviava ao DLSS-G. A mesma textura ia para o back buffer (`SL_WARPED`). Já a profundidade, os vetores, `clip_to_prev_clip` e `prev_clip_to_clip` saíam da câmera **renderizada**.

O DLSS-G combina os vetores do jogo com optical flow na cor. Sobre o personagem, que fica perto da câmera e é onde a deformação mais desloca, sobretudo com a translação de órbita, os vetores dizem "parado" enquanto a cor andou pela deformação. O quadro gerado desenha o personagem nas duas posições, e a deformação de cada quadro real é diferente da do anterior. Esse é o rastro e a duplicação relatados, piores que no XeFG porque o DLSS-G confia mais no optical flow. Era a mesma causa do item 1(a), e a correção é a mesma.

Correção secundária, independente do Warp: no reset, `clip_to_prev_clip` usava a câmera **de antes do corte** enquanto o `reset` era pedido. Era a mesma inconsistência do vaststudios #672, já corrigida na Vodka (`e52c97c1`). Agora `View::set_history` usa a câmera atual nos dois sentidos quando há reset e retoma o movimento no quadro seguinte (teste `dlssg_history_uses_the_current_camera_on_a_cut_then_resumes_motion`).

Seletor de comparação: o Clancy relatou fantasmas nas bordas de objetos ao passar ao DLSS-G as transformações de câmera do título, e passa identidade (como o Darner). A Next mantém as matrizes por padrão, como a Vodka. Para um teste A/B numa partida, use `LARP_DLSSG_CLIP_HISTORY=identity`. A variável entrou na lista de variáveis só de runtime do manifesto, então ligá-la não invalida o cache de PSOs.

Limite que não é bug: a base nos logs fica em 27–32 FPS. Com quadro base de 30 FPS, qualquer gerador mostra mais artefato em movimento rápido perto da câmera do que com base de 50–60.

## Sintoma 3: XeFG 2x sem fluidez de 60 FPS

### O XeLL ficava inerte

O guia da Intel (XeLL Developer Guide, XeSS-FG Developer Guide, `intel/xess`) pede:

- `xellSleep` antes de o quadro começar, onde a simulação lê a entrada;
- marcadores `SIMULATION_START/END`, `RENDERSUBMIT_START/END` e `PRESENT_START/END` nesses pontos;
- o mesmo id para os marcadores e para `xefgSwapChainSetPresentId`.

A Intel diz que a integração com o XeLL é "critical". Também pede que limitadores e outras esperas fiquem desligados.

Em `ea2798cc`, o Reflex (que tem esses ganchos: `ingame_tick` no thread de atualização, origem do quadro no thread de submissão, present) é pausado com XeFG (`reflex.rs`, `wanted_now`). O XeLL era chamado só no thread de present:

- `xellSleep` e `SIMULATION_START` logo depois do present anterior;
- `SIMULATION_END` e `RENDERSUBMIT_START` na gravação da lista de cópia, imediatamente antes do próximo present.

Para o XeLL, a "simulação" ocupava o quadro inteiro e a "submissão" era uma lista de cópia. Ele nunca via fila de GPU para reduzir e nunca dormia: 0,0 ms em todos os relatórios das três sessões. Como o Reflex estava pausado, o thread de atualização do jogo ficava sem controle de ritmo nenhum. O início de cada quadro dependia só da contrapressão do pipeline, e a cadência ficava irregular (31–36 ms em média, com picos acima de 50 ms). Com 2x, o quadro gerado fica meio intervalo depois de um present cujo intervalo difere do anterior, e a fluidez de 60 se perde mesmo com o contador em 60.

**Correção:** `reflex.rs` ganha `Backend::Xell`. Enquanto o XeFG apresenta (`xefg::latency_live`), os mesmos ganchos do Reflex chamam o XeLL:

| Momento | Thread | Chamada ao XeLL |
| --- | --- | --- |
| `tick_begin` | atualização | `xellSleep(n)` + `SIMULATION_START` |
| `tick_end` | atualização | `SIMULATION_END` |
| origem do quadro | submissão | `RENDERSUBMIT_START` |
| antes do present | present | `RENDERSUBMIT_END` + `PRESENT_START` |
| depois do present | present | `PRESENT_END` |

- O número `n` do quadro do título é o present id do XeFG (`xefg::tag` e `before_present` usam `reflex::xell_frame()`).
- Quadros sem tick (menus, carregamento) recebem a espera e os marcadores de simulação onde são numerados, para que todo present id tenha a sequência completa.
- O contexto do XeLL fica publicado num `AtomicPtr` (`XELL`), porque nunca é destruído depois de publicado. As chamadas dos threads do título não pegam o lock `RUNNING` do present.
- O Reflex da NVIDIA continua desligado com XeFG (`LARP_REFLEX_WITH_XEFG=1` mantém o comportamento antigo).
- `LARP_XELL_PRESENT_THREAD=1` restaura o XeLL só no thread de present. É uma variável só de runtime, segura para o cache.

### `frameRenderTime` sempre 0

A Intel diz: "On non-Intel GPUs, XeSS-FG can use `frameRenderTime` to sanity-check presentation pacing". Nas GPUs que não são Intel, o pacing é feito por um thread de fundo do XeFG. A Next mandava 0, como Vodka e Clancy. **Correção:** `FrameTime` mede o intervalo entre quadros marcados do título e o suaviza (EMA 0,2). A primeira amostra semeia. Hitches acima de 2,5× a média e pausas acima de 250 ms não mexem nele.

### Telemetria nova (prova em partida)

A cada 5 s, junto da linha de sempre, sai uma linha nova:

```
XeSS frame generation: cadence of the title's presents (uneven: off the median by more than 25%)
  median_ms p95_ms uneven intervals frame_render_time_ms xell_sleeps xell_sleeps_on_game_ticks
```

`XeLL waited … ms` agora inclui as esperas feitas nos ticks. Para comparar com a sessão `205237`, confira:

- `XeLL waited` acima de 0 nos trechos limitados pela GPU;
- `xell_sleeps_on_game_ticks` perto do número de quadros;
- `uneven` e `p95_ms` menores.

### O que continua de fora (não corrigido aqui)

- Os hitches de `thin_wait` (49–160 ms, tradução de listas diferidas na CPU) aparecem igualmente com DLSS-G: 30 hitches de jogo na sessão DLSS-G contra 20 na XeFG. Nenhum gerador esconde um quadro base de 70+ ms.
- A tela de 200 Hz (`Win32_VideoController`: 200 Hz atuais). Com tearing (`sync_interval=0`, como no exemplo da Intel) e sem G-SYNC ativo em janela sem borda, 60 FPS a 200 Hz dão quadros de 3 ou 4 atualizações (15 ou 20 ms). Vale confirmar no painel da NVIDIA que o G-SYNC está ligado para janela.

## Testes automatizados

`cargo test --locked --offline --lib --bins -p larp -p larp-gpu -p larp-hle -p larp-formats -p larp-game -- --test-threads=1` passou: larp-gpu com 563 testes aprovados e 39 ignorados (precisam de GPU), larp-hle com 115, e os demais crates também verdes. O log completo está em `logs/suite.log`. Testes novos:

| Teste | Cobre |
| --- | --- |
| `framewarp::tests::stick_residual_is_independent_of_poll_phase` | resíduo do analógico independe da fase dos polls; a fórmula antiga não |
| `framewarp::tests::frame_to_frame_stick_deltas_follow_the_frame_interval` | o calibrador vê o giro exato de cada intervalo de quadro |
| `framewarp::tests::stick_hold_is_bounded_and_released_stick_adds_nothing` | limite de 50 ms e zona morta |
| `framewarp::tests::warp_gate_has_hysteresis` | histerese de 0,08°/0,03° sem alternância |
| `framewarp::tests::frame_generation_combination_needs_an_explicit_opt_in` | o Warp pausa com DLSS-G ou XeFG sem `LARP_FRAME_WARP_WITH_FG=1` |
| `dlssfg::tests::dlssg_history_uses_the_current_camera_on_a_cut_then_resumes_motion` | histórico do DLSS-G no reset |
| `dlssfg::tests::dlssg_identity_history_is_an_explicit_ab_and_keeps_the_reset_rule` | seletor A/B |
| `xefg::tests::frame_render_time_is_the_title_frame_interval_without_hitches` | `frameRenderTime` |
| `xefg::tests::cadence_counts_uneven_title_presents` | métrica de cadência |
| `xefg::tests::title_frame_numbers_map_to_nonzero_present_ids` | ids do XeLL/XeFG |
| `xefg::tests::latency_calls_without_a_context_are_refused` | XeLL sem contexto não é chamado |
| `reflex::tests::only_xell_numbered_presents_give_xefg_its_present_id` | o present id só vem de números do backend XeLL |
| `reflex::tests::xell_is_not_the_backend_without_an_intel_swap_chain` | sem swap chain da Intel, o backend continua NVAPI ou Streamline |
| `const` em `xefg.rs` | `frame_render_time` no offset 148 da `FrameConstants` |

Cache: `pipeline::manifest::video_cache_contract` (ignorado por padrão, rodado com o ambiente real do plano) devolveu `Matched 94511 entries` com o código novo (`logs/proof-before.log`).

## O que testar em partida

1. **Reflex 2 sem geração de quadros** (`frame_warp = on`, `frame_generation = off`), em 3ª pessoa, girando com o analógico do DS4 em velocidade constante e depois soltando. Esperado: sem tremor, e sem cintilar com a câmera quase parada.
2. **Reflex 2 com DLSS-G ou XeFG**. Esperado: o F10 mostra "Pausado com geração de quadros", nada é deformado e não há duplicação vinda do Warp. Para ver a combinação antiga de propósito: `LARP_FRAME_WARP_WITH_FG=1`.
3. **DLSS-G 2x sem Warp**, com o personagem andando e a câmera girando. Opcional: repetir uma vez com `LARP_DLSSG_CLIP_HISTORY=identity` e comparar as bordas.
4. **XeFG 2x** no mesmo trajeto da sessão `205237`. Compare as linhas `XeLL waited` e `cadence of the title's presents`. Se algo piorar: `LARP_XELL_PRESENT_THREAD=1` volta ao comportamento antigo do XeLL sem trocar o executável.

## Instalação e verificação

O jogo não foi aberto. O `Sant Launcher.exe` (PID 26348, aberto durante todo o trabalho) não foi tocado.

| Item | Antes (`ea2798cc`) | Depois (`7cb5b2d9`) |
| --- | --- | --- |
| `C:\Sant-VI-dev\Sant-VI-Next\bin\SantVi.exe` | `135b0d2e…dd351` | `5bc3d35e…bd803` |
| `suporte\build.json` (commit e hash do exe) | `ea2798cc` | `7cb5b2d9`, `5bc3d35e…` |
| `Lancador\versoes.json` (`sant-vi-next`) | `ea2798cc`, `135B0D2E…` | `7cb5b2d9`, `5BC3D35E…` |
| `Lancador\capacidades-builds.json` | `ea2798cc` | `7cb5b2d9` (os mesmos campos de INI; nenhuma opção nova) |

- Build: `release.ps1` (LTO fat, `target-cpu=native`, `C:\Sant-VI-dev\Next-build\target`). O executável carrega `VODKA-BUILD-ID:sant-next-7cb5b2d9…`.
- Backup: `backup-ea2798cc\` tem o exe, o `build.json`, os JSON e scripts do launcher, o `settings.ini` e o `bindings.ini` atual, com `index.sha256`. Para voltar, copie esses arquivos de volta.
- Modo seco: as rotas do launcher (`jogar-versao.ps1 -Seco`) e direta (`jogar-sant-vi-next.ps1 -Modo seco`) deram o mesmo plano de antes, só com `build` novo (`logs\launcher.json`, `logs\direct.json`). O `settings.ini` ficou intacto.
- Cache de PSOs:
  - `video_cache_contract` deu `Matched 94511 entries` antes e depois (`logs\proof-before.log`, `logs\proof-after.log`);
  - o SHA-256 dos 105.883 arquivos de `partida\cache` é idêntico antes e depois (`cache-sha256-antes.txt` = `cache-sha256-depois.txt`, `f917b5ae…`);
  - nenhum arquivo de `crates/larp-shader`, `shaders`, `crates/larp-formats`, `shader_replace.rs` ou `pipeline/host.rs` mudou.

### Pendências encontradas (não alteradas)

- **Atalho standalone `Jogar Sant-VI Next.cmd`.** Já recusava com a versão antiga: `Arquivo da versão alterado ou ausente …\bin\bindings.ini`. O `bindings.ini` foi editado às 20:45, pelo F10 → Controles, e o `iniciar.py` confere o hash dele, ao contrário do launcher. As rotas do launcher funcionam. Para o standalone voltar, é preciso decidir entre aceitar o `bindings.ini` atual no `build.json` ou excluí-lo da conferência do `iniciar.py`. Não mexi nisso.
- **Launcher, `video-next.ps1`.** Com `frame_warp=on` e geração de quadros, o script ainda põe `LARP_FRAME_WARP_WITH_FG='1'` no plano. Hoje isso só aparece nas `options` do modo seco: na rota INI o ambiente do processo não recebe a variável, então não há efeito no jogo. A versão corrigida está pronta em `launcher-ajuste\video-next.ps1`, com o original ao lado e a sintaxe conferida. Não foi instalada.
