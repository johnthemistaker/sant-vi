# Sant-VI Next com VODKA 0.7.6

Pacote em espera em `C:\Sant-VI-dev\next-076\pacote`. Sem instalação, partida, preparação de cache real, alteração do perfil NVIDIA ou publicação. A branch original `sant/v075-full` permanece em `91540b50`.

- Merge local `7dec378734ebe79722cd9cd96cfd1e913e1fffea` na branch `sant/next-076`, worktree `C:\Sant-VI-dev\next-076\src`.
- Pais `91540b50d14db9d06dbc6c141ff567473ac9bfca` e `0f331e0875b1fec4acfb663a098a4d4bd7bc0fdc`. A tag anotada `v0.7.6` aponta para o segundo. Base comum `926b76cb`. Foram integrados os 18 commits do upstream aos 12 locais.
- Executável `pacote\bin\SantVi.exe`, ID embutido `sant-next-7dec378734ebe79722cd9cd96cfd1e913e1fffea`. SHA-256 `aa4fec78b5d69eb320185a9d82594faaecbf29e55c584cbd94c1cc7a4c22d3d2`.
- Símbolos `C:\Sant-VI-dev\next-076\SantVi.pdb`, SHA-256 `68e566ca0729c2f5392956c2cf97c002a31d9eacb400c0ec79283cbd66bb78fa`. Os hashes dos 218 arquivos do pacote estão em `pacote\suporte\build.json`. Há também cópia idêntica de `SantVi.exe` junto ao PDB. O pacote contém o binário e seus arquivos de execução, o perfil e avisos de licença. Não contém dados de partida, jogo nem cache. O PDB permanece separado.
- O perfil instalado foi copiado byte por byte. Os runtimes vieram da lista de distribuição do build instalado. A cópia local de `bindings.ini` já divergia do hash antigo. O pacote registra o hash do arquivo atual. `bindings.ini.new` é um arquivo auxiliar fora do inventário. Numa promoção futura, preservar as configurações de quem joga.

## Decisões nos 15 conflitos

### 1. apps/larp/src/subrender.rs

Parti do arquivo de `0f331e08` com o #2784 de `6fe66cac` e reapliquei as diferenças de `102ef1b7`. A numeração abaixo acompanha os 23 marcadores na ordem do merge, contando a partir de 1. Também examinei as alterações locais sem marcador.

| Blocos | Decisão | Resultado |
|---|---|---|
| 1–3 | Mantidos em parte e substituídos em parte | Os testes do upstream cobrem Past46, aliases, predicado nulo, flag RT e escolha do produtor. Os testes locais preservam o viewport por papel e verificam passagem e redirecionamento de RDI em A2/B/C. O ensaio local de redirecionamento cobre também o caminho simples do stub. Os testes duplicados foram substituídos pelos equivalentes. Mantidos o teste de B antes de C e um novo caso depois da retirada de A. |
| 4 | Substituído | Validação de A2 do upstream verifica a leitura, a conjunção e os três usos de `dil`, com cinco verificações em vez de duas. |
| 5 | Mantido e combinado | Sete verificações locais de P11 incluem obtenção, rastreio e pedido da UAV da cena, corpo, alvo 0x6D, limpeza mais epílogo e EndRenderTargets. A verificação do epílogo isolado ficou coberta pela sequência maior. |
| 6 | Substituído e estendido | `LightingOrder` representa o produtor exato A ou A2. Preservada a precedência local também sobre B quando há sincronização, e o caso de B antes de C em Full. |
| 7 | Mantido | Sem crédito para antecipação, o caminho curto local só troca as posições necessárias, respeita a parte fixada da fila e a sentinela. Usa o produtor do upstream. |
| 8 | Substituído e estendido | Com crédito, `order_wave` ordena as tarefas prontas. Restituída a ordem B antes de C em Full. |
| 9–12 | Substituídos e combinados | A seleção dinâmica usa `LightingOrder::current`, ignora o atalho de peso se há dependência e acompanha o índice do produtor. Mantido o índice de B para Full. |
| 13 | Mantido e combinado | `worker_pick` do upstream prioriza o produtor. `full_b_predecessor` impede C de ultrapassar B depois que A/A2 saiu da fila. |
| 14 | Substituído | O parser do upstream preserva Past46 como padrão e os modos None, Past47 e Full com seus aliases. |
| 15–16 | Substituídos | Contabilização de esperas de B e C do upstream mantém a exclusão do tempo bloqueado da média móvel, independentemente da coleta opcional de perfil. |
| 17 | Mantido e combinado | Viewport privado local por papel, quatro cópias alinhadas, com o predicado A2 e a função de limpeza RT do upstream. Preservadas as entradas para testes de redirecionamento. |
| 18 | Substituído | A2 recebe o booleano da conjunção em `dil`. B e C recebem o ponteiro original, como no código local. |
| 19 | Mantido e combinado | A parte B refaz o pedido UAV da cor da cena antes do céu, com `LARP_P11_SCENE_UAV` ligado por padrão. A limpa a flag RT com a rotina do upstream e retorna a `0x1259370` para limpar TLS e lote antes do epílogo em `0x1259375`. |
| 20–21 | Mantidos e combinados | Inicialização local do espaço de RDI na pilha e leitura única de R10 na posição do upstream. A segunda leitura seria redundante. |
| 22 | Substituído | A explicação e o cálculo do upstream retiram as esperas B/C do tempo de trabalho usado pelo escalonador. |
| 23 | Substituído | O upstream verifica as cinco sequências de A2 antes de instalar a divisão em quatro. Mantidos os testes e a instalação do ponto de viewport local. |

Sem marcador, foram reaplicados o teste do destino do viewport, a assinatura do prólogo, os buffers privados, o código de chamada e retorno e a associação ao destino original. Não foi removida uma correção local de imagem. A lista de atlas, votos e RT também inclui arquivos fora de `subrender.rs`.

### 2 a 15. Demais arquivos

| Arquivo | Integração |
|---|---|
| `README.md` | Mantida a opção local `LARP_LEAN_SHADERS`, documentados o modo automático de retenção SR e o retorno à espera ilimitada. |
| `apps/larp/src/main.rs` | Mantidos nome SantVi, ID e `nvprofile --mb` com alias. Entraram versão do pacote e drenagem do logger assíncrono nas saídas. |
| `larp-gpu/src/descriptor.rs` | Uso da lista de entradas e da rotina de retirada do upstream depois de soltar as travas de vistas e de término, preservando a ordem local. |
| `descriptor/stage.rs` | Rotina testável do upstream com validação local `answers`, que mascara o bit de textura ao conferir a geração. Mantidos contagem LetGo, retenção por lista/fence, remoção do intervalo, testes de reutilização e publicação após paginação. |
| `dlss.rs` | Máscara reativa local, limites de nativa e correções SR/RR preservados. A escala automática por console e a liberação condicional de SR vêm do upstream. |
| `drivercache.rs` | Mantida a espera local pelos compiladores no trabalho ocioso, com revalidação por trecho. Entraram detecção do mapeamento, sonda inicial, repetição após espera longa e telemetria. A política de RAM foi conciliada conforme descrito abaixo. |
| `framewarp.rs` | Mantidos o filtro do analógico DS4, integral até a captura, pausa de FG e caminho direto com XeFG inativo. NGX sob demanda, falha persistente e guardas #2629/#2633 vêm do upstream. O intervalo usa o instante da integral quando há captura e o da leitura para amostras brutas. Relógio regressivo, mudança de geração, pausa ou intervalo acima de 50 ms interrompem a extrapolação indevida. |
| `overlay.rs` | Mantidos RGBA pré-multiplicado, transparência, prioridade do F10 e retenção das texturas até a fence. Quarto espaço para alertas, que evita F9 e a faixa de progresso e fica oculto com F10. O Sant aplica o branco HDR ao compor o painel em `planes.rs`. Converter para PQ também no upload aplicaria a correção duas vezes. |
| `overlay/perf.rs` | Preservados F9 compacto/detalhado, métricas locais e sincronia com F10. Adicionados amostragem do diagnóstico, limite e sugestão. O modo compacto só recebe avisos de memória. O desenho Sant foi atualizado para exibir as novas linhas. |
| `pipeline/host.rs` | A proteção dos dois shaders solares vale para todas as GPUs e tem precedência. Mantidas a lista local de shaders sem promoção e a retentativa controlada. |
| `pipeline/manifest.rs` | União das opções exclusivas de execução, incluindo os controles Sant, envio antecipado, HDR, áudio, stripes e a nova chave de espera. Mantidos os testes de identidade. |
| `texevents.rs` | Mantidas a paginação e a política local de leitores. Entraram contagem de tarefas de detile pendentes e notificação ao publicar a vista. Testes nos limites de 16, 17, 18 e 24 CPUs lógicas. |
| `larp-hle/src/settings.rs` | Mantidos valores do Next via INI, F9 gravável e memória do tamanho original do pool. Entraram alertas, limite de FPS, branco HDR e restauração do nível de preto após a atualização inicial. |
| `settings/menu.rs` | Mantidos painel translúcido, PT-BR, controles, avisos de combinações e visibilidade do Next. Abas Imagem, HDR e efeitos, Experimentais e Controles, com leitura “Limite” e F11. As duas primeiras repartem visualmente a mesma seção `[picture]`. |

A atualização não converte o INI nem muda nomes das chaves anteriores. O editor conserva chaves sem seção, seções alheias, BOM, comentários e valores desconhecidos. As versões anteriores podem ignorar as opções novas. O modo `LARP_NEXT_INI=1` continua usando as seleções do arquivo sem bloquear o F10. As comparações devem confirmar os valores efetivos, além do JSON.

## O que permanece e o que muda

- Permanecem os ajustes locais de reserva de geometria, paginação limitada, republicação de SRVs, proteção de leituras, BLAS, DLSS-G sem HUD, XeLL, compactação, BCPack híbrido, zlib, DirectStorage e barreiras do painel. O diff contra `91540b50` é vazio em `shaders/`, `crates/larp-shader/`, `shader_cache.rs` e na prova de compatibilidade.
- `102ef1b7` conserva a visibilidade nos bits altos do atlas e os endereços de cada escritor. `d0f1dc52` conserva os votos dos dois pixels, as reduções por tile, a reutilização do ballot de alocação e as pilhas nativas. `91540b50` conserva a proteção de RT local, a união das duas metades Wave32 no compute `4e816e1ef600ddcf` e a filtragem de valores inválidos na água em `6871d6e4b3ac9a10`.
- Entraram prioridade e contenção do #1896, doação ao worker que ainda possui a época correta, logger assíncrono, staging em bloco, pool de queries, detile em lote, `CopyBatch`, caches e proteções de descritores, áudio e busca de memória para ultrawide. Os 55 arquivos modificados do launcher ficaram idênticos à tag. Não houve build ou instalação dele.

## Perfil, variáveis e imagem

O `perfil.json` de origem e o do repositório têm os mesmos bytes. As 29 chaves permanecem intactas. Na busca estática em `apps/larp`, `crates` e `scripts/next/iniciar.py`, nenhuma chave perdeu os arquivos que já a referenciavam. Nenhuma foi renomeada ou removida. O perfil pede saída 1920×1080, DLSS K a 2/3 (1280×720 internos), 40 FPS, FG e RR desligados. `LARP_S32_FRONTIER=0` segue conferido por `iniciar.py`. A precedência do INI do Next continua valendo. Não consultei settings ou saves reais. Não reduzi a qualidade nem a resolução. Não há medição de imagem ou desempenho em jogo.

| Variável ou ajuste | Efeito em relação à base local |
|---|---|
| `LARP_WORLD_WAIT_LIMIT` | Nova chave Sant. Ausente mantém 4 s para trabalho comum e 10 s para trabalho persistente. Somente `0` remove o prazo. Inicialização e culling continuam sem prazo. Aplica-se a quem espera um worker, sem interromper uma chamada síncrona ao driver. |
| `LARP_WAIT_PIPELINES=1`, `LARP_QUAD_VARIANT_WAIT=1` | Mantêm a seleção das esperas, inclusive variantes quad. Passam a respeitar o prazo acima no mundo. Após expirar, o pipeline fica marcado como lento e pode haver descarte até ficar pronto. |
| `LARP_PIPELINE_HOLD_PRIORITY` | A doação ao dono da compilação usa prioridade acima da normal por padrão. `normal` solicita a normal. A verificação de época impede doar ao sucessor. |
| `LARP_SYNC_LOG` | Novo. Logger assíncrono por padrão, `1` força o síncrono. As medições têm tratamento próprio se a fila saturar. |
| `VODKA_BATCH_DETILE` | Passou de opt-in a ligado por padrão. Agrupa comandos, sem alteração do código de shader. |
| `LARP_DEFER_CLOSE` | Novo, ligado por padrão. Posterga o fechamento de listas dentro dos limites do upstream. |
| `LARP_ALLOCATOR_RESETS` | Novo. Zero em Windows nativo, 600 no Wine por padrão. |
| `LARP_AUDIO_CORES`, `LARP_AUDIO_MMCSS` | Novos. `fast` e desligado, respectivamente. A colocação considera núcleos físicos e híbridos. |
| `LARP_THIN_STREAM_YIELD` | Novo e desligado por padrão na tag final, após a revisão do upstream. |
| `LARP_HDR_REFRESH` | Novo, ligado por padrão quando HDR está ativo. Atualiza o nível de preto por um quadro e restaura, respeitando mudanças do título. Verificar a transição e o brilho dos menus se HDR estiver em uso. |
| `LARP_HDR_PAPER_WHITE`, `LARP_HDR_MAX_NITS` | O branco dos painéis é ajustável ao vivo. Esses dois ajustes e `LARP_VIEW_STRIPES` estão entre as opções que não mudam a identidade dos blobs. O brilho da cena segue separado. |
| `LARP_UPSCALER_SCALE` | A escolha explícita não muda. Em Auto, Series S sobe de 0,5 para 2/3 e Series X conserva 0,5. Uma escolha interna explícita continua prevalecendo na mesma rota do INI. |
| `LARP_DLSS_KEEP_SR` | Antes ligado. Agora automático, com liberação de SR ocioso após pelo menos 3 s e quatro sucessos consecutivos de RR, se orçamento abaixo de 10 GiB ou folga abaixo de 1 GiB. Recriação em menos de 15 s bloqueia a liberação automática pelo restante da sessão. `1` conserva, `0` libera. RR está desligado no perfil. |
| `LARP_LIGHTING_3WAY_SYNC`, `LARP_P11_SCENE_UAV` | Past46 e pedido UAV ligado já eram os padrões locais. O primeiro agora vem do upstream. A proteção solar foi estendida aos outros fabricantes, mantendo o caminho NVIDIA. |
| `LARP_DRIVER_CACHE_TRIM`, `LARP_TRIM_DRIVER_CACHE` | Escolhas explícitas preservadas. Com as duas ausentes em NVIDIA nativa e RAM a partir de 24 GiB, mantive o aquecimento inicial e a resposta a espera longa, sem as cinco varreduras periódicas. Em memória menor continua a política adaptativa. Há tentativas após criações sem blob enquanto o mapeamento não foi confirmado. |
| `perf_alerts` | Nova chave no INI, sem variável de lançamento. Automático por padrão, com `always` e `off`. F11 dispensa alertas ou alterna a barra conforme o modo. Recomendações não mudam opções. |

## Cache e NVIDIA

- `validate_shaders(fresh=True)` conferiu as saídas geradas pelo DXC 26100. `validate_shaders` também passou no pacote. Foram confrontados por nome e SHA-256 todos os 110 DXILs e 86 sidecars com o diretório instalado e seus hashes de distribuição. Nenhuma diferença, inclusive em `nvidia-od`. São 202 arquivos de origem no inventário. A compilação dos replacements em diretório temporário não executa o preparo de shaders do jogo.
- O teste de distribuição da 0.7.6 espera 182 itens ativos. A primeira execução diretamente nos 196 arquivos do Next rejeitou `1d7b30217b395cd8.vertex.dxil`, aposentado. Repeti o procedimento de `portes-abc/stage.py` só em uma cópia de teste, excluindo os 14 itens presentes na lista de aposentados e convertendo os 86 sidecars para LF. Nenhum DXIL foi modificado. O teste e suas referências originais permanecem intactos. Os 196 arquivos reais foram validados separadamente, sem normalização.
- Mantidos `shaderCacheCommit=05cb7953e258c3d22bae8370c31145a79117e7b8` e `epoch=a018883b3991082352b04d5beb92725f7c089198646656e80aa538b79aa22ead`. O gate confirma formatos e entradas de tradução, nomes de blobs e descrição de PSO. Não houve reconstrução de VSH5 ou PSO do jogo nesta tarefa. A aceitação dos blobs pelo driver e zero falhas em execução só podem ser comprovados pela bateria.
- O hash BLAKE3 do EXE inteiro entra em `pipeline/manifest.rs`. O novo executável exige uma identidade `warm-manifest-v2-<hash>.bin` diferente. O atalho anterior deixa de valer para esta identidade. Sem entrada válida, o runtime volta às descrições normais e pode reutilizar os blobs existentes para preencher o novo manifesto. O v1 não é prova de aquecimento do v2. Não copiar ou falsificar identidades.
- Para respeitar a exclusão de `Lancador`, consultei a cópia `backup-sant-launcher-pre-mods-tab` junto deste relatório. Em `src/core/model.rs`, `supports_preload()` exclui o Next. `jogar-sant-vi-next.ps1` rejeita `preload` e informa que o manifesto se atualiza ao jogar. Assim, nessa versão do launcher, “Aquecer” não recompõe previamente o manifesto do Next. `prepare-shaders` para shaders é uma ação distinta. O launcher em uso não foi inspecionado diretamente ou executado.
- O início normal de `nvprofile` segue sem escrita. `LARP_NVPROFILE_READONLY=1` também impede `ensure_mb` de entrar na rotina de escrita pelo comando manual. Nenhum comando de perfil foi executado.
- `drivercache.rs` reconhece mapeamentos de `\NVIDIA\DXCache\`, verifica caminho e identidade por trecho e usa `VirtualUnlock` no processo. Não contém operação para alterar ou apagar arquivos de cache e exclui D3DSCache. Existe uma ressalva importante sobre o upstream. Se não detectar uma vista de pelo menos 1 GiB, pode criar um PSO de compute sintético, nunca despachado, para provocar o mapeamento. A criação pode levar o próprio driver a atualizar o cache interno. Não há garantia de zero escrita indireta quando o jogo rodar. Não executei essa sonda. A espera da sonda é limitada a 15 s. O trim inicial pula trechos se compiladores ainda estiverem ativos e agenda nova tentativa ociosa.

## Compilação e validação offline

Usei a trava pesada com criação exclusiva, identificação de proprietário e remoção condicionada ao conteúdo. Máximo de seis jobs, uma thread de testes, prioridade abaixo da normal e temporários sob `C:\Sant-VI-dev\next-076`. Build `cargo build --offline --locked --release -p larp --bin SantVi`, `RUSTFLAGS=-C target-cpu=native`, `DXC` do Windows Kits `10.0.26100.0\x64`, LTO fat, uma unidade de geração e otimização 3. Não foi necessário baixar crates. Tempo de build informado pelo Cargo de 6m 06s. O build emitiu avisos de código sem uso (conversão PQ por CPU e rotina antiga de painel) e a mensagem do linker sobre a biblioteca de importação. Não houve erro de compilação.

| Suíte Rust | Aprovados | Ignorados |
|---|---:|---:|
| larp-core | 30 | 0 |
| larp-game | 87 | 0 |
| larp-loader | 41 | 0 |
| larp-ultrawide | 37 | 0 |
| larp-gpu | 1.256 | 45 |
| larp-hle | 472 | 4 |
| SantVi, binário em modo de teste | 119 | 1 |
| v072_cache_compat | 5 | 0 |
| shadow_atlas | 8 | 0 |
| texture_repairs | 2 | 0 |
| **Total sem repetir filtros ou subprocessos** | **2.057** | **50** |

Zero falhas no fim. O total exclui as repetições do gate e os subprocessos chamados pelos próprios testes. No mesmo recorte da referência de 1.633, com apenas `heap_events` para o binário e sem core, game ou ultrawide, foram 1.786 aprovados. Nos primeiros ensaios corrigi a integração do relógio de amostras brutas do controle e a busca de opções do teste de INI pela aba correta. O caso de ida e volta agora também cobre `perf_alerts` e `hdr_black_level`. O teste de saturação do logger confirma a entrega única de uma expiração mesmo com a fila cheia.

`scripts/next/verify.py` passou em três verificações. O teste que exige instalação foi ignorado. Atualizei a prova de ordem da fila de cópia para seguir `CopyBatch::record` e `flush` até a fence. O gate Fast foi executado em cópia de trabalho com base `91540b50`, caminhos em C: e binário SantVi. Mantive as verificações de repositório e as 15 chamadas de teste de runtime, incluindo as cinco provas de cache. O script original exige F:, binário vodka e build do launcher. Removi essas exigências na cópia temporária e excluí o bloco do launcher. Não rodei Full, Virage, benchmark ou jogo. `git diff --check` passou.

## Bateria automatizada

Comparar somente `91540b50` e `7dec3787`. Usar a mesma rota urbana, save, câmera, horário, console, ajustes de imagem e resolução efetiva em ambas. Registrar a identificação do binário, o INI efetivo, os tamanhos de renderização e de saída, preset, limite de 40 FPS, FG e RR. Separar a primeira passagem de formação do manifesto das passagens aquecidas. Repetir a rota nas mesmas condições. Não usar a sessão de formação do manifesto como amostra quente.

1. Conferir `pipelines: ... cache reuse` e exigir zero em `shader_misses`, `no_entry`, `made_without`, `damaged` e `refused` nas passagens quentes. Registrar skips, recompilações, PSOs pendentes e `order_violations`. Qualquer falha de reaproveitamento precisa ser explicada antes da comparação.
2. No novo build, contar os avisos `pipeline: world wait expired` por chave, quadro e duração. `world_wait_expirations` é cumulativo por processo e `first_for_pipeline` permite separar a primeira marcação de outras threads em espera. Usar diferença de contadores no intervalo, sem somar valores cumulativos. O limite não cancela a compilação. A referência não tem esse prazo nem o contador.
3. Nas linhas `pipeline: render interval totals`, somar `dropped_count` (draws diretos, mesh e dispatches) e `indirect_count` separadamente por segundo completo. Não atribuir todo descarte ao timeout. Correlacionar com as chaves, hitches e imagens. Para a referência, usar também a métrica comum de descartes por quadro e registrar o arredondamento. Ausência do novo evento na base não equivale a uma medição de zero.
4. Medir preparo de CPU e tempo de quadro em p50/p95/p99, FPS reais, 1% e 0,1% baixos, GPU ocupada, espera de PSO, travadas acima de 100 ms e 1 s, VRAM, RAM, commit e estado do warm-map. Os 12,4 ms de preparo e 40,5 ms de quadro são referência anterior, sem resultado novo de desempenho nesta entrega.
5. Conferir sombras RT locais e solares, atlas, cabelo, iluminação, céu em blocos, água, estabilidade no movimento, texturas tardias, HDR quando aplicável e avisos sobrepostos a F9/F10. Conferir se uma expiração deixa objetos ou iluminação ausentes. Ganho de FPS acompanhado de perda de imagem, descartes extras ou falhas de cache não comprova uma melhoria segura.
