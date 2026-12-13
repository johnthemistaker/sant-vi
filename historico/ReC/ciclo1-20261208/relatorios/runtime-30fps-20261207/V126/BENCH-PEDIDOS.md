# V126 · Pedidos de medição com PIX

## 1. Captura inicial

Usar Windows nativo e uma instalação PIX compatível com a máquina de captura/replay. Conferir que o log de inicialização mostra `WinPixGpuCapturer.dll` carregada antes do device. Preferir o mesmo adaptador, driver, perfil Series e save 70% da rodada de referência.

| Ajuste | Valor inicial |
| --- | --- |
| Executável | [bin-v126bench/larp.exe](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126bench/larp.exe) (`c4858b8`, release) |
| Captura | `LARP_PIX=1`, `LARP_PIX_MARKERS=1`, `LARP_BENCH_PIX=<caminho absoluto novo>.wpix`, `LARP_BENCH_PIX_FRAMES=1` |
| Cena | `LARP_RESOLUTION=2560x1440`, DLSS Qualidade, `LARP_FRAME_GENERATION=off`, DXR ligado nas opções da instância |
| Instrumentação | `LARP_GPU_TIMING=0`, `LARP_CARD_TIMES=0`. Deixe desligados `LARP_CAPTURE` e `LARP_RECORD` nesta captura. |
| Roteiro principal | [r10-parado-camera-fixa.txt](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r10-parado-camera-fixa.txt), janela 235–335 s. Solicitar em torno de **255 s** desde o início do processo, entre os toques de câmera de 250 e 260 s, após confirmar que a cena carregou. |
| Roteiro complementar | [r9-andar-camera-fixa.txt](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r9-andar-camera-fixa.txt), janela 235–320 s. Solicitar em torno de **255 s** com o deslocamento já em andamento. Usar outra saída `.wpix`. |

O harness reinicializa as variáveis `LARP_*`. Passe as opções por `-Ambiente`, use `-SemCaptura` e selecione `-Exe` e `-Roteiro` explicitamente. Mantenha `-Instancia`, `-Modelo`, `-Settings` e `-SeriesX` conforme o braço de referência. Use tempo suficiente para o PIX gravar a saída. Uma sessão pode ficar mais lenta durante a captura. [rodar-agua2.ps1](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/rodar-agua2.ps1)

Exemplo para o Perfil Series X e o modelo padrão de 70%, com pasta de saída existente e exclusiva da rodada. Acrescente `-Modelo` e `-Settings` da rodada de referência quando ela os tiver especificado.

```powershell
$wpix = 'C:\ReC-relatorios\_work\runtime-30fps-20261207\V126\pix-r10-a\frame.wpix'
$ambiente = @{
    LARP_PIX = '1'
    LARP_PIX_MARKERS = '1'
    LARP_BENCH_PIX = $wpix
    LARP_BENCH_PIX_FRAMES = '1'
    LARP_RESOLUTION = '2560x1440'
    LARP_FRAME_GENERATION = 'off'
    LARP_GPU_TIMING = '0'
    LARP_CARD_TIMES = '0'
}
$root = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua'
$instancia = 'C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste'
$exe = Join-Path $instancia 'bin-v126bench\larp.exe'
$roteiro = Join-Path $root 'roteiros\r10-parado-camera-fixa.txt'
& (Join-Path $root 'ferramentas\rodar-agua2.ps1') -Rotulo 'pix-r10-a' `
    -Instancia $instancia -Exe $exe -Roteiro $roteiro -Ambiente $ambiente `
    -SemCaptura -SeriesX -Segundos 360
```

No ponto desejado, em outro terminal, criar somente o arquivo da solicitação. Ajustar `$wpix` ao mesmo caminho passado ao harness.

```powershell
$wpix = 'C:\ReC-relatorios\_work\runtime-30fps-20261207\V126\pix-r10-a\frame.wpix'
New-Item -ItemType File -Path "$wpix.request"
```

O hook verifica o pedido a cada quatro presents nativos e registra `PIX bench: queued for the next qualifying DXGI Present`. Essa linha é a aceitação do pedido, com o número de frame do título como referência. Confirmar que o `.wpix` terminou de ser gravado antes de fechar a sessão pela fila. O arquivo de pedido fica disponível para diagnóstico. Use um destino e pedido novos em cada execução. Para sequência curta, teste `LARP_BENCH_PIX_FRAMES=2` depois do caso de um frame.

## 2. Primeiro teste A/A

1. Com o jogo fechado e a fila livre, abrir o `.wpix` no PIX no mesmo adaptador e driver. Fazer playback, conferir alvo final e ausência de erros de validação. Identificar fila, intervalo de eventos, PSO e dimensões do passe. Um passe isolado em uma fila é o primeiro caso de aceitação.
2. No painel Events, usar **Collect Timing Data**. Repetir a coleta do mesmo intervalo em 3 aquecimentos descartados e 20 coletas independentes. Reabrir/reiniciar a análise se o botão não ficar disponível para nova coleta. Os replays internos que o PIX agrega em uma coleta contam como uma única amostra no relatório.
3. Registrar tempos do mesmo evento/região em GPU, o método escolhido (TOP→EOP ou EOP→EOP), GPU clocks, temperatura, duração da coleta e ordem dos braços. Para grupo contíguo de uma fila, medir o intervalo da região. Evitar somar durações de trabalho sobreposto.
4. Publicar mediana, p10/p90 e `1,4826 × MAD / mediana` por braço. Usar até 1% de dispersão robusta no A/A como meta e conferir a diferença entre medianas de dois lotes A/A. Se houver deriva comparável ao ganho alegado, repetir com ordem intercalada e tratar o ganho como inconclusivo. Meta de tempo em segundos vale para a coleta após carregar o replay.

Para automatizar as coletas mais tarde, o PIX expõe `IPixGpuCaptureAnalysis::CollectTiming` e `IPixGpuCaptureTiming::GetEventData`. O teste inicial usa a interface de PIX. [Coleta e análise de GPU](https://learn.microsoft.com/en-us/windows/pix/gpu-captures/collect-timing-data)

## 3. A/B de tradutor, barreiras e passes

- **Mesmo quadro.** Começar com a mesma captura e preservar sua sequência e seus recursos. Em uma exportação C++ que reproduza a captura A, alterar um passe, shader compatível ou barreira por vez. Conferir saída, draw/dispatch, formatos, PSO, root signature e slots. Guardar a captura original e usar ordem A/B/B/A para reduzir deriva térmica.
- **DXIL da pilha local.** A captura guarda o DXIL efetivo. Obter os binários de ambas as variantes por hash com `LARP_SHADER_SAVE` e `LARP_SHADER_SAVE_ONLY` em ensaios próprios, ou por tradução offline do mesmo container com `--list` e `LARP_EMIT_DUMP`, desde que a variante emitida e os bindings correspondam ao draw capturado. Quad-mask, shader replacement ou assinatura incompatível inviabilizam a troca simples. Fazer uma mudança de modo por vez. `LARP_HOST_NVIDIA=1` vale para a CLI offline de `v126tr`.
- **A/B vivo complementar.** Para capturar o `v126tr` pelos mesmos gatilhos, o código de captura precisa estar nesse ramo também. A alternativa imediata é usar o botão/atalho de captura PIX no `v126tr` carregado com `LARP_PIX=1`. Duas capturas devem ter enquadramento, draws/dispatches e passe correspondentes. Comparar essa dupla como recapturas, com estado de cena sujeito a variação.
- **Barreiras e filas.** Se o patch mexe na ordem das listas, COPY ou compute concorrente, confirmar com Timing Capture durante execução, ou uma rodada à parte com `LARP_CARD_TIMES=1` e a mesma rota. Um ganho do replay serializado sozinho não demonstra ganho de frame no jogo.

Se PIX recusar ou travar durante replay DXR/sparse, guardar o erro e o caminho da captura. Uma rodada separada com `LARP_RT_WHOLE=1` pode investigar a sensibilidade a buffers reservados; medir as duas variantes com a mesma escolha nessa rodada. O caso anotado no código ocorreu em Nsight sob Proton, com causa em aberto. [sparse.rs](/C:/ReC-relatorios/_work/runtime-30fps-20261207/V126/wt-bench/crates/larp-gpu/src/sparse.rs:212)

Estado da validação e limitações. [BENCH.md](/C:/ReC-relatorios/_work/runtime-30fps-20261207/V126/BENCH.md)
