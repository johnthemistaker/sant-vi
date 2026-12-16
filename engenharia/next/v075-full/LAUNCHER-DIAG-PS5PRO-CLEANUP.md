# Sant Launcher · Diagnóstico de PSO, pacote local, preset PS5 Pro e limpeza

**16/12/2026 · 18:33 · instalado em `C:\Users\joaop\Projetos\Lancador\Sant Launcher.exe`.** O GTA VI não foi aberto. Nenhum `SantVi.exe`, `vodka.exe` ou `game_scarlett_master.exe` foi iniciado. Os testes PowerShell usam só o modo seco (`teste-seco`) e uma sonda `pwsh`.

## Resultado

| Item | Estado |
|---|---|
| Pacote A.1: espera real de PSO | Entregue. Aparece em Sessões (por boot) e em Avançado / Diagnóstico (última sessão da Next). |
| Pacote A.2: pacote local mínimo | Entregue. Gera `Lancador\diagnosticos\diag-AAAAMMDD-HHMMSS\` e tem botão para abrir a pasta. Sem saves nem capturas. |
| Preset PS5 Pro (LMB) | Entregue em Avançado / Diagnóstico, fora de `settings.rs`. Grava com backup e permite restaurar. Não reduz nenhum valor já configurado. |
| Pacote C: código morto | 22 declarações removidas. `Lancador.ps1`, `Lancador-wpf.ps1` e `V\__pycache__` foram para backup e removidos. |
| `cargo test --release` | **83/83 ok**, 0 ignorados. Destes, 16 são novos e 1 foi ampliado. |
| Testes PowerShell | 3/4 ok. `mods-perfis` falha por um motivo **anterior a esta entrega**, explicado abaixo. |
| Travas visuais | `settings.rs`, PNG e ICO estão **idênticos** antes e depois. O nome continua `Sant Launcher`. |

## SHA-256 antes e depois

| Arquivo | Antes | Depois |
|---|---|---|
| `app\src\ui\screens\settings.rs` | `2309610F02469BDFB6DB79B6774047C64B8E558C0CD950902A0B978C55508F43` | idêntico |
| `app\assets\sant-launcher.png` | `65B444DA185EE00E2BE03F55367662496EC145FBFA94F129FD51E93368EA87EA` | idêntico |
| `app\assets\sant-launcher.ico` | `5778BA6DBA0B9BF40CFF6E885ADE1ABE90C7A328331739A3119C64C5C427A1CF` | idêntico |
| `app\src\main.rs` (lista de `protected.json`) | `BE716489FBB3F181D6B3E1C25DEF2143C28A42BE5F878567199791EF9ABD3F35` | idêntico |
| `app\build.rs` (lista de `protected.json`) | `A5C7054B220735D72B9D81E893C087C241DAEB17B699F6F58ACF283EB50AF44F` | idêntico |
| `Sant Launcher.exe` | `66AE3B93825A07F23EF5197113D1406616077C604812481FAE960C037A7BE662` | `58379A80DD263BEEB427CD65472CD5E7435AD7DF92054664626B828D029B7285` |

`Lancador\sant-launcher.png` e `Lancador\sant-launcher.ico` não existem na raiz. Os únicos arquivos com esses nomes ficam em `app\assets\`. Os três hashes protegidos também conferem com `V\backup-sant-launcher-pre-mods-tab\protected.json`. O VERSIONINFO do EXE novo traz `Sant Launcher | Sant Launcher | Sant Launcher.exe`.

## O que mudou no Sant Launcher

### 1. Espera real de PSO (`app\src\core\pso.rs`, novo)

O módulo lê `play.log.err` sem os códigos ANSI e separa três tipos de evidência:

- **Espera medida**:
  - `pipeline: stall on draw/dispatch ms=…`, quando um desenho esperou 50 ms ou mais. Registra o tipo, se a pipeline foi compilada na thread do título e `warmed`.
  - `pso_wait_ms` maior que 0 nos quadros de `hitch: frame interval exceeded threshold`.
  - O formato antigo `waited for its pipeline in play ms=`.
  - Os episódios `title threads waited for pipelines being made`.
- **Falta de cache**: `shader_misses`, `made_without` e `no_entry` de `cache reuse checkpoint`, além de `shader_cache_misses` do preload. Falta de cache sem espera aparece como "Falta de cache sem espera medida".
- **Sem medição**: o log não tem nenhuma dessas linhas. Sem `LARP_HITCH_MS`, os quadros lentos aparecem como "sem medição".

Nenhum tempo é somado. O título mostra a **maior espera individual**. O `pso_wait_ms` de um quadro junta threads sobrepostas, então nunca é apresentado como "maior espera". Ele aparece separado, como "até N ms acumulados num quadro". Os tempos aparecem com o horário local das cinco esperas mais longas.

Onde aparece:

- **Sessões**: uma linha no topo do detalhe do boot e a seção "ESPERA DE PSO (PIPELINES)" em "Configuração e medições".
- **Avançado / Diagnóstico**: o bloco "Espera de PSO (última sessão)". `tools.rs` guarda o resultado por tamanho e data do log, então o arquivo não é relido a cada 2 s.

Conferência com dados reais, contada em PowerShell sobre o log sem ANSI e sem passar pelo launcher. A sessão `20261215-234421-201-40872` tem 62 esperas de desenho, a maior de 2890 ms. Também tem 586 quadros lentos, 26 com `pso_wait_ms` maior que 0. O maior acumulado num quadro é 14716,5 ms. Esse valor é a soma de threads sobrepostas, por isso não aparece como "maior espera".

### 2. Pacote local mínimo (`app\src\core\diag_package.rs` e `app\src\core\hardware.rs`, novos)

- **Botões em Avançado / Diagnóstico**, seção "PACOTE DE DIAGNÓSTICO E PRESET": "Gerar pacote de diagnóstico" usa a última sessão da Next, e "Abrir pasta de diagnósticos" abre a pasta. Em Sessões há também "Gerar pacote de diagnóstico desta sessão", que usa a sessão selecionada.
- **Conteúdo**:
  - `sessao\` recebe só os arquivos da lista permitida: `play.log`, `play.log.err`, `sessao-resultado.json`, `config.json` e `preload-verificacao.json`.
  - `settings.ini` é o atual, do save escolhido.
  - `resumo.txt` traz a versão instalada (nome, id, commit, EXE, SHA do catálogo, se confere, console) e o Windows, CPU, threads, RAM, GPU com VRAM e driver. Inclui também a versão comercial do driver NVIDIA, TdrDelay, economia de energia, RTSS, save e mods da Next, além da espera de PSO.
- **Privacidade**: saves e capturas nunca entram, porque nada é varrido além da lista permitida. O caminho `%USERPROFILE%` é trocado nos textos copiados e não há upload. A pasta é montada em `.tmp-*` e renomeada no fim. Um log com mais de 24 MiB leva só o final, com aviso.

### 3. Preset "Preset gráfico · PS5 Pro (LMB)" (`app\src\core\preset.rs`, novo)

O cartão fica em Avançado / Diagnóstico, nas linhas "Aplicar preset PS5 Pro (LMB)" e "Restaurar backup anterior". Ele mostra esta frase pedida: *"No motor Xbox Series 1.0.2.1 só existem os perfis Series S e Series X; o preset PS5 Pro do LMB aplica ajustes gráficos High/Ultra no settings.ini (os hooks de controle PS5 já vêm ativos no Sant-VI Next)."* Também mostra o aviso "VRAM 8 GB: Placas de 8 GB: mantenha o perfil Series S ao usar este preset.", com a VRAM detectada no registro quando há leitura.

- **Destino**: o `settings.ini` do save escolhido da Next. "Meu save" usa `forks\sant-vi-next\data\7952987A\settings.ini`, e "Save 70%" usa `data-save-70pct\7952987A\settings.ini`. O preset fica bloqueado com o jogo aberto, fora da Next ou se o INI do save não existir.
- **Valores**: são as 44 chaves de `[untested]` listadas no pedido, todas presentes no runtime (`crates\larp-game\src\settings.rs`, seção `untested`). As chaves que faltam são acrescentadas ao fim de `[untested]`. A edição é feita linha a linha e preserva BOM, CRLF ou LF, comentários e chaves alheias.
- **`[picture]` intocada**: inclui `resolution`, `upscaler`, `upscaler_mode`, `frame_generation`, `frame_generator`, `reflex`, `motion_blur`, `desired_fps`, `first_person`, `language` e `texture_detail`. Uma chave do preset que já esteja em `[picture]` não é duplicada nem alterada.
- **Zero downgrade**: um valor do usuário acima do preset é mantido. Exemplos são `volumetrics_quality = ultra` contra `medium` e `vehicle_hd_count = 4` contra `2`. `rt_directional_shadows` e `rt_local_shadows` **nunca** são escritas, ao contrário do LMB, que força `low`.
- **Backup e restauração**: antes de gravar, os bytes originais vão para `settings.ini.bak-antes-ps5pro` por gravação atômica com conferência. O INI só é trocado depois, também atomicamente. Reaplicar sem mudança não toca em nada nem sobrescreve o backup. "Restaurar backup anterior" devolve exatamente os bytes do backup. Depois de aplicar, o launcher relê o INI e mantém os rascunhos pendentes.
- **Uso real**: o `settings.ini` do usuário **não foi alterado** nesta tarefa. Todos os testes usam fixtures temporárias.

### 4. Pacote C: código morto (relatório 5)

Antes de remover, contei as ocorrências de cada identificador com distinção de maiúsculas em todo o `app\src`, incluindo `settings.rs`. Cada um tinha só a própria declaração.

| Arquivo | Removido |
|---|---|
| `core\model.rs` | `status_badge` |
| `ui\anim.rs` | `screen_fade`, `tab_fade`, `detail_fade` |
| `ui\icons.rs` | `paint_palm_silhouettes`, `_unused` e o token `Vec2` do import |
| `ui\mod.rs` | `impl Screen { capture_filename }`, `effective_ini_label`, `settings_for_section` e o import reduzido a `choice_label, find_setting` |
| `ui\theme.rs` | `PLUM_TOP_LEFT/MID/RIGHT`, `PLUM_MID_LEFT/CENTER/RIGHT`, `PLUM_BOT_RIGHT`, `PAUSE_BG_DARK/MID/GLOW`, `SCROLL_TRACK`, `SCROLL_THUMB`, `font_cond_med` |

São 22 declarações e cerca de 191 linhas, mais as linhas vazias que separavam os blocos. Ficaram preservados `PLUM_BOT_LEFT/MID`, `PAUSE_RAIL_*`, `FONT_COND_MED`, `fam_cond_med`, `animate_bool/value` e o enum `Screen`. Nenhuma linha de `settings.rs` foi tocada.

**Scripts WPF órfãos.** Procurei `Lancador.ps1` e `Lancador-wpf.ps1` em todo o `Lancador\`, em UTF-8 e UTF-16, incluindo EXEs, MD e JSON. Excluí a palavra composta `gerenciar-lancador.ps1`. O resultado foi **zero** referências. Também não há referência nos 198 atalhos `.lnk` da Área de Trabalho, do menu Iniciar e do `Lancador\`, nem em tarefas agendadas. Os dois são iguais byte a byte (`8322A33BDA333038052605940F0E63E6BDE8BF93D463AB6820601C367DB4192E`, 22.984 bytes). Foram copiados com conferência para `V\backup-launcher-deadcode-20261216\` e removidos. `Lancador.xaml`, `configuracao.ps1`, `opcoes-larp.json` e `captura.png` continuam no lugar.

**`V\__pycache__`.** Removido. Tinha um único `install-v075.cpython-312.pyc` (16.682 bytes, `748CD159E4810FDB3708EF00BED993C59EF9706A56A14D7173B1B71BC2880C6B`), regenerável a partir de `V\install-v075.py`, que foi preservado. Há uma cópia em `V\backup-launcher-deadcode-20261216\V-__pycache__\`. O índice fica em `sha256.json`.

## Testes

**Rust** (`cargo +1.98.1 test --release --offline --locked`): 83 passaram, 0 falharam, 0 ignorados.

Novos:

- `pso`: `measured_stalls_and_hitch_pso_wait_are_counted_without_summing`, `cache_miss_without_wait_is_not_reported_as_wait`, `clean_instrumented_log_and_log_without_instrumentation_are_distinct`, `legacy_episode_and_preload_formats_and_merge`, `scan_file_reads_the_whole_stream`. Cobrem logs com e sem espera de PSO, ANSI, falta de cache isolada, sem medição e a regra de não somar.
- `diag_package`: `package_includes_logs_and_never_saves_or_images`, que usa uma pasta temporária com `.sav`, `.png`, `.jpg` e um `.txt` alheio, nenhum dos quais entra no pacote. Também `package_without_session_still_has_summary_and_latest_session_ignores_empty_folders` e `oversized_logs_keep_the_tail_and_redaction_is_case_insensitive`.
- `preset`: `preset_matches_lmb_without_forced_rt_shadow_downgrade`, `plan_updates_untested_preserves_picture_and_never_downgrades` (`[picture]` idêntico byte a byte e idempotência) e `plan_handles_crlf_missing_section_and_picture_duplicates`. Também `apply_creates_backup_and_restore_returns_exact_bytes` (com BOM e CRLF, restauração byte a byte e o outro save intacto) e `utf16_ini_is_refused_without_changes`.
- `hardware`: `nvidia_driver_versions_and_vram_threshold` e `summary_always_has_core_rows`.
- `ui::maintenance`: `ps5pro_and_diagnostic_package_run_from_diagnostics_in_a_temp_workspace`. Exercita aplicar, restaurar e gerar o pacote pela própria tela, numa fixture temporária.

Ampliado:

- `tools::latest_session_uses_bounded_tails_of_both_streams_and_exit_file` passou a cobrir o PSO da última sessão.

Os testes existentes de Mods (`Desativado` padrão a cada abertura, Kerosene, VISF, Kerosene + VISF, nenhum bloqueio em "Meu save") e do seletor de saves continuaram passando, sem alteração.

**PowerShell** (`Lancador\tests`, com `CARGO_TARGET_DIR` temporário):

| Script | Resultado |
|---|---|
| `video-next.tests.ps1` | OK |
| `mods-next.tests.ps1` | OK. Modo seco: meu e 70pct, padrão, desativado e ativado. |
| `save-next.tests.ps1` | OK. Inventário pessoal preservado. Escritas só numa instância descartável. |
| `mods-perfis.tests.ps1` | **Falha anterior a esta entrega**, em `Erro esperado divergente, recebido `. `mods-next.ps1` foi modificado em 16/12 00:18:31 e `Preparar-Combinado` passou a aceitar `.txt` e `.log` na pasta combinada, para tolerar logs dos mods. O teste é de 15/12 23:38:17 e ainda espera que `alheio.txt` seja rejeitado. Esta tarefa não alterou nenhum `.ps1`. O teste precisa usar outra extensão, por exemplo `alheio.bin`, ou ser revisado junto com essa regra. |

## Build, backup e instalação

1. Build release com `cargo +1.98.1 build --release --offline --locked -j 6` e `CARGO_TARGET_DIR=S:\Sant-VI-dev\engenharia\next\temp\build-launcher-20261216`. Terminou sem avisos.
2. Backup do EXE anterior em `V\backup-launcher-20261216\Sant Launcher.exe` (`66AE3B93…7BE662`, conferido), com índice em `sha256.json`.
3. Instalação com cópia temporária conferida no mesmo volume. O Sant Launcher estava aberto (PID 20444, desde 17:40), então a primeira troca usou `ReplaceFile`. O EXE em uso foi renomeado para `Lancador\Sant Launcher.exe.anterior-20261216-183001.old`, idêntico ao backup (`66AE3B93…`). **Esse arquivo pode ser apagado depois de fechar o launcher aberto.** A instância aberta continua na versão antiga até ser reaberta.
4. Houve uma instalação intermediária (`45A02128…0AA441`), substituída às 18:32 pelo build final `58379A80…9B7285`. A correção entre as duas: o título de PSO deixou de mostrar como "maior espera" o acumulado de um quadro.
5. A pasta `S:\Sant-VI-dev\engenharia\next\temp\build-launcher-20261216` foi apagada. Antes, confirmei que não havia junções nela. Os atalhos da Área de Trabalho e do menu Iniciar continuam apontando para `Sant Launcher.exe`.

**Trava pesada.** A primeira rodada (build, testes e build final) usou `lock-pesado.txt` com dono próprio, liberado em seguida. Na segunda rodada, cerca de 30 s de teste e build, a trava já pertencia a `owner=build-next-abc pid=4560` (o build do runtime, desde 18:30:21). Meu script seguiu sem obtê-la. Os alvos eram diferentes (`build-abc-20261216` e o meu), então o efeito possível foi só disputa de CPU. A trava alheia não foi tocada.

## Não alterado

- `settings.rs`, `app\assets\sant-launcher.png` e `.ico`, `main.rs`, `build.rs` e o nome `Sant Launcher`.
- `C:\Sant-VI-dev\Sant-VI-Next\suporte\build.json`, `Lancador\versoes.json`, `Lancador\capacidades-builds.json`, `S:\Sant-VI-dev\engenharia\next\src` e `C:\Sant-VI-dev\Sant-VI-Next\bin\`. O runtime foi lido só para confirmar os formatos dos logs e as chaves do preset.
- As quatro chaves de manifesto (`LARP_NVPROFILE_READONLY`, `LARP_S32_FRONTIER`, `LARP_S3_PLAN`, `LARP_S3_COST_EPOCH`) continuam em `versoes.json`. A proteção em `core\next.rs` não foi tocada.
- Saves, `settings.ini` reais, caches e logs de sessões. Os logs foram só lidos.

## Observações

- Em 1440×810, a nova seção "PACOTE DE DIAGNÓSTICO E PRESET" fica abaixo da dobra da lista. O teclado ou controle (↓) e a roda do mouse levam até ela.
- O comentário de cabeçalho de `ui\icons.rs` ainda cita as silhuetas de palmeiras. É só texto, sem efeito no build.

## Arquivos de código alterados

- **Novos**: `core\pso.rs`, `core\diag_package.rs`, `core\preset.rs` e `core\hardware.rs`.
- **Alterados**:
  - `core\mod.rs` e `core\model.rs`: campo `pso` em `BootReport` e remoção de `status_badge`.
  - `core\sessions.rs`, `core\tools.rs` e `core\launcher.rs`: em `launcher.rs`, só `unique_stamp` passou a `pub(crate)`.
  - `ui\maintenance.rs`, `ui\help.rs` e `ui\screens\sessions.rs`.
  - `ui\mod.rs`, `ui\anim.rs`, `ui\icons.rs` e `ui\theme.rs`, onde só houve remoções.
