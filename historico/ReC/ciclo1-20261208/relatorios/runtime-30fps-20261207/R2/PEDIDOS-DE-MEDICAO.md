# R2 — Pedidos de medição

## Cenário e janelas

- Pelo harness do plano, usar a instância de teste com uma cópia do save 70% por braço, 1920×1080, render 1280×720, DLSS Qualidade, FG off, DXR do título ativo e `texture_detail=full`. Fixar versão do driver, preset do DLSS, arquivo ini, zoom/câmera, pool de streaming, flags comuns de R1/P5 e SHA do executável. Registrar os valores efetivos no log. Preservar o manifesto pessoal do João como previsto em `PLANO.md`.
- Por braço, usar `r3-carregar-parado.txt` e `r6-andar-cidade.txt` com `-AndarSegundos 0` para que o stick do roteiro comande o movimento. No r3, usar 165–225 s se o save estiver carregado, a posição conferir e houver 60 s estáveis. No r6, medir a janela após os primeiros três segundos do stick e até a soltura (178–215 s na versão atual). Para aceitar a meta de stutter, acrescentar um braço com o mesmo começo de r6 e 60 s contínuos de caminhada após a transição, estendendo o stick em uma cópia do roteiro. O r6 atual só oferece 40 s de movimento (175–215 s). Confirmar chegada ao mesmo percurso ou usar marcos equivalentes quando FPS e simulação mudarem o instante de chegada.
- Aquecer cache e cena antes de registrar. Para cada A/B, usar o mesmo executável, fazer A–B–A e repetir o par quando o ganho estiver dentro da variação entre controles. Incluir trechos isolados para perfil e trechos de aceitação sem `CARD_TIMES`, Tracy, dumps ou série rápida de prints. Se um braço trocar o exe ou a identidade do manifesto, fazer o aquecimento por braço. Observar misses, builds e drops de pipeline. [Harness de braços](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/lote-andar.ps1:6) · [Roteiro r6](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r6-andar-cidade.txt:9)

## Fila de braços

Para os braços 0–5, usar o binário do HEAD `a999145` e a mesma base de flags R1. Na primeira rodada de referência, deixar as opções de R1 em seus valores de controle. Repetir vencedores em cima da configuração R1 mais rápida que já passou visualmente. `LARP_RT_CARD_DETAIL` e `LARP_RT_SKIP_POSTBUILD_UAV` começam ausentes.

| Braço | Alteração sobre as flags comuns | Comparação e evidência |
| --- | --- | --- |
| 0 · oito | `LARP_SUBRENDER_WORKERS=8` | Controle. Em perfil, verificar a mensagem de 8 e compute 0 ms. |
| 1 · cinco | `LARP_SUBRENDER_WORKERS=5` | Comparar com 0. Confirmar a fila compute por listas/fences e duração, pois a configuração de 5 apenas deixa o switch nativo intacto. |
| 2 · cinco, uma fila | `LARP_SUBRENDER_WORKERS=5;LARP_ONE_QUEUE=1` | Comparar 1/2 com cinco workers nos dois. Medir o efeito da fila extra e o efeito das novas esperas em relação à mesma divisão de gravação. A mensagem `host queues: one` identifica o controle serializado. |
| 3 · fedheap | `LARP_SUBRENDER_WORKERS=8;LARP_FEDHEAP_DIRECT=1` | Comparar com 0. Verificar ativação real em GPU_UPLOAD, bytes, cópias/quadro, waits e leitura de heap. Repetir com cinco workers somente se 1 ganhar. |
| 4 · DXR perfil | `LARP_SUBRENDER_WORKERS=8;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1` | Medir BLAS/TLAS build/refit, rehydrate, decodes, cópia de posições, compactação/clone e postbuild. Registrar a linha `DXR detail` e a taxa de marcas perdidas. |
| 5 · DXR UAV | Braço 4 + `LARP_RT_SKIP_POSTBUILD_UAV=1` | Comparar 4/5 com a mesma instrumentação e depois repetir A/B sem `CARD_TIMES`/`RT_CARD_DETAIL`. Comparar tamanho e recusa de compactação, total combinado na gráfica, VRAM, DXR/visuais e estabilidade. |
| 6 · SMEM | Binário R2 com `703a343` reaplicado no topo, `LARP_VEC_SMEM` ausente em A e `LARP_VEC_SMEM=1` em B | Aquecer ambos. Medir `915ed81e…` primeiro, depois as famílias `19acd330…` e `2af15279…`. Executar no mesmo binário e selecionar por flag. Comparar também com o R2 sem 703a343 para identificar drift no caminho OFF. |

Na passada de perfil dos braços 0–3 e 6, usar `LARP_CARD_TIMES=1` de ambos os lados. A timeline GPU deve confirmar o que migrou, duração das filas DIRECT 0/1, overlap real, tempo em waits de fila e custo da copy queue com o profiler do host (GPUView/ETW, PIX ou Nsight conforme disponível). Registrar os mesmos shaders e número de dispatches/draws dos dois lados. Redução de tempo na gráfica com aumento equivalente em compute exige inspeção do caminho crítico. Os waits do `framewaits` e `heapfeed` ajudam a conferir se a CPU antecipou as submissões. O resumo por hash não mede custo de estágio, então nas principais listas capturar por PSO também. Para DXR, usar `LARP_RT_CARD_DETAIL` junto com os contadores de operações e recusas de `rt::report` em log de diagnóstico. Zonas `DXR: after…` são residuais ou incluem sincronização e operações auxiliares. `cardzones` fornece as durações de passe com ray query; para traçado puro usar métricas do driver e não desligar DXR nos braços de paridade. [Roteamento de filas](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R2/wt/crates/larp-gpu/src/queues.rs:82) · [Contadores DXR](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R2/wt/crates/larp-gpu/src/rt.rs:4894)

### Captura de shaders

Fazer esta passada fora do A/B cronometrado com o build diagnóstico. Além dos blobs do cache já recuperados na investigação, coletar os DXIL efetivos que chegaram ao pipeline e confirmar o uso no log. No `rodar-agua.ps1`, passar `-Ambiente` com `LARP_SHADER_SAVE` apontando para a pasta do braço e `LARP_SHADER_SAVE_ONLY` com a lista abaixo, junto das flags efetivas do controle. O `lote-andar.ps1` usa vírgulas para separar braços. Use a chamada direta de `rodar-agua.ps1` na instância preparada para esta passada para preservar o valor da variável.

```text
915ed81ea580a276,6d7fe7745ab9c6d8,0a2ea81ca59d6510,19acd330dacc8f32,29f7805ffefc2e63,fd08d25a8c755b78,18bbb989c875c8fb,2af15279e972b948,89a622617919c92a,6539386abadf88c7,ffd9788ba9fec033,b0f711280e298008
```

`.cdxil` contém o programa GFX10 do título. `.dxil` é a tradução padrão; `.replacement.dxil` e `.quad.dxil` registram variantes quando o caminho correspondente é feito. Reportar o hash/PSO, fonte da variante, offsets das cargas, máscara e alinhamento comparados ON/OFF, SASS, stalls e VREG/ocupação quando acessíveis. Validar cargas contíguas em limites de descritor, desalinhamento de 4 B e limites de página antes de ampliar o escopo de `VEC_SMEM`. [Dump filtrado](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R2/wt/crates/larp-gpu/src/pipeline.rs:141) · [Entrada direta do harness](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/rodar-agua.ps1:10)

### Aprovação de resultado

- Comparar prints sem overlay no mesmo ponto de rota e convergência temporal. Observar água, transparências, partículas, reflexos, oclusão e sombras em sequência, incluindo esquinas e movimento. Repetir isoladamente se o jogo perder foco ou o save, preset ou rota divergirem. Conferir números de draws, pipeline drops, iluminação/RT e recusas DXR em paralelo. Reprovar braço com regressão visual ou de conteúdo mesmo se os tempos caírem.
- Para o aceite, coletar frações de tempo por quadro real com FG off. Mediana de FPS ≥30 e p10 ≥27 no r3 e no r6, p99 de frametime ≤50 ms e zero quadros acima de 100 ms em 60 s contínuos de caminhada após o aquecimento. A mediana e percentis por quadro devem vir da série de frames. Os percentis por janela de cinco segundos e os números agregados do harness servem para diagnóstico. Registrar contagem exata de quadros acima de 100 ms, orçamento/uso mínimo de VRAM e revisão em partida pelo João.
- Em seguida, repetir em 1440p Q com FG off e FG 3×, mesmo save e presets, para isolar o delta de FG. Conservar o resultado de 1080p como critério de adoção.

