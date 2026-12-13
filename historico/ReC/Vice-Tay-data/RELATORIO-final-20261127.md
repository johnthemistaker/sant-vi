# Relatório técnico da RTX 5060 Ti · 27/11/2026

**Retomado com saída de áudio ativa.** A base é VI-BR-PORT 2954325. A preparação de comandos, a pressão de RAM e a composição em 1080p foram medidas na cela. As duas metas de caminhada seguem abertas.

## Imagem e desempenho

O controle aquecido Vice-Tay 2532474 release (424B6932), Series S, upscaler 6, saída 1920×1080, resolve de luz 1280×720, sem RT nem geração de quadros, exibiu Lucia nos dois enquadramentos sem as grandes faixas da referência de 15:23 UTC. O shader volumétrico permaneceu ativo. A causa das faixas a frio segue aberta. A rodada de 16:15 UTC não executou caminhada; o enquadramento mudou antes do prazo artificial de 240 s, posteriormente removido do runner. [Janela](cela-supervisao-runs/20261127T161543Z-4ba17c25/janela-1696.png) · [Interior](cela-supervisao-runs/20261127T161543Z-4ba17c25/interior-2072.png)

O VI-BR-PORT oficial 2954325320735fa8b56a15e7f3e9654965e3462e, release SHA-256 85CEACD9B992A85A63D3E8ADCF8B60ACE77AE3CC7AB2B2936C1F93155825365B, compilou localmente em 85 s. O preset Series S NVIDIA, com RT_MISS=1, upscaler 6, FG desligada e o jogo no D:, informou display de 1920×1080 ao título, apresentou superfície 3840×2160 e registrou resolve de luz 1280×720. A primeira passagem exibiu o beliche, a mesa e a porta; no interior faltaram o rosto e o pescoço de Lucia. A fila ainda tinha mais de mil pipelines. O vídeo registrou 9.865 quadros; o runner consumiu oito comandos Enter e nenhum S/A/D. [Janela](cela-supervisao-runs/br-20261127T162622Z-87660600/janela-9072.png) · [Interior](cela-supervisao-runs/br-20261127T162622Z-87660600/interior-9392.png) · [Perfil exato](cela-supervisao-runs/br-20261127T162622Z-87660600/profile.json)

## Medições confirmadas até a rodada inicial BR

Ainda não há mediana confirmada por cinco minutos caminhando no fundo nas duas rodadas acima. A referência histórica 2D72C6, sem RT/FG, saída 1280×720 e resolve 640×360, tem 285 amostras de host a fila zero na janela parada (25 min, 9,4 FPS de mediana, 4.445 draws/quadro e 84,4 ms preparando) e sete após o recuo (5–40 s após S, 6,9 FPS de mediana, 5.496 draws/quadro e 111,5 ms preparando). Esses valores são medianas de intervalos de telemetria. [Log original](logs/shaders-720p-20261127T115501Z.log)

## Hipóteses descartadas e próxima ação

O controle Vice-Tay melhorou com o shader 5dc3b25986622949 ativo, portanto o skip não foi adotado. Os números de filas ainda abertas, de menu e de imagens cinzas não qualificam as metas. No teste brasileiro foi preservado um cache exclusivo; o aquecimento externo selecionou 1.850 pipelines, um sem PSO host e zero quedas de workers em 262 s. A repetição BR usa cópia desse cache, save inicial e as mesmas flags. [Aquecimento](bench/supervisao-20261127/br-warm-used.log) · [Andamento e micro-tarefa](../Vice-Tay/NEXT.md)

O diff inicial do Vice-Tay está preservado no worktree Vice-Tay-cela-20261127-124242, commit local f666ee6. [Patch](patches/vice-local-20261127-124242.patch)

## Retomada após a troca de conta

A segunda rodada BR (16:52:12 UTC) mostrou o rosto e o uniforme na janela com manchas de cor. O vídeo termina no mesmo enquadramento, depois de 2.149 quadros. A última linha do host registrou 1.415 pipelines pendentes. A repetição seguinte (17:04:33 UTC), no mesmo estado inicial, terminou na cinemática com 0x8007000E. O supervisor gravou oito Enter e zero pulsos de movimento. [Rosto na B1](cela-supervisao-runs/br-20261127T165212Z-229875cf/amostras-visuais/cela-junto-a-janela-rosto-uniforme-f001608.png) · [Último quadro da repetição](cela-supervisao-runs/br-20261127T170433Z-3769fb25/cinematica-1388.png)

Na rodada de 17:09:31 UTC, o único parâmetro de jogo alterado foi VICTORY_PIPELINE_WORKERS=2. O vídeo passou pela janela e pelo interior com Lucia, incluindo rosto e pescoço no interior. A cena avançou até o corredor com nove Enter e nenhum S/A/D publicado pelo runner. O último intervalo ainda registrou 1.459 pipelines pendentes. A causa da melhora visual permanece aberta. [Janela](cela-supervisao-runs/br-20261127T170931Z-f4f7e8ed/janela.png) · [Interior](cela-supervisao-runs/br-20261127T170931Z-f4f7e8ed/interior-sem-input.png) · [Sequência](cela-supervisao-runs/br-20261127T170931Z-f4f7e8ed/revisao-temporal.jpg)

## Controle e qualidade de imagem

Na BR das 17:16 UTC, Lucia aparece com rosto e pescoço, e a roupa e o papel perto do beliche têm menos contraste do que na referência de 16:26. Há mais espalhamento de luz alaranjada na janela e manchas de borda dura na parede do interior. A rodada terminou por solicitação do coordenador com 1.375 pipelines pendentes no último intervalo. O upscaler das duas rodadas é o do próprio jogo no perfil Series S (`VICTORY_UPSCALER=6`). As duas rodaram sem DLSS e sem geração de quadros. [Prancha](cela-supervisao-runs/br-20261127T171653Z-c8be5807/revisao-visual/prancha-janela-interior.png) · [Perfil](cela-supervisao-runs/br-20261127T171653Z-c8be5807/profile.json)

A variante `96c7109` acrescenta o DualShock 4 por USB ao GameInput. Passaram sete testes do leitor e do mapeamento. Durante o smoke test, o runtime abriu uma interface USB Sony 054C:09CC. O teste físico posterior ocorreu sem essa interface no Windows. A resposta a comandos do controle no jogo segue pendente. O smoke test foi encerrado no menu pelo coordenador, com última fila de 2.658 e sem amostra de caminhada. [Patch](patches/0001-L-DualShock-4-USB-no-GameInput-do-VI-BR-PORT.patch) · [Log do leitor](cela-supervisao-runs/br-20261127T173143Z-811df3e5/game-error.log#L5616) · [Validação física](controller/br-ds4-validacao-fisica.log)

O pré-aquecimento novo usa o comando `warm --runtime-library` no commit local `fbd0f92`, compilado em release. Das 4.106 receitas, 3.244 carregaram da biblioteca, 847 foram compiladas e 15 falharam. A biblioteca final mede 455.457.382 bytes e já foi carregada no reteste BR-DS4 com o save inicial, dois workers e o perfil gráfico de referência. [Patch](patches/br-warm-host-library.patch) · [Resumo](bench/supervisao-20261127/br-warm-host-library.stdout.log) · [Próxima micro-tarefa](../Vice-Tay/NEXT.md)

## Gargalo no reteste com fila zero

O DualShock 4 USB passou no teste físico do leitor. O usuário confirmou a resposta do controle no jogo. [Teste físico](controller/br-ds4-validacao-usb-150139.log)

Na cela, às 18:04:09 UTC, o host registrou 5.013,9 ms por quadro no intervalo, com fila de pipelines zerada. Foram 4.670,6 ms preparando e 14,9 ms de espera pela GPU. O runtime estimou 7% de atividade da placa e 4.660,9 ms sem comandos enfileirados enquanto a thread de submissão trabalhava. Em outra passagem, o Windows chegou a 382 MiB de RAM física disponível e 140.719 páginas por segundo trazidas do disco. A VRAM do adaptador chegou a cerca de 7,5 GiB de 8 GiB durante a caminhada parcial. Os dados mostram que os travamentos mais longos ocorreram na preparação de comandos do host, sob pressão de memória e I/O. [Submissões do host](cela-supervisao-runs/br-20261127T180016Z-319b7be1/game-error.log) · [RAM e discos](cela-supervisao-runs/br-20261127T180545Z-37b7f012/diagnostico.host.csv) · [Uso da RTX](cela-supervisao-runs/br-20261127T180545Z-37b7f012/diagnostico.gpu.csv)

O trecho das 18:10:05–18:10:15 UTC na caminhada parcial registrou mediana de 15,1 FPS e p95 de 16,9 FPS em três intervalos a fila zero, 66,0 ms por quadro, 5.405 draws por quadro e 51,3 ms preparando. A fila reabriu em parte da rodada, e a caminhada não atingiu cinco minutos. Na referência histórica 2D72C6, o p95 dos intervalos foi 9,8 FPS na janela parada e 7,4 FPS no curto trecho após recuar. [Caminhada parcial](cela-supervisao-runs/br-20261127T180545Z-37b7f012/revisao-visual/percurso.png) · [Referência histórica](bench/supervisao-20261127/referencia-2d72c6-fila-zero.json)

Os perfis com grade de 256 KiB e 1 MiB falharam com `0x80000003` no menu, no RVA `0x4dcbc9d`. O D: desconectou durante a primeira tentativa de 1 MiB e o mesmo breakpoint apareceu no reteste após o volume voltar. O ensaio seguinte trocou o DirectStorage de Handles para leitura direta. [256 KiB](cela-supervisao-runs/br-20261127T181108Z-b9b12d78/run-status.json) · [1 MiB](cela-supervisao-runs/br-20261127T181720Z-8f24dd89/run-status.json) · [Perfil de leitura direta](cela-supervisao-runs/br-20261127T181916Z-027abacd/profile.json)

A leitura direta e o controle original sem o coletor adicional também falharam com o mesmo breakpoint, após 21,83 s e 20,37 s. O controle ainda tinha cerca de 17,2 GiB de margem de commit no último intervalo. O Windows voltou a ler o executável do jogo no D: e seu SHA-256 coincide com o prefixo registrado na auditoria. A causa específica do breakpoint segue em aberto. [Leitura direta](cela-supervisao-runs/br-20261127T181916Z-027abacd/run-status.json) · [Controle](cela-supervisao-runs/br-20261127T182108Z-ba1853de/run-status.json) · [Memória](cela-supervisao-runs/br-20261127T182108Z-ba1853de/memory.csv)

## Atribuição de memória e teste 1080p

A build diagnóstica release 96c7109 mede o commit total, o mapa virtual, os recursos vivos e o uso DXGI local e não local. Ela registrou as seguintes categorias no menu, na última amostra antes do breakpoint. Os contadores não formam uma partição aditiva dos 7.176 MiB privados. A captura na cela ainda é necessária para atribuir o pico de 22,5 GiB. [Log](cela-supervisao-runs/br-20261127T182808Z-c8e49722/game-error.log#L3376)

| Contador no menu | MiB |
| --- | ---: |
| Commit privado total do processo | 7.176 |
| Alocações Rust acompanhadas pelo alocador diagnóstico | 700 |
| Cópias da memória do título em buffers host | 186 |
| Views distintas acompanhadas pela tabela de descritores | 3 |
| Biblioteca D3D12 mapeada de arquivo | 434 |
| Texturas host vivas, tamanho dos recursos | 489 |
| Uso DXGI de memória não local | 513 |

O ensaio com 128 pares D3D12 vazios na mesma RTX mediu mais 99,27 MiB privados e 34,00 MiB não locais. No runtime, os 831 objetos de lista conviviam com um crescimento de 3.636 MiB observado entre entradas e saídas de criação. As chamadas ocorrem enquanto outras threads alocam, então essa variação não distingue memória das listas de outros alocadores. [Código do microteste](scripts/medir-listas-d3d12.cpp) · [Resultados](bench/supervisao-20261127/br-listas-d3d12.csv)

Os 3.072 MiB iniciais constituem uma margem da política de admissão de texturas. Na medição de menu havia 0 MiB de render targets vivos nesse ponto. `VICTORY_MEMORY_CARD_MB` limita a cópia de memória acessada por endereço na placa. `VICTORY_WAIT_RESIDENT` sincroniza o mapeamento de memória nova antes que listas anteriores a vejam em seus descritores. O código associa suprimir a espera a falhas de residência. [Margem](C:/Games/VIctory-testes/20261127-124242/BR-DS4/crates/victory-gpu/src/resource.rs#L1815) · [Memória por endereço](C:/Games/VIctory-testes/20261127-124242/BR-DS4/crates/victory-gpu/src/shadow.rs#L5336) · [Residência](C:/Games/VIctory-testes/20261127-124242/BR-DS4/crates/victory-gpu/src/host.rs#L206)

A variante diagnóstica `ca9d352` com `VICTORY_PRESENT_OUTPUT=1920x1080` criou a superfície D3D12 de **1920×1080** no menu. A criação acrescentou **17 MiB** de VRAM local, contra **64 MiB** no menu em 4K. A composição mantém os planos e o tamanho das texturas do título. A variante repetiu o breakpoint antes da cela. O ganho observado de 47 MiB vale para a criação da superfície, e a repercussão em memória compartilhada e FPS na cela segue pendente. [Patch](patches/0001-Permite-fixar-a-dimens-o-da-superf-cie-D3D12-do-BR.patch) · [4K](cela-supervisao-runs/br-20261127T182808Z-c8e49722/game-error.log#L228) · [1080p](cela-supervisao-runs/br-20261127T183231Z-147bb026/game-error.log#L219)

O jogo foi fechado. A próxima micro-tarefa é identificar o disparo do breakpoint antes de abrir uma nova rodada de desempenho. [NEXT.md](../Vice-Tay/NEXT.md)

## Retomada com áudio ativo e medição na cela

O teste externo de XAudio2 passou após o usuário ativar os fones. O reteste 1080p chegou à cela sem reproduzir o breakpoint. A fila de pipelines reabriu durante a caminhada e os intervalos curtos de FPS são apenas descritivos. [Janela](cela-supervisao-runs/br-20261127T184922Z-1ce24c78/janela.png) · [Interior](cela-supervisao-runs/br-20261127T184922Z-1ce24c78/interior.png) · [Status](cela-supervisao-runs/br-20261127T184922Z-1ce24c78/run-status.json)

Às 18:52:10–11 UTC, o contador registrou 22.780 MiB privados. O mapa enumerou 22.565 MiB em seis categorias privadas, com 215 MiB de diferença entre as medições consecutivas. [Contador](cela-supervisao-runs/br-20261127T184922Z-1ce24c78/game-error.log#L22890) · [Mapa virtual](cela-supervisao-runs/br-20261127T184922Z-1ce24c78/game-error.log#L23019)

| Classe do mapa virtual | MiB |
| --- | ---: |
| Heaps privados nas faixas de endereços do título | 3.140 |
| Segmentos do heap do processo | 1.744 |
| Regiões de 4 MiB, incluindo janelas | 2.202 |
| Regiões write-combined | 8.696 |
| Outras regiões privadas grandes | 6.544 |
| Outras regiões privadas pequenas | 239 |

Os contadores de recursos registraram 3.979 MiB em cópias de memória do título, 3.168 MiB deles em janelas, 1.024 MiB de scratch e 61 MiB de views acompanhadas. Na mesma amostra, o DXGI reportou 6.391 MiB locais e 6.498 MiB não locais. As visões mapeadas do título, o pool de páginas e a biblioteca mapeada de 434 MiB foram medidos à parte da classificação privada. Os contadores de recursos e de residência se sobrepõem a endereços do mapa. A propriedade detalhada dos 6.544 MiB de regiões grandes permanece sem atribuição. [Recursos](cela-supervisao-runs/br-20261127T184922Z-1ce24c78/game-error.log#L22884)

O teto de scratch de 128 MiB derrubou a reserva mediana de 834 para 128 MiB. O commit permaneceu em 22.908 e 22.923 MiB. O volume acumulado de uploads nas amostras passou de 2.816 para 29.514 MiB, com mais churn e sem estabilidade suficiente para adotar o teto. [Comparação](bench/supervisao-20261127/comparacao-scratch-1080-20261127.json)

Na comparação curta entre as superfícies, as medianas de VRAM local foram 6.573 MiB em 4K e 6.463 MiB em 1080p. O uso DXGI não local variou de 6.222 para 6.565 MiB. As duas sessões tiveram recompilação em parte da caminhada e carga de trabalho diferente. O efeito comprovado da troca de superfície é a redução de 47 MiB na criação da swap chain. A economia de memória não local na cela segue sem demonstração. [Comparação](bench/supervisao-20261127/comparacao-superficie-20261127.json)

## VIctory-NVIDIA v2026.11.27.3 · referência Series S

O reinício automático do pré-carregamento voltou em Series X com DLSS Quality. A rodada válida foi relançada em Series S, superfície de 1920×1080, com `--dlss off --no-framegen-ready --fg-type dlss --set VICTORY_MFG_UNLOCKER=0`. O binário da release corresponde ao SHA-256 `818F7F3CC10D2AF0310995B8A144C58929755EB3B9700EE51F75A33BA5A4FE90`. As rodadas usam cópias de cache e save no C:. [Lançamento](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a-series-s-off/launch.json)

O recorte de 15,4 s no interior, em três intervalos com fila zero, registrou 14,6 FPS renderizados de mediana e p95 de 17,12 FPS. Foram 4.545 draws/quadro e 41,3 ms de preparação do host na mediana. Houve 294 draws sem pipeline por quadro na mediana. A personagem avançou para o corredor antes da caminhada cronometrada. Nenhuma meta sustentada foi validada. [Métricas](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a-series-s-off/assessment.json) · [Janela](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a-series-s-off/janela.png) · [Interior](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a-series-s-off/interior.png)

No mesmo recorte, as medianas foram 18,55 GiB de bytes privados, 6,30 GiB de GPU local, 5,01 GiB de GPU não local, 5,01 GiB de margem de commit, 8.553 páginas/s trazidas e 21,5 MB/s de leitura no C:. No carregamento, os picos chegaram a 20,16 GB privados, 153.676 páginas/s e 563,3 MB/s de leitura no C:. O Windows reportou de 1.623 a 4.861 MiB de ocupação do pagefile no C: durante a rodada. A leitura do volume e os contadores de paginação incluem atividade de todo o sistema. [Coleta](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a-series-s-off/diagnostico.host.csv) · [Pagefile](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a-series-s-off/pagefile.csv)

O usuário viu boa qualidade geral e apontou um defeito no rosto e necessidade de maior estabilidade. No recorte da cela, a política de texturas reportou cerca de 1.746–1.753 MB retidos para targets e novas texturas em espera. O código da release contém `VICTORY_CARD_ROOM_FOR_TARGETS_MB`. O ensaio isolado em 1536 MB vai verificar o efeito local sobre a fila de texturas e o rosto. As causas discutidas nos PRs #33 e #58 continuam hipóteses para o defeito observado neste PC. [Linha do orçamento](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a-series-s-off/game-error.log#L19517) · [Política de reserva](https://github.com/trustno1-coder/VIctory-NVIDIA/blob/v2026.11.27.3/crates/victory-gpu/src/resource.rs#L1836-L1926) · [Perfil de 8 GB](https://github.com/trustno1-coder/VIctory-NVIDIA/pull/196) · [PR #33](https://github.com/trustno1-coder/VIctory-NVIDIA/pull/33) · [PR #58](https://github.com/trustno1-coder/VIctory-NVIDIA/pull/58)

### Auditorias de memória

A leitura das listas identificou que `Recording::drop` devolve objetos ao pool `BACKS` sem teto, enquanto `IDLE` tem limites próprios. O contador do BR de aproximadamente 6 GB mede variações de commit do processo inteiro enquanto as listas eram criadas. A próxima medição de código deve separar as listas em gravação, em voo e nos pools antes de testar um teto, além de contar preludes vivos. [Código da release](https://github.com/trustno1-coder/VIctory-NVIDIA/blob/v2026.11.27.3/crates/victory-gpu/src/list/thin.rs#L265-L299) · [Origem do commit em listas D3D12](t3-thread://v2/79221cad-83d0-4e59-bafa-e13870f77ee2/thread:delegated-task:command%3Amcp%3A880e2b2f-29ec-4426-a33d-9d5dc4975ac4%3Adelegate-task%3Aa83b89de-48dc-4ab1-bbde-50c8c9801d95)

A leitura das cópias identificou referências de descritores e listas que mantêm janelas do título vivas no host. Pedidos de root views sem comprimento podem criar janelas de 4 MiB. Reduzir essas janelas requer manter o alcance dos endereços lidos pelos shaders, com verificação de sobreposição entre janelas e inspeção visual. O caminho de constantes com `OpenExistingHeapFromAddress1` analisado se restringe ao heap de endereços abaixo de 4 GiB. Os contadores de recursos e de memória não local se sobrepõem ao commit do processo. [Pressão de residência e cópias do host](t3-thread://v2/79221cad-83d0-4e59-bafa-e13870f77ee2/thread:delegated-task:command%3Amcp%3A880e2b2f-29ec-4426-a33d-9d5dc4975ac4%3Adelegate-task%3Aa2353e80-4978-48eb-87fe-7c5736aa5fcd)

### Segunda passagem presencial

O VIctory-NVIDIA permaneceu aberto de 19:39:37,944 a 19:44:37,944 UTC durante a sessão livre em Series S. A passagem começou na janela da cela e continuou fora dela. Em 140 amostras, houve 20,05 GB privados de mediana, 6,20 GiB de GPU local, 5,02 GiB não local e 4.251 MiB de ocupação mediana do pagefile no C:. Dez dos 58 intervalos ainda tinham pipelines em compilação. O runtime também reproduziu a reserva de cerca de 1.749 MB, com novas texturas esperando depois de zerar a fila de pipelines. [Métricas A2](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a2-series-s-off/manual-five-minutes.json) · [Janela](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a2-series-s-off/janela.png) · [Interior](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a2-series-s-off/interior.png)

Assim que terminar a sessão presencial, repetir Series S com o mesmo cache inicial, o mesmo save e apenas `VICTORY_CARD_ROOM_FOR_TARGETS_MB=1536`. O lançador do ensaio confere a exclusividade do processo e cria cópias independentes. [Lançador](scripts/start-nvidia-series-s.ps1) · [Próxima micro-tarefa](../Vice-Tay/NEXT.md)

### Reserva de render targets em 1.536 MB

O usuário relatou congelamento ao mudar a rodada A2 para tela cheia e fechou a janela com Alt+F4. A gravação entrega 7.427 quadros decodificados. O processo sem janela ainda emitia telemetria e foi encerrado antes do relançamento. O log não estabeleceu a causa do congelamento. [Desfecho A2](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a2-series-s-off/closure.json) · [Vídeo A2](bench/supervisao-20261127/nvidia-series-s-20261127-162024/a2-series-s-off/game.mp4)

A variante 1.536 MB liberou a reserva na janela da cela. Em três amostras do interior com compilação zerada, a mediana foi 176 MB retidos e 9.419 texturas aguardando. No controle A2, nas três amostras selecionadas, as medianas foram 1.745 MB e 13.436 texturas. A pressão de texturas atingiu novamente o limite em parte da variante. [Log da liberação](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/game-error.log#L17155) · [Amostras de ambos](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/assessment.json)

A variante registrou 16,0 FPS renderizados de mediana e p95 de 16,36 em 15,44 s no interior, com três intervalos completos e fila zero. Foram 45,1 ms preparando, 4.437 draws/quadro, 20,57 GB privados, 6,51 GiB locais e 5,34 GiB não locais na mediana. As duas sessões presenciais seguiram percursos e câmeras diferentes. O efeito em FPS sustentado, a correção do rosto e os ensaios DLSS/FG continuam pendentes. [Métricas](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/assessment.json) · [Janela](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/janela.png) · [Interior](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/interior.png)

A sessão em janela também completou cinco minutos de gravação a partir da captura da cela. O pico foi 22,82 GB privados e 6,71 GiB de GPU não local. A sessão presencial segue aberta. A passagem foi por várias cenas e a fila reabriu em parte do trecho. [Coleta de cinco minutos](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/manual-five-minutes.json) · [Próximo teste](../Vice-Tay/NEXT.md)

O reinício do T3 interrompeu a sessão 1.536 MB por volta de 20:21:21 UTC. Os CSVs, 869 JPEGs e as duas capturas da cela foram preservados. O MP4 ficou sem índice. O ensaio seguinte, com pool desligado, foi aberto e encerrado pelo usuário antes da medição. A continuação está em pausa a pedido do usuário. [Log preservado](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/play.log) · [Próxima micro-tarefa](../Vice-Tay/NEXT.md)

### Encerramento da sessão presencial

A sessão de 1.536 MB durou cerca de 29 minutos desde o lançamento até o último log. O Windows registrou bugcheck `0x0000007E` com exceção `0xC0000005` e boot subsequente às 17:21:34 BRT. A última coleta registrou 22,82 GB privados, 428 MiB de RAM disponível, 5,68 GiB de memória GPU não local e 7.483 de 8.151 MiB usados no adaptador. O pagefile estava com 4.597 MiB em uso, e o Windows reportava pico de 6.883 MiB. A relação causal entre o bugcheck, a pressão de memória e o crescimento dos descritores segue indeterminada. [Evento](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/system-restart.json) · [Host](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/diagnostico.host.csv) · [GPU](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/diagnostico.gpu.csv)

O progresso foi preservado em backup no C:, com nove arquivos idênticos à origem por SHA-256. A retomada aguarda o usuário. A prioridade é melhorar desempenho e fluidez sem teto de FPS, corrigir o rosto e testar DLSS e geração de quadros de forma separada. [Backup](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/save-backup.json) · [Próxima micro-tarefa](../Vice-Tay/NEXT.md)

### Preparação da release .5

A release oficial `v2026.11.27.5` foi baixada para um diretório independente no C:. O SHA-256 coincide com o publicado para `f3534e6`. Nenhum teste da nova versão foi iniciado enquanto a sessão permanece em pausa. O usuário confirmou o rosto funcionando e relatou problemas gráficos pontuais. As capturas preservadas incluem uma cena com áreas muito claras no piso e personagens e outra com manchas saturadas junto a uma van. A origem desses efeitos ainda precisa ser reproduzida. [Release](https://github.com/trustno1-coder/VIctory-NVIDIA/releases/tag/v2026.11.27.5) · [Rosto](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/amostras-visuais/amostra-008800.jpg) · [Van](bench/supervisao-20261127/nvidia-series-s-20261127-162024/targets1536-series-s-off/amostras-visuais/amostra-007680.jpg)

### v2026.11.27.5 oficial, DLSS Quality e FG 2×

A release oficial foi testada em janela a 1920×1080 com Series S, sem teto de FPS, reserva 1.536 MB, pool desligado, BAR 1.024 MB, ordem de placed views e limite de texturas de 82%. O patch do limitador interno esteve ativo. O reinício automático de aquecimento caiu em Series X e desativou FG, e o perfil correto foi relançado manualmente. [Perfil efetivo](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/live.json)

Em 30,95 s na cela, com seis intervalos completos e fila de pipelines zerada, a mediana foi **18,65 FPS renderizados** (p95 19,58) e **37,05 FPS apresentados** pelo Streamline (p95 39,61). Foram 34,75 ms de preparo, 5.384,5 draws/quadro, 19,50 GB privados, 5,96 GiB de GPU local e 4,74 GiB de GPU não local na mediana. O Streamline relatou 1.040 quadros a partir de 520 presents com FG ativo, todos com status 0x0 e sem falhas de avaliação DLSS nos intervalos do recorte. [Amostras e percentis](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/assessment.json)

As capturas mostram escurecimento e regiões ausentes no rosto. Em um ponto da cela, o orçamento de texturas marcou 6.182 MB frente à linha de 5.714 MB e reteve novos uploads. A origem exata das falhas e o impacto de reduzir níveis de textura precisam de teste controlado. O autosave das 17:10 foi preparado como seed para a próxima rodada jogável, com os nove arquivos verificados contra o backup e sem uso nesta rodada da cela. [Janela](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/janela.png) · [Interior](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/interior.png) · [Seed da missão](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/mission-save-seed.json)

A .5 também permaneceu aberta em cinco minutos de observação, entre a cela e cenas seguintes. O status de FG foi 0x0 durante o trecho, e sete dos 57 intervalos voltaram a ter pipelines pendentes. Pico de 21,56 GB privados, 6,09 GiB de GPU local e 6,27 GiB de GPU não local. A cena saiu da cela, e a janela presencial ficou aberta. [Coleta de cinco minutos](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/five-minutes.json) · [Próxima micro-tarefa](../Vice-Tay/NEXT.md)

### Encerramento da sessão .5

A execução do perfil correto continuou por cerca de 21 minutos, até 18:03:34 BRT. O Windows registrou um segundo bugcheck, `0x0000001A / 0x4477`, e reiniciou. A documentação da Microsoft associa o parâmetro a uma escrita inválida de driver no espaço de endereços do processo System. O evento não identifica o driver. O último intervalo do jogo registrou 16,5 FPS renderizados e fila de pipelines zerada em uma cena posterior à cela. A coleta contínua de memória e GPU tinha chegado ao prazo às 17:57, e seus valores não descrevem o instante da queda. [Evento](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/system-restart.json) · [Log do jogo](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/game-error.log#L58737) · [Documentação Microsoft](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x1a--memory-management)

A gravação em MP4 fragmentado sobreviveu ao reinício e decodificou 10.160 quadros em 21 min 10 s. O progresso gravado às 17:55 foi salvo separadamente e verificado por SHA-256. O autosave das 17:10 continua preparado para a comparação de missão. [Vídeo recuperado](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/game.mp4) · [Backup 17:55](bench/supervisao-20261127/nvidia-5-dlss-fg2-20261127-173427/save-backup.json)

### Candidata customizada 42cd689

A build local parte da release .5 e combina os oito patches iniciais com #318, #59 e #295. O #87 conflitou em texture.rs após #59. O patch opcional 2eade68 conflitou em quatro arquivos. A compilação release com target-cpu=native e LTO fat terminou em 3 min 04 s. Passaram 28 testes direcionados, com um ignorado. O fallback de oito patches foi copiado e verificado por SHA-256. [Build](bench/supervisao-20261127/nvidia-5-custom-20261127/build-extra-status.json) · [Testes](bench/supervisao-20261127/nvidia-5-custom-20261127/test-extra-status.json) · [Fallback](bench/supervisao-20261127/nvidia-5-custom-20261127/fallback.json)

A build abriu o save de 17:55 no barco da missão Just Like Paradise, com DLSS Performance e FG 2×. Na observação de 78,83 s, houve 8 de 15 amostras acima da linha de admissão de texturas, 5.468 MB de VRAM no log e 17,84 GB privados na mediana. O FG registrou status 0x0 e o DLSS não registrou falha. A janela de 47,09 s com fila zerada registrou medianas de 14,0 FPS renderizados e 26,52 apresentados, p95 de 16,16 e 28,12, e 34,3 ms de preparo. O jogo ficou aberto e livre para o usuário. A grama não foi validada em um trecho comparável em movimento. [Lançamento](bench/supervisao-20261127/nvidia-5-custom-20261127/mission-fg2-performance/launch.json) · [Métricas](bench/supervisao-20261127/nvidia-5-custom-20261127/mission-fg2-performance/assessment.json) · [Captura](bench/supervisao-20261127/nvidia-5-custom-20261127/mission-fg2-performance/missao-barco.png)

A candidata 42cd689 encerrou por crash do jogo após 49 min 47 s de execução. O Windows não reiniciou. A gravação tem 49 min 43 s e 23.865 quadros decodificados. O último relatório de texturas excedeu o limite de admissão, e a causa da falha permanece aberta. Os nove arquivos do perfil foram preservados. O payload principal do autosave continua idêntico ao de 17:55. [Desfecho](bench/supervisao-20261127/nvidia-5-custom-20261127/mission-fg2-performance/closure.json) · [Save](bench/supervisao-20261127/nvidia-5-custom-20261127/mission-fg2-performance/save-backup.json)

### Checkpoint local de Wave32 e pacing

O commit `a5f464e` corrige a recusa de tradução do compute de transmissão volumétrica `6871d6e4b3ac9a10`. A RTX criou o pipeline a partir do DXIL validado, em execução offline. Passaram 12 testes de Wave64/Wave32, 22 testes de GPU e o check com diagnostics. O jogo permaneceu fechado durante esta etapa. A v2 instalada continua com o SHA-256 registrado. A relação do passe com o artefato do pântano, o ganho de FPS e a estabilidade em sessão longa aguardam validação em jogo. [Relatório local](bench/supervisao-20261127/nvidia-5-custom-v2-20261127/checkpoint-local/RELATORIO-local.md)

### Referência local v2026.11.28.01

A referência customizada `f0b9876` foi instalada ao lado da v2 e entregue aberta no autosave das 17:55, em Series S, DLSS Balanced e FG sem preparação. Na primeira amostra de jogo com fila zerada, a mediana foi de 19,0 FPS renderizados e a mediana das médias de `Present()` foi 0,405 ms. O compute volumétrico corrigido criou pipeline em jogo. A pressão de admissão de texturas e os artefatos da água ainda apareceram. [Relatório da sessão](bench/supervisao-20261127/nvidia-20261128-01/RELATORIO.md)
