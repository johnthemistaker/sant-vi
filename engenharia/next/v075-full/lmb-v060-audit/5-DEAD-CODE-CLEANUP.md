# Sant-VI Next e Sant Launcher | Código morto e espaço recuperável

**16/12/2026 · auditoria estática em Windows · nenhuma limpeza executada.** Única gravação autorizada e realizada nesta tarefa é este relatório. Não houve build, execução de testes, chamada dos inicializadores, alteração do Git, abertura do jogo ou modificação do launcher, de configurações ou de caches. Os logs de compilação citados são históricos.

| Decisão | Resultado |
|---|---|
| Limpar agora | 191 linhas físicas do launcher em 22 declarações sem referências externas à definição. Mais 16.682 bytes de bytecode regenerável. Zero linhas do runtime recomendadas para retirada imediata. |
| Opcional | 212.451.490 bytes em três extrações de LMB idênticas aos ZIPs, após encerrar as comparações. Outras cópias, clones e intermediários têm condições próprias abaixo. |
| Preservar | Quatro chaves sem leitor nominal ainda participam da identidade do manifesto v2. Preservar os nove backups em V, 222.647.975 bytes no total, o runtime, os saves e os ativos visuais. |
| Divergência encontrada | 219 de 220 hashes instalados conferem. O único diferente é `bin/bindings.ini`. O inicializador direto instalado exige o hash registrado. Preservar os bindings locais. |

## Base e método

- **R** = `S:\Sant-VI-dev\engenharia\next\src`, branch `sant/v075-full`, árvore limpa, HEAD `d0f1dc52393466bcf4bf04b8b89a4ac9e7e46415`. Base VODKA v0.7.5 `926b76cb0a931daeb6f8bf04cd99907f4ff2f1cf`. Delta de 68 arquivos, +10.888 / −1.917. **G** = `R/crates/larp-gpu/src`. **H** = `R/crates/larp-hle/src`.
- **L** = `C:\Users\joaop\Projetos\Lancador`, sem repositório Git na raiz. **A** = `L/app/src`. **I** = `C:\Sant-VI-dev\Sant-VI-Next`. **T** = `S:\Sant-VI-dev\engenharia\next\temp`. **V** = `S:\Sant-VI-dev\engenharia\next\v075-full`. Linhas a partir de 1.
- Comparei as adições de `git diff -U0 926b76cb..HEAD` com os 493 arquivos Rust versionados, incluindo testes, referências de módulos, atributos, símbolos em assembler e chamadas indiretas. Cruzei os 35 arquivos Rust de A com build.rs, scripts, testes e arquivos textuais da raiz. Para nomes de arquivos, procurei também nos bytes UTF-8 e UTF-16LE do executável do launcher, em scripts e documentação auxiliares e em atalhos do Desktop e menu Iniciar. A busca por nome isolado pode falhar com concatenação, macros, automação externa e entradas manuais. Esses casos ficam fora do nível imediato.
- O SHA-256 atual de `L/Sant Launcher.exe` é `66ae3b93825a07f23ef5197113d1406616077c604812481fae960c037a7be662`. Não foi estabelecida equivalência binária entre o código local e esse EXE. O launcher estava aberto, PID 20444. Não havia SantVi, vodka nem game_scarlett_master na consulta. Medidas são bytes lógicos, sem seguir junções e sem estimar clusters, compressão ou espaço físico líquido.

## 1. LIMPAR AGORA (Seguro, ZERO risco visual/FPS/cache/rebase)

Escopo desta classificação é a remoção pontual dos elementos indicados **no fonte do launcher**, sem instalar binários. Zero referências significa uma ocorrência do identificador Rust inteiro, com distinção de maiúsculas, na própria declaração e nenhuma chamada, importação individual, teste ou referência adicional no conjunto pesquisado. Os endereços abaixo foram conferidos novamente ao gerar o relatório. A contagem inclui comentários, atributos e linhas vazias internas aos intervalos. Não inclui linhas parcialmente editadas. Ausência de referências é evidência estática, sem garantia de compilação futura ou de aumento de FPS.

| Arquivo e linhas em A | Declarações sem consumidor | Linhas | Evidência adicional ou limite da retirada |
|---|---|---:|---|
| core/model.rs:236–246 | `status_badge` | 11 | Manter estado, is_candidate e short_commit. |
| ui/anim.rs:40–75 | `screen_fade`, `tab_fade`, `detail_fade` | 36 | Preservar animate_bool e animate_value em 77–83 e os métodos de atualização em 25–38. |
| ui/icons.rs:296–388 | `paint_palm_silhouettes` | 93 | Termina antes do diagrama DS4 em 392. Não envolve os arquivos PNG ou ICO. |
| ui/icons.rs:571–573 | `_unused` | 3 | Remover somente o token Vec2 do import em 13. O construtor vec2 é outro símbolo. |
| ui/mod.rs:51–68 | `capture_filename` | 18 | O plano de captura efetivo está em 1517–1553. Preservar o enum Screen. |
| ui/mod.rs:974–984 | `effective_ini_label` | 11 | choice_label e find_setting continuam necessários em 1402–1403. |
| ui/mod.rs:2093–2096 | `settings_for_section` | 4 | Na linha 24 retirar só SETTINGS, SettingDef e SettingSection após retirar a função. A tela protegida tem imports próprios em 4–7. |
| ui/theme.rs:23–28,31 | `PLUM_TOP_LEFT`, `PLUM_TOP_MID`, `PLUM_TOP_RIGHT`, `PLUM_MID_LEFT`, `PLUM_MID_CENTER`, `PLUM_MID_RIGHT`, `PLUM_BOT_RIGHT` | 7 | Preservar PLUM_BOT_LEFT e PLUM_BOT_MID em 29–30. |
| ui/theme.rs:52–54,82–83 | `PAUSE_BG_DARK`, `PAUSE_BG_MID`, `PAUSE_BG_GLOW`, `SCROLL_TRACK`, `SCROLL_THUMB` | 5 | Preservar PAUSE_RAIL_TOP/BOT e rgba. |
| ui/theme.rs:114–116 | `font_cond_med` | 3 | A constante FONT_COND_MED e fam_cond_med continuam no registro em 143 e 185. |

Os únicos avisos de código morto do histórico `V/mods-tab-release.log:2,13,19` são justamente os dois helpers de rótulo e palmeiras. As demais ocorrências são mascaradas pelos atributos em `core/model.rs:1`, `ui/anim.rs:13`, `ui/theme.rs:6` ou no próprio item. Não remover os atributos globais em bloco. A redução é de fonte, sem estimativa de encolhimento do EXE otimizado.

**Resíduo de disco regenerável.** `V/__pycache__/install-v075.cpython-312.pyc`, 16.682 bytes. Único arquivo da pasta. O cabeçalho corresponde ao mtime 1797371666 e aos 7.660 bytes do fonte presente `V/install-v075.py`. Zero referências literais ao arquivo nos scripts auditados. A importação normal pode reutilizá-lo ou recriá-lo. Preservar o .py. Arquivos binários não têm número de linha.

## 2. LIMPAR COM CUIDADO / OPCIONAL

### Runtime customizado

| Local | Diagnóstico | Limite e validação |
|---|---|---|
| G/respriority.rs:37,70–76,132–133,174–176,183,192–197 | `counts()` tem zero chamadores no módulo e zero acessos como `respriority::counts`, inclusive por importação. Só esse getter lê COUNTS. Há incrementos atômicos no sucesso e no erro genérico, trabalho real no fonte quando a prioridade é aplicada. | Aproximadamente 17–18 linhas, incluindo bucket e getter. Manter o braço de sucesso válido, `SUPPORTED`, `SAID`, o tratamento de erro e SetResidencyPriority. Preservar os chamadores G/heaps.rs:649 e G/hostmem.rs:201,211. Validar testes de tiers e diagnóstico. Nenhum custo em FPS medido. |
| G/xefg.rs:225–226,817,834 | `XELL_OK` existe só no delta. As três ocorrências são declaração e dois stores Release. Nenhum load, export ou uso indireto identificado. | Quatro linhas. Preservar `ok`, retornos de erro, `xell_error`, o ponteiro XELL, marcações e sincronização usados pelo restante do módulo. Validar XeLL com XeFG ligado e desligado e falhas de marker/sleep. |
| G/hudless.rs:79–81,392,418–425 | `parse_off` é chamado exclusivamente pelos testes. A execução usa `parse_mode` em 71–77 e 83–97. Aviso em V/C-release.log:53. | Mover o wrapper para o módulo de testes ou aplicar `#[cfg(test)]`. Alternativamente, testar Mode::Off diretamente e retirar três linhas. Não descartar os testes. |
| G/nvprofile.rs:459–460 e G/host.rs:2151 | `apply()` é um stub vazio ainda chamado pelo host. A escrita segue por comando explícito em G/nvprofile.rs:445,471–486 e R/apps/larp/src/main.rs:353–354. | Manter a assinatura compatível com a VODKA. Remover o stub exige mexer no chamador herdado e oferece pouco benefício. |

Estimativa conservadora de **21–25 linhas no delta** se forem tratados os contadores, o estado XeLL e o wrapper de teste. Qualquer novo executável pode selecionar outro manifesto por hash, mesmo com comportamento equivalente. O grupo fica fora da limpeza imediata.

### Launcher, leituras e dados descartados

- `A/core/manifest.rs:215–223,227,238–239` constrói duas listas com cópias de chaves e valores e uma string sem consumidores de campo em `A/core/model.rs:315,326–327`. Aproximadamente 15 linhas. Preservar `archive_filename`, `archive_file`, `env_hash` e `affects_build_manifest` usados em 98–110,130,210,248. Validar o arquivo selecionado e as causas de invalidação para todas as versões.
- `A/core/launcher.rs:582–587,600,602,605–606` e `A/core/model.rs:375,377,380–381` leem textos de trava e copiam informações do manifesto sem leitura posterior dos quatro campos. Cerca de 14 linhas. Manter os testes de existência em 599,601,603, a comparação ativa e o hash mestre. A consulta é chamada em `A/ui/maintenance.rs:53,84,291`. Validar fila e preflight. Os arquivos de trava são protegidos.
- `A/core/launcher.rs:147–148,218–219` preenche dois campos sem leitura de Ciclo1JsonData. `A/core/model.rs:354–355,359,364` e `A/core/launcher.rs:469–470,474,479` armazenam quatro resultados sem acesso posterior ao campo. Cerca de 12 linhas. **Manter** variáveis locais e verificações em 313–344,380–386,426, além do JSON e das aprovações originais. As structs têm Debug derivado. Revalidar diagnóstico e dispatch antes de alterar o formato.
- `A/input/gamepad.rs:75–76,296–297,658–659` copia l2_analog e r2_analog sem leitura posterior dos campos. Seis linhas opcionais. Os valores locais em 252–253,284–285 participam do limiar digital. Validar os controles e a tela de controle sem editar Configurações.
- `A/ui/icons.rs:46–58,188–201,254–256,277–279` contém PromptGlyph::Options e L2 sem construção externa encontrada. L2 ainda participa do dimensionamento em `ui/components.rs:1038`. Revisar os matches dos três tipos de entrada juntos. R2 é usado por `ui/screens/settings.rs:426`. Não confundir glifo com botão físico. `ui/theme.rs:45–47` só perde os consumidores das cores PALM após retirar o desenho. Não incluí esses dependentes na conta imediata.
- Os campos de tempo `A/ui/anim.rs:8–10` alimentam os fades sem uso, mas os métodos de atualização têm chamadas em `ui/screens/settings.rs:268,273,344,487` e outras telas. Preservar assinaturas, animações ativas e acessibilidade. Aproximadamente **47 linhas adicionais** de campos e preenchimento nos quatro primeiros itens, condicionadas à validação. Não somei variantes, telas ou modelos serializados.

### Scripts e arquivos soltos

| Caminho em L | Evidência e decisão |
|---|---|
| Lancador-wpf.ps1:1–420 e Lancador.ps1:1–420 | Iguais byte a byte, 22.984 bytes cada, SHA-256 `8322a33bda333038052605940f0e63e6bde8bf93d463ab6820601c367db4192e`. Sem chamada nominal exata pela aplicação atual. A ocorrência parcial de “Lancador.ps1” em `A/ui/management.rs:235` é **gerenciar-lancador.ps1**. Conservar uma entrada funcional e verificar atalhos externos e automações antes de arquivar a outra. Até 420 linhas duplicadas. |
| Lancador.xaml, configuracao.ps1, opcoes-larp.json, captura.png | Os scripts WPF importam procedimento e configuração e leem o XAML em 5–9. configuracao.ps1:4 lê o JSON. Lancador.ps1:393–406 produz captura.png sob demanda. Manter as dependências enquanto houver entrada WPF. A imagem de 147.189 bytes é candidata a arquivo histórico se dispensável. |
| Vereda-configuracoes.exe | 10.320.384 bytes. Sem chamador literal na cadeia atual nem nos atalhos inspecionados. Pode ser ferramenta de captura manual. Arquivar somente após confirmar que não é a cópia de referência. |
| Atualizar Sant Launcher.cmd:16–28 | Atualizador manual documentado em V/SANT-LAUNCHER-UPGRADE.md:3. O hash fixado em 19 corresponde ao EXE do backup pre-saves. Falta Sant Launcher.new.exe e o hash do ativo é outro. Arquivar junto ao pacote histórico, sem executar ou reaproveitar como atualizador genérico. 1.993 bytes. |
| abrir-partida-isolada.ps1:27 | **Há consumidor externo**, o atalho “Sant Launcher - Partida isolada.lnk”. A versão fixa larpcity-v1-3-0 não consta nas oito entradas atuais. `jogar-fork.ps1:21–27` deve recusar a seleção após `procedimento.ps1:37–49`. Tratar como atalho desatualizado. Preservar até decidir se a versão volta ao catálogo. Sem execução para verificar. |
| I/temporarios/ViceHook/45704-1/Kerosene.asi | 4.725.760 bytes idênticos por SHA-256 às cópias em mods-trainer e biblioteca-mods/combinado. PID 45704 ausente. Só considerar o arquivo temporário após fechamento normal, sem módulo carregado nem handle aberto. Preservar a pasta temporarios, exigida em I/suporte/iniciar.py:38–40, e todas as cópias permanentes. |

## 3. NÃO TOCAR (Upstream VODKA / Backup / Protegido)

### Cache, chaves e inicialização

**Não há chave LARP liberada para exclusão isolada.** São 29 no perfil, 29 dentro do ambiente do item Next e uma de cache fora desse objeto, 38 distintas na união. Perfil instalado e versionado têm o mesmo conteúdo JSON. O build.json instalado tem zero chaves LARP literais. Guarda arquivos, identidade, epoch e shaderCacheCommit. O ponto de entrada do pacote versionado é R/scripts/next/Jogar Sant-VI Next.cmd:11,15. O iniciar.py instalado tem guardas extras de qualidade em 57–60. Não substituí um pelo outro.

| Chave sem leitor Rust específico | Dependências verificadas |
|---|---|
| LARP_NVPROFILE_READONLY | R/scripts/next/perfil.json:17, L/versoes.json:29, R/scripts/next/verify.py:65, L/jogar-sant-vi-next.ps1:92, A/core/next.rs:10–11,219–244. O script ignora a sobrescrita desse valor e preserva o que veio do pacote. O stub em G/nvprofile.rs:460 não consulta a variável. |
| LARP_S32_FRONTIER | Perfil:29, catálogo:34. O acesso direto por chave exige “0” em R/scripts/next/iniciar.py:61 e I/suporte/iniciar.py:65. Teste em verify.py:63,73,93,105–106. A chave não é bloqueada nominalmente por A/core/next.rs:8–15. A opção pode parecer ajustável apesar de não controlar S32 no motor. |
| LARP_S3_PLAN | Catálogo:42, R/scripts/next/iniciar.py:62, instalado:66, L/jogar-sant-vi-next.ps1:104. R/scripts/next/package.py:99 copia resident.s3. Os 137.481 bytes ainda são verificados por I/suporte/build.json:17 e iniciar.py:43–46. |
| LARP_S3_COST_EPOCH | Catálogo:43, R/scripts/next/iniciar.py:66, instalado:70, L/jogar-sant-vi-next.ps1:105. O campo epoch permanece necessário ao marcador preparado em iniciar.py:78 instalado e no script PowerShell:136–139. |

**Por que preservar as quatro.** `G/pipeline/manifest.rs:62–248,704–708,714–739,778–782,831–849` exclui uma lista específica e incorpora as outras variáveis LARP e VKD3D na identidade v2, juntamente com o hash do EXE e outros dados. As quatro passam pelo filtro. Mesmo sem outro leitor, a sua remoção altera a identidade quando presentes no processo. O PowerShell exige igualdade de ambiente em `L/jogar-sant-vi-next.ps1:84–108`, forma o envio em 127–130,196 e o launcher protege o conjunto de chaves em `A/core/next.rs:17–22`. O perfil também tem hash em `I/suporte/build.json:21`. Uma futura migração deve sincronizar pacote, contrato de testes, scripts, catálogo, identidade e rollback. Não excluir ou zerar cache para validar.

**Limite da evidência.** Encontrei apenas `partida/cache/pipelines/blobs/warm-manifest-v1.bin` (3.027.976 bytes) com o padrão warm-manifest*. O modo seco consulta v1 em `L/jogar-sant-vi-next.ps1:135,147`. Em `G/pipeline/manifest.rs:48–54,374–383` o runtime busca v2 por identidade e preserva v1 para downgrade. O indicador de manifesto anterior não demonstra reuso de v2. Também não se pode inferir perda dos blobs ou efeito em FPS. Preservar o legado, o marcador e `I/suporte/build.json:226,228`, inclusive o shaderCacheCommit 05cb7953.

**Integridade.** O SHA-256 de I/bin/SantVi.exe confere com L/versoes.json:13 e o commit instalado é d0f1dc52. A divergência em I/suporte/build.json:5 é `bin/bindings.ini`, esperado `e8e5cc000a42e822a9934f84888126dde2ce518d5196888a74f2d5ebe98aceb6`, atual `bb6e346bcdd32b26c94e896bba97373e4617ade726fc5eda788b0b1d49562975`. Se chegar a esse item, a verificação estrita em I/suporte/iniciar.py:43–46 recusará a abertura direta. L/jogar-sant-vi-next.ps1:74 verifica EXE e perfil nesse trecho. Não extrapolar para falha no launcher. Não corrigir o hash nem restaurar bindings automaticamente.

### Rastreio das demais chaves

Cada referência abaixo é um ponto de consumo ou registro em R. Opções declarativas de larp-game são interpretadas em H/settings.rs:221–222. A presença de um leitor não prova que um valor específico seja necessário em todos os modos.

| Chave | Origem | Referência |
|---|---|---|
| LARP_ALIAS_OVERLAP_LIMIT | perfil, ambiente | crates/larp-gpu/src/poolheap.rs:1217 |
| LARP_ALIAS_TILED | perfil, ambiente | crates/larp-gpu/src/poolheap.rs:1191 |
| LARP_BARRIER_MERGE | perfil, ambiente | crates/larp-gpu/src/barriers.rs:999 |
| LARP_CACHE_DIR | raiz Next | crates/larp-core/src/config.rs:28 |
| LARP_CARD_TIMES | perfil, ambiente | crates/larp-gpu/src/cardzones.rs:119 |
| LARP_COMPACT_TEXTURES | perfil, ambiente | crates/larp-gpu/src/mips.rs:2806 |
| LARP_DATA_DIR | ambiente | apps/larp/src/mods.rs:200 |
| LARP_DLSS_PATH | ambiente | crates/larp-gpu/src/dlss.rs:826 |
| LARP_DLSS_PRESET | perfil, ambiente | crates/larp-gpu/src/dlss.rs:752 |
| LARP_FRAME_GENERATION | perfil | crates/larp-game/src/settings.rs:572 |
| LARP_FRAME_RATE | perfil | crates/larp-game/src/settings.rs:463 |
| LARP_GAME_DIR | ambiente | crates/larp-core/src/config.rs:30 |
| LARP_GPU_DETILE | perfil, ambiente | crates/larp-gpu/src/detile_gpu.rs:279 |
| LARP_HEAP_DIRECT | perfil, ambiente | crates/larp-gpu/src/heapfeed/direct.rs:68 |
| LARP_IN_WORLD_PIPELINE_WORKERS | perfil, ambiente | crates/larp-gpu/src/pipeline/make.rs:2722 |
| LARP_LAZY_PIPELINES | perfil, ambiente | crates/larp-gpu/src/pipeline/make.rs:1547 |
| LARP_LOG | perfil, ambiente | crates/larp-core/src/logging.rs:69 |
| LARP_MEM_LOG | perfil, ambiente | crates/larp-gpu/src/hostmem.rs:390 |
| LARP_NEXT_INI | perfil | apps/larp/src/mods.rs:199 |
| LARP_OBJECT_DIRECT | perfil, ambiente | crates/larp-gpu/src/bufobj.rs:75 |
| LARP_PRELOAD_NO_DEPTH | perfil, ambiente | crates/larp-gpu/src/pipeline/make.rs:108 |
| LARP_QUAD_VARIANT_WAIT | perfil, ambiente | crates/larp-gpu/src/pipeline/make.rs:1024 |
| LARP_RESOLUTION | perfil | crates/larp-game/src/settings.rs:430 |
| LARP_RR | perfil | crates/larp-game/src/settings.rs:542 |
| LARP_SHADER_REPLACE | ambiente | crates/larp-gpu/src/shader_replace.rs:450 |
| LARP_STREAMLINE_DIR | ambiente | crates/larp-gpu/src/dlss.rs:830 |
| LARP_SUBMIT_AHEAD | perfil, ambiente | crates/larp-gpu/src/submitahead.rs:62 |
| LARP_TILES_AFTER_COPIES | perfil, ambiente | crates/larp-gpu/src/host.rs:10888 |
| LARP_TURN_LIMIT | perfil, ambiente | apps/larp/src/hooks.rs:2624 |
| LARP_UPSCALER | perfil | crates/larp-game/src/settings.rs:473 |
| LARP_UPSCALER_SCALE | perfil | crates/larp-game/src/settings.rs:490 |
| LARP_WAIT_PIPELINES | perfil, ambiente | crates/larp-gpu/src/pipeline/make.rs:1015 |
| LARP_XESS_FG | perfil | crates/larp-gpu/src/xefg.rs:149 |
| LARP_XESS_PATH | ambiente | crates/larp-gpu/src/xefg.rs:256 |

O mapa do vídeo `L/video-next.ps1:33,56–59,71,87–97` usa LARP_FRAME_WARP para o plano e conferência de DLL. A seleção efetiva é por INI em H/settings.rs:258–259,319–322. LARP_FRAME_WARP_WITH_FG tem leitor em G/framewarp.rs:275. Distinguir options e launchOptions em L/jogar-sant-vi-next.ps1:145. LARP_MODS_DIR e LARP_NO_MODS são lidas em R/apps/larp/src/mods.rs:125,236. As chaves antigas injetadas em R/scripts/next/verify.py:92–108 são entradas negativas de teste de isolamento. A verificação de 81–99 pressupõe **pacote frio** com fontes em suporte/shaders/replace, cache e logs vazios. A instalação atual não é esse fixture. Preservar os testes em vez de esvaziar a instalação.

Há 12 nomes exclusivos dos demais itens de L/versoes.json em relação à união Next, `LARP_CORES, LARP_DSTORAGE_WORKERS, LARP_DS_TRIGGERS, LARP_FAST_DRAW_STATE, LARP_FAST_TABLE_REBUILD, LARP_FEDHEAP_DIRECT, LARP_FEDHEAP_FAST_DIRECT, LARP_FG_BACKEND, LARP_FSR_PATH, LARP_PROMPTS, LARP_SUBRENDER_WORKERS, LARP_TRAINER`. A compatibilidade pertence aos outros executáveis. Não usar o grep do Next como justificativa para podá-los.

### VODKA e tela F10

**upstream VODKA — NÃO remover para não gerar conflito em futuros rebases.** Aplicar aos itens herdados abaixo. Há 75 ocorrências de allow(dead_code) nos três escopos apps/larp, larp-gpu e larp-hle, incluindo cfg_attr. O diff completo adiciona apenas duas, a do getter em respriority e a do módulo BCPack fora desses três escopos.

- `G/overlay.rs:170–174` herdou show_in_corner de 926b76cb:154. A chamada original em overlay/perf.rs:576 saiu. Restaram links de documentação em overlay.rs:113 e overlay/perf.rs:2 e aviso em V/C-release.log:59. O HUD usa overlay/perf.rs:475–494,534–557,622–624 e overlay.rs:1021–1022. Preservar hide_corner, Place::Corner e o banner superior. Se for revisar o delta, atualizar a documentação e validar o caso de falha ao criar o worker. Não contar a função herdada como remoção Sant.
- `G/hdr.rs:93–105,245–271` mantém pq_encode, pq_word, coeficientes PQ e transformação de cor para testes. O uso de produção em 926b76cb:overlay.rs:773 saiu. Avisos em V/C-release.log:3–47. Preservar os testes HDR. `G/draw.rs:393–394` já tinha promoted_srv_report na base. Campos de retenção e layout em G/host.rs:560, G/draw.rs:811, R/apps/larp/src/mips.rs:1888–1934 e H/modules/gameinput.rs:1442 podem sustentar lifetime ou ABI mesmo sem leitura Rust.
- O fluxo F10 está ativo em H/settings/menu.rs:9–10,282,492–493,721, H/settings/menu/view.rs:143,248,375 e G/overlay/sant.rs:23–34,66–100. Os ramos do renderer geral em G/overlay.rs:512–514,539–541,583–587,603–605 ainda distinguem painéis. Não identifiquei um segundo menu antigo removível. Sem marcadores v061, 0.6.1 ou S3/S31/S32 isolados nas fontes Rust dos três diretórios. A ausência textual não descarta código renomeado.
- R/crates/larp-formats/src/bcpack.rs:9–17,24,37,61,311 usa a referência como identidade, parser, fallback e oráculo. Não confinar o módulo todo a testes. R/crates/larp-gpu/tests/v072_cache_compat.rs:278–297 foi atualizado para o delta local. O nome v072 registra a base verificada. R/scripts/next/release.ps1:7–9 define o ID e é uma entrada manual.

### Shaders

- R/shaders/replace contém 202 arquivos, 109 HLSL, seis includes, 86 arquivos auxiliares e um Markdown. Os seis includes têm consumidores. Os cinco passes customizados `002e93a6cc2aa355`, `07c93bfb77fecebb`, `0e64f14fae060d04`, `96ccb14ef981fd85`, `dbdbf36298727135` incluem trace_shadow_rays.hlsli. Sem HLSL ou HLSLI byte a byte duplicados nas duas árvores por SHA-256. Os 196 caminhos esperados coincidem com o instalado, 110 DXIL, incluindo a variante nvidia-od, e 86 auxiliares. Ver R/scripts/next/package.py:40–69,94–99 e verify.py:18–24. O inventário não comprova que todos os passes executem em determinada rota.
- Quatro pares de .compute.views byte a byte iguais, `0873f80dd84a3c5c / 51ada146938b49a2`, `3592426e3e9142d8 / b58eb3ca6ee46427`, `a74a0746279f960d / aeb93e0888250bd3` e `be1e7049f0bd75d0 / c44697c4f620d86e`. G/shader_replace.rs:601,664–665 resolve por nome e hash. Os dois caminhos de cada par são necessários. Todos herdados.
- R/shaders/disabled/README.md:3–15 explica os quatro mesh shaders retirados da distribuição e o include de folhagem. Há histórico de defeitos de geometria e um caso sem culpa comprovada. **upstream VODKA — NÃO remover para não gerar conflito em futuros rebases**. O empacotador usa replace, embora a checagem de data dos includes em package.py:57–58 percorra shaders. Não reativar. Sem sobras .tmp, .bak, .old, .log, .pyc, .orig, .rej ou sufixo ~ nos diretórios de fonte priorizados.

### Launcher e cadeia de chamadas preservada

**Intocáveis** `A/ui/screens/settings.rs`, `L/app/assets/sant-launcher.png` e `L/app/assets/sant-launcher.ico`. Os três SHA-256 atuais conferem com V/backup-sant-launcher-pre-mods-tab/protected.json. Ver A/main.rs:73 e L/app/build.rs:25,32. As onze variantes Screen têm despacho em A/ui/mod.rs:1921–1930. O módulo core/fixture.rs é incluído em core/launcher.rs:1993–1994 e usado em 1853,1881,1914,1943 e ui/maintenance.rs:316. Os quatro scripts em L/tests cobrem mods, perfis, saves e vídeo. Preservar.

| Dependência | Cadeia ou ponto de entrada |
|---|---|
| Execução | A/core/launcher.rs:159,410–414,1086,1140,1170–1206 e L/versoes.json:51 mantêm jogar-versao.ps1, jogar-fork.ps1, jogar-sant-vi-next.ps1 e executar-procedimento.ps1. O catálogo resolve scripts dinamicamente. |
| Next | jogar-sant-vi-next.ps1:15,17,25,66,111 depende de procedimento.ps1, video-next.ps1, save-next.ps1, galeria-compartilhada.json e mods-next.ps1. procedimento.ps1:1 importa galeria.ps1, que lê o JSON em 12. |
| Gestão | A/ui/management.rs:235 chama gerenciar-lancador.ps1. Em 18–23,281 este liga procedimento, fork-compatibilidade, consulta-forks, detalhes-forks, instalar-larpcity, intel-xefg e adicionar-fork. consulta-forks.ps1:64 chama gerar-capacidades.py, que grava capacidades-builds.json em 271. A/core/capabilities.rs:44 o lê. |
| Outros forks | jogar-fork.ps1:15–18,119 e jogar-versao.ps1:17–19 preservam anr-local, intel-xefg, fork-compatibilidade e save-isolado conforme o modo. |
| Estado | A/core/launcher.rs:180,793,1020–1054 e A/core/mods.rs:34,43 leem ou gravam perfis.json, perfil-do-joao.json, ultima-partida.json, preferencias.json e perfil-mods.txt. A/ui/help.rs:16 incorpora o guia. Não limpar dados pessoais. |

## Inventário de disco e retenção

Medido antes da gravação deste relatório. Subpastas são decomposições do pai. Não somar novamente. Nenhum hard link detectado nos arquivos regulares de T, V e I. A junção I/biblioteca-mods/combinado/Kerosene foi ignorada.

| Pasta | Bytes | MiB | Decisão |
|---|---:|---:|---|
| T | 566.939.488 | 540,68 | Total das duas auditorias |
| T/audit-20261215 | 411.843.820 | 392,76 | Uso documental e extrações |
| T/audit-20261215/americas-launcher | 80.425.782 | 76,70 | Manter, inclui saves. HEAD cde3dc97 |
| T/audit-20261215/clancy | 24.315.687 | 23,19 | Opcional após auditoria, 0d66ded8 |
| T/audit-20261215/vodka | 23.646.277 | 22,55 | Opcional após auditoria, 926b76cb |
| T/audit-20261215/repos5 | 28.451.435 | 27,13 | Opcional após auditoria, cinco clones |
| T/audit-20261215/repos5/bogdy | 725.700 | 0,69 | cef5636f |
| T/audit-20261215/repos5/larp | 11.769.362 | 11,22 | 4499cc01 |
| T/audit-20261215/repos5/neo | 1.174.898 | 1,12 | f056456d |
| T/audit-20261215/repos5/rdna | 1.458.891 | 1,39 | c5764df1 |
| T/audit-20261215/repos5/shadder | 13.322.584 | 12,71 | e138276c |
| T/audit-20261215/lmb-latest | 254.590.785 | 242,80 | Manter arquivos compactados e somas |
| T/audit-20261215/lmb-latest / extração 0.5.1 | 70.433.929 | 67,17 | Opcional após uso |
| T/audit-20261215/lmb-latest / extração 0.5.2 | 70.763.031 | 67,48 | Opcional após uso |
| T/audit-20261215/lmb-latest / extração 0.5.3 | 71.254.530 | 67,95 | Manter durante a auditoria |
| T/audit-20261216 | 155.095.668 | 147,91 | Auditoria atual, manter |
| T/audit-20261216/darner | 115.847.512 | 110,48 | Manter, be1f4ab1 |
| T/audit-20261216/lmb-v060 | 39.248.156 | 37,43 | Manter ZIP e src, dos quais 29.583.161 bytes em src |
| V | 259.457.008 | 247,44 | Total antes deste relatório, inclusive arquivos soltos |
| V/__pycache__ | 16.682 | 0,02 | Regenerável |
| V/B1-compat-lf | 6.633.093 | 6,33 | Manter fixture de 182 arquivos, V/B1-RESULTADO.md:53. O instalado tem 196. |
| V/B1-test-temp | 377.063 | 0,36 | Opcional. Seis arquivos de dois proxies PowerShell e larp-fov-menu-60108.ini gerado em H/settings/menu/fov.rs:206. PID ausente. Conferir sessões antes de limpar. |
| V/backup-05cb7953 | 32.482.571 | 30,98 | Manter, 5/5 |
| V/backup-102ef1b7 | 32.858.508 | 31,34 | Último rollback runtime, 8/8 |
| V/backup-130a8771 | 31.629.312 | 30,16 | Manter, 9/9 |
| V/backup-dacc6c05 | 32.428.392 | 30,93 | Manter, 5/5 |
| V/backup-f72e1d67 | 36.125.267 | 34,45 | Manter, 184/184 |
| V/backup-sant-launcher | 21.184.512 | 20,20 | Manter, dois EXEs históricos sem índice conjunto |
| V/backup-sant-launcher-pre-mods | 12.016.283 | 11,46 | Manter, 40/40 |
| V/backup-sant-launcher-pre-mods-tab | 12.169.316 | 11,61 | Último rollback launcher, 63/63 |
| V/backup-sant-launcher-pre-saves | 11.753.814 | 11,21 | Manter, 2/2 e 3/3 |
| V/lmb-v060-audit | 121.160 | 0,12 | Em andamento. Total anterior a este relatório |
| V/mods-tab | 23.922.407 | 22,81 | Provas visuais, antes e depois com 9.628.390 bytes cada |
| V/rtlocal-p0 | 3.298.312 | 3,15 | Fontes, scripts e prova de instalação |
| V/shadow-research | 263.860 | 0,25 | Seis relatórios de pesquisa |
| V/shadows-fix | 237.190 | 0,23 | Scripts, diffs e logs de reprodução |
| I | 6.468.986.340 | 6169,31 | Total protegido, inclusive arquivos soltos |
| I/partida | 5.795.787.068 | 5527,29 | Manter tudo |
| I/partida/cache | 5.791.894.718 | 5523,58 | Ativo, 119.514 arquivos |
| I/partida/data | 3.892.350 | 3,71 | Configuração e saves privados |
| I/bin | 542.455.457 | 517,33 | EXE, DLLs, shaders e bindings |
| I/biblioteca-mods | 98.023.915 | 93,48 | Manter inclusive junção |
| I/mods-trainer | 17.105.465 | 16,31 | Manter |
| I/logs | 10.673.416 | 10,18 | Histórico, sem proposta de expurgo |
| I/suporte | 76.498 | 0,07 | Contrato do pacote |
| I/temporarios | 4.725.760 | 4,51 | Somente a cópia ViceHook é candidata condicional |

**Prova de recuperabilidade das extrações.** Comparei por nome relativo e conteúdo descomprimido, em memória, as três árvores de T/audit-20261215/lmb-latest com os respectivos ZIPs. Em 0.5.1 (09feacd), 927/927. Em 0.5.2 (42e1644), 931/931. Em 0.5.3 (1d8f7e7), 949/949. Zero divergências ou extras. Manter ZIPs e arquivos de somas. As duas primeiras somam 141.196.960 bytes. A terceira ainda é citada em V/lmb-v060-audit/2-RENDER-SHADERS-VISUAL.md:11. Preservar toda a auditoria de 16/12 enquanto a comparação estiver em curso.

**Clones.** Cada HEAD consultado tem zero commits exclusivos em relação às refs remotas locais. Os sete clones somente com .git não possuem índice nem checkout. Isso explica os D exibidos por status. Sem worktrees vinculadas ou alternates nos clones, sem dependência de T nos remotes do checkout R. A disponibilidade futura dos remotos não foi verificada. Preservar a proveniência de V/AUDIT-5-REPOS.md:5, AUDIT-LARP-MORE-BETTER.md:5 e FIX-SHADOWS-CAMERA.md:7. Não excluir T recursivamente. A pasta americas-launcher inclui uma árvore saves que fica protegida.

**Backups.** Recalculei SHA-256 por entrada de index.sha256 nos backups do runtime. Os números da tabela cobrem as entradas indexadas, sem teste de restauração. HEAD^ é 102ef1b7, conferido também em V/INSTALACAO-RTLOCAL-P0.md:44–52. Esses backups guardam conjuntos parciais diferentes e podem depender uns dos outros. Manter a cadeia. Para o launcher, sha256.json e sha256-extras.json foram confrontados com as cópias, inclusive os 63 arquivos do pre-mods-tab. Preservar ainda L/_backup-anterior (10.032.227 bytes), L/backup-configuracoes (44.074.480), L/backup-saves (6.270.844) e os 11 versoes.json.*.bak (137.650). Os 11 pares de imagens de V/mods-tab/antes e depois são byte a byte idênticos. A dupla documenta a regressão visual, sem proposta de remoção.

**Quanto considerar no planejamento.** O cenário imediato é 16.682 bytes de disco gerado mais 191 linhas de fonte. Após concluir a pesquisa, as três extrações verificadas, o bytecode e os resíduos B1-test-temp chegam a 212.845.235 bytes (202,99 MiB). O teto opcional com os sete clones sem checkout acrescenta 76.413.399 bytes e chega a 289.258.634 bytes (275,86 MiB). Estes cenários são cumulativos, excluem backups, B1-compat-lf, executáveis, WPF, capturas, ViceHook e dados ativos. Nenhum byte foi liberado.

**Validação futura sugerida.** Separar uma eventual limpeza de fonte do launcher das alterações do runtime. Conferir os hashes dos três arquivos intocáveis, testes do launcher e capturas na mesma configuração. Para o runtime, validar compatibilidade de cache e o dispatch nos dois caminhos, em cópias privadas, além dos cenários específicos da tabela. Nenhum ganho de FPS, VRAM, tempo de boot ou estabilidade foi medido.
