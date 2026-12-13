# Sant-VI · Vodka 0.4.15 · diagnóstico do longrun

## Sessão e configuração

[M] Sessão de 10/12/2026, 10h27min40s a 12h15min13s BRT. O runtime registrou encerramento após fechar a janela. Hash SHA-256 do EXE de uso conferido em disco: `5D7F415B2933959000E3BB770FF28A224E29A722F0960BCFF1AC74A4D5738ED0`. O catálogo liga esse EXE à tag 0.4.15, `7c48fd881afb6aaca5a5056d15de48be23c5f0e1`. Checkout isolado em S: a partir desse objeto local. [stdout](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.log:1) · [Encerramento](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:4480)

[M] Título Series X 1.0.2.1 (`b99f876b…`), saída 1920×1080, DLSS Quality a 1280×720, **preset K**, RR desligado, RT ativo, texturas Full, luz alta, reflexos médios, Reflex Boost e DLSS-G Streamline 2× solicitado. O INI pediu 40 FPS. O launcher passou `--stream-budget 2800`. O log confirma que a meta das categorias foi escalada e o pool total nativo continuou em **6.236 MiB**. Os 2.800 MiB são o parâmetro de streaming do título. [Configuração inicial](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.log:19) · [DLSS efetivo](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:1493) · [Pool](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:36) · [RT](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:112)

[M] O menu começou com até 11 draws/quadro nos blocos iniciais. A fila inicial, alimentada por 60.619 receitas conhecidas, liberou input às 10h43min42s. O primeiro bloco denso chegou às 11h00min15s. Entre 674 blocos com pelo menos 4.000 draws/quadro, a mediana foi **6.732 draws/quadro** e o máximo **15.381**. A missão foi confirmada pelo jogador. O log não fornece marcador para delimitar seus trechos ou identificar save/rota. [Fila inicial](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:92) · [Input](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:837) · [Primeiro bloco denso](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:1501)

## Memória e FrameGen

| Horário BRT | Evidência do log |
| --- | --- |
| 11:00:15 → 11:00:25 | Primeiro `presented_each=1`, reinício automático e primeira confirmação `presented_each=2`. |
| 11:10:02.188975 | Primeiro `slDLSSGGetState=39`. Às 11:10:05.617692, o FG volta a registrar 2×, status 0. |
| 11:30:04.942064 | Última amostra de status 0 com 2×. Às 11:30:19 há avisos de reset do temporizador de FG. |
| 11:44:18.238962 | Primeiro `slDLSSGSetOptions=39`. A direção on/off da chamada não está no aviso. |
| 11:44:28.261530 | `manageVRAM` registra **7.828,27 MB alocados / 7.012,42 MB de orçamento**, folga de **−815,85 MB**, conforme a contagem do Streamline. |
| 11:44:31.228744 → 11:44:31.263351 | Valores de **7.793,52** e **7.810,02 MB** no mesmo orçamento, folga de **−781,10** e **−797,60 MB**. |

[M] O SDK correspondente à DLL 2.14.16 define 39 como `eWarnOutOfVRAM`. A Vodka imprime cada par API/resultado uma só vez e o resumo de FG só roda quando GetState retorna sucesso e o caminho chega com inputs. O aviso confirma pressão de VRAM. O instante da última imagem gerada é indeterminado. A pressão pode ter começado antes dos 12 avisos `manageVRAM`, todos concentrados em 3,0 s. [SDK 2.14.16](https://github.com/NVIDIA-RTX/Streamline/blob/625db07/include/sl_result.h#L32-L74) · [GetState e recuperação](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:1968) · [Último FG 2×](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:2796) · [Aviso SetOptions](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:3370) · [Amostras de orçamento](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:3377) · [Filtro de avisos](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/streamline.rs:756) · [Registro de estado](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/dlssfg.rs:1698)

[M] Contagem explícita do log: zero linhas de uso local/não local via DXGI, zero linhas de `cardzones`, zero de `framewaits`. A série de uso local, folga DXGI e memória compartilhada é irrecuperável a partir destes arquivos. Os MB acima são os valores impressos pelo plugin. [Conjunto extraído](./evidencias/resumo.json) · [Amostragem disponível na release](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/hostmem.rs:372)

[I] `cardmem` tem margem de orçamento e o shim de textura tenta reutilizar a classe correspondente. Se a tentativa em heap já existente falha, o shim ainda pode criar espaço para entregar o recurso solicitado. A folga livre de um heap subalocado e os créditos aguardando fence em `Store::trim` não identificam as faixas reutilizáveis na classe do pedido. O fragmento de log disponível não atribui a pressão a esse caminho, mips retidos, RT, upload, contabilização compartilhada ou residual do driver/FG. Com a política automática, a retenção do store tem teto de até 512 MiB de texturas, e menos próximo deste orçamento. Soltar alocações dentro de um heap pode não reduzir o uso local. [Orçamento](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/cardmem.rs:234) · [Fallback de alocação](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/d3d12ma/shim.cpp:154) · [Store::trim](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/mips.rs:1774) · [Contabilidade](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/texheap.rs:199)

[I] A integração Streamline usa `eRetainResourcesWhenOff` inclusive ao desativar FG. É uma trilha específica se crescer o residual sem crescimento dos pools. O SDK recomenda manter os recursos em pausas curtas e liberá-los explicitamente em desativações prolongadas. A presença da flag não atribui o crescimento a FG. [Integração Vodka](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/streamline.rs:886) · [Guia DLSS-G NVIDIA](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS_G.md#64-disabling-frame-generation)

## Desempenho ao redor do aviso

[M] Recorte com 5.500–9.000 draws/quadro, até cinco minutos de cada lado do primeiro aviso de orçamento, excluindo a faixa de transição de cinco segundos de cada lado. FPS e preparo são medianas das linhas periódicas calculadas sobre o último ~1 s. p50/p95/p99 são medianas dos respectivos percentis por bloco de ~5 s dos intervalos entre retornos de Present do título. FPS não inclui quadros gerados. As cenas não foram pareadas. [Acumuladores da Vodka](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/host.rs:13540) · [CSV de quadros](./evidencias/quadros.csv) · [Reprodução](./ler_longrun.py)

| Métrica | Antes do aviso | Depois do aviso |
| --- | ---: | ---: |
| Blocos selecionados | 17 | 28 |
| Draws/quadro, mediana | 6.673 | 6.910 |
| FPS do título | 24,5 | 25,85 |
| p50 / p95 / p99 de frametime | 38,0 / 50,7 / 75,9 ms | 38,0 / 50,8 / 56,45 ms |
| Pior p99 de bloco | 117,1 ms | 193,7 ms |
| Maior intervalo | 208,3 ms | 216,1 ms |
| Preparo CPU, mediana | 12,8 ms | 12,55 ms |
| Espera síncrona registrada, mediana / pico do bloco | 0,0 / 1,3 ms | 0,0 / 0,3 ms |

[M] No longrun denso inteiro, mediana de **24,9 FPS**, p50/p95/p99 de **39,0/50,5/61,2 ms**, preparo mediano de **11,65 ms** e máximo de **27,9 ms** nas linhas periódicas. O início em 3D teve intervalo de **6.103,4 ms** junto de duas esperas explícitas por PSO de **2.370 e 3.875 ms**. Em gameplay tardio houve intervalos de **599,7**, **695,9** e **735,8 ms**. A lista de esperas de PSO também contém 289 e 283 ms em gameplay inicial, mas não atribui os maiores hitches tardios. Alguns blocos do boot registram quedas de draw e avisos de RT. O relato visual positivo do usuário cobre a sessão manual. [PSO do primeiro 3D](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:1494) · [Hitch de entrada](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:1500) · [Hitches tardios](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err:4348)

[I] O recorte controlado por carga aproxima o número de draws, mas o FPS real e o preparo mediano não pioram visivelmente depois do aviso. Isso separa a queda de apresentação de FG dos stutters que já existiam. A coluna “on the GPU” mede tempo síncrono de submissão/espera, não execução de shaders. O tempo de preparo pode sobrepor GPU. Portanto o longrun não permite atribuir os milissegundos restantes da GPU a nenhum passe. [Código do acumulador](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/host.rs:13595)

[M] `sendprep` está ativo. Nas janelas de 5 min em torno do aviso, dividiu **386 / 59.148** chamadas antes e **2.571 / 49.774** depois. O custo mediano de planejar foi **0,143 / 0,159 ms/quadro**. As antecipações medianas dos grupos foram **0 / 0,15 ms/quadro**. Há janelas em que a antecipação sobe, sem equivaler a ganho de FPS. [Telemetria longa](./evidencias/sendprep.csv)

## Primeiro delta

A sonda local aumenta a resolução da telemetria de textura, com `LARP_MEM_LOG=1` e `LARP_TEXHEAP_DETAIL=1`. Só executa na cadência do log de memória, a cada 10 s ou na detecção do cruzamento de orçamento. Para cada uma das cinco classes, registra blocos, alocações, bytes de blocos, bytes ocupados e maior faixa livre antes de alinhamento. A linha existente traz, no mesmo instante aproximado, uso e orçamento local/não local, slack total, bytes mantidos pelo store, classes de recursos e contadores de fallback. Os cinco snapshots são lidos em sequência. O patch observa o alocador sem trocar o comportamento de admissão, a qualidade ou as chaves de cache. [Código da sonda](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/texheap.rs:227) · [Cadência e integração](S:/Sant-VI-dev/vodka-20261210/src/crates/larp-gpu/src/hostmem.rs:387)

A primeira tomada de diagnóstico deve registrar os pools com FG desligado e associar `LARP_CARD_TIMES=1` a uma janela curta da cena/rota para obter passes quentes, tempo em listas, lacunas e `framewaits`. O teste de desempenho mantém a instrumentação pesada desligada nos dois braços. Use a mesma Vodka original como A, Series X, 1080p, DLSS Q preset M, FG off, pose, câmera e rota iguais, `--stream-budget 2800`, e validação de mips, sombras e RT no mesmo trecho. Comece com 45–60 s de rua densa com pose fixa e um trecho curto de retorno à mesma zona. Repetir o trecho inicial em A para medir o ruído de rota/cache. Se a pressão aparecer só após visitar conteúdo, amplie apenas o trajeto necessário. Um teste posterior com FG 2× verifica margem de segurança e continuidade da geração.

- Se bytes livres agregados crescerem enquanto a maior faixa livre encolhe na classe sob pressão, instrumentar/classificar um pedido concreto e seus bytes em voo. Só então ensaiar um ajuste na classe observada e medir crescimento físico, mais alocações e equivalência de imagem.
- Se blocos/alocações de textura estiverem estáveis e o crescimento for de RT, cópias ou residual, perseguir a classe que subiu. Evitar atribuir memória não local a paginação de textura sem correlacionar tempo e uso.
- Priorizar os passes pelo tempo medido na própria Vodka. O primeiro hitch tem trilha independente em PSO de primeira referência. A ação nessa trilha é coletar chave de pipeline, estado do blob e tempo dentro do driver para um prewarm seletivo, sem liberar draws por timeout nem elevar permanentemente a residência ampla.

Use cópias físicas separadas da mesma semente Vodka (DXIL, receitas e blobs) no SSD C:. A rodada abortada demonstrou a necessidade de manter os caches ativos fora do HDD. O relatório de migração está em evidencias/ssd-20261210/RELATORIO.md. Os saves da instalação apontam para uma junção da pasta de uso. A instância privada deve copiar a partir da origem física, com galeria desativada. Nenhum recibo de preload é transplantado; confirmar hits e observar primeira utilização. Nenhum novo aquecimento integral foi executado. Os gates de diagnóstico não editam tradutor, replacements, root signatures ou receitas. [Handoff de caches](C:/ReC-relatorios/_work/transicao-astra-20261210/CACHES.md:55)

## Estado da frente

- Espaço na verificação inicial: C: **5,03 GiB** e S: **314,56 GiB**. Target, caches privados do Cargo e temporários da compilação ficam em S:.
- Fonte de uso Vodka, R2C e LarpCity de referência foram consultadas localmente. A instância de uso do Vereda, seus saves e caches não foram alterados. Nenhum boot do jogo.
- Implementação na frente `S:\Sant-VI-dev\vodka-20261210\src`. O leitor do log e sua saída preservam as linhas de origem.

- [R] Commit local d1f6f97d67b2cafe3c3d7cc8f804d75ed93da30d, branch local/vodka-0415-texheap-diag. Build release offline pela fila terminou em 3m31s de Cargo. O EXE de diagnóstico tem SHA-256 9E8231618ECD00369E1F957F2D0525359D603EFB4612E48DA1C2377D616D5F5D. [Build](./evidencias/sonda-texheap-20261210-123406.log) · [EXE](./target/release/vodka.exe)
- [R] Teste fora do jogo em WARP com a biblioteca linkada pelo build confirmou as cinco classes, fallback de crescimento em pool vazio e retorno dos intervalos livres após liberar as alocações. O teste não mede o estado do alocador da RTX em jogo. [Teste](./validar-texheap.cpp) · [Saída](./evidencias/validar-texheap-warp-20261210-123848.log)
- Pendente: preparar as instâncias privadas de jogo, capturar a rota diagnóstica e escolher um delta de política com base nas classes medidas. O dado que se perde ao interromper aqui é a atribuição em jogo, pois os contadores de allocator/filas ainda não foram coletados na RTX.

## Continuação exclusiva na Vodka

A original 0.4.15 é o braço A e a sonda local é o braço B. Cada braço tem executável, dados, cache e temporários próprios no SSD C:. A origem do conteúdo é o cache da Vodka. As pastas shaders, pipelines e dstorage foram selecionadas para a semente, incluindo as receitas, blobs e leituras reaproveitáveis. O título usa o mesmo arquivo em C: nos dois braços.

A primeira tomada é diagnóstica. Use a sonda B com o perfil diagnostico. Depois de o jogo liberar o controle, faça aproximadamente 60 segundos no checkpoint de rua densa, incluindo um retorno para a mesma área se for possível manter a cena comparável. Feche pela janela. O script grava config.json, play.log e play.err em C:\Sant-VI-dev\vodka-20261210\capturas. O log registra as configurações efetivas do jogo e o runtime define FG off, DLSS Q preset M, saída 1080p e Series X. O perfil desempenho é reservado para comparações pareadas posteriores, com os timestamps e a sonda detalhada desativados.

Execute como usuário normal, com a saída de áudio EDIFIER conforme a configuração local do projeto. A partida diagnóstica exige o argumento -Jogar. Sem esse argumento, o script mostra binário, argumentos, caminhos e variáveis sem executar o jogo.

~~~powershell
pwsh -NoProfile -File 'C:\Sant-VI-dev\vodka-20261210\partida-vodka.ps1' -Braco B-sonda -Perfil diagnostico -Jogar
~~~

O leitor do log extrai DXGI, as cinco famílias do texheap e as seções de GPU e CPU. O parser foi conferido com o longrun original e uma amostra sintética do formato novo.

