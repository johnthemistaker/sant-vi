# Validação local de shaders e pacing

O worktree `teste-nvidia-pacing-vram-local` avançou de `b5cb122` para `a5f464e`. Os commits de admissão de texturas e instrumentação continuam na branch. O jogo permaneceu fechado. O teste de pipeline criou um PSO D3D12 na RTX 5060 Ti e encerrou antes de qualquer dispatch. O contêiner local extraído do cache ficou fora do repositório.

## Compute de transmissão volumétrica

A v2 ligou o compute `6871d6e4b3ac9a10` no frame 11999 (22:42:14 UTC) e registrou a recusa de tradução às 22:42:32. O livro de pipelines associa o contêiner de 30.804 bytes ao compute `5d494e16e8eaa906f2ff0dfd6a4e9be5`, entrada 53006 (índice de base zero). O contêiner contém o símbolo `CS_TransmissionVolumetrics_bd25dcd5_Wrapped`. O perfil da v2 não o inclui na lista de exclusões. O log atribui o descarte à tradução Wave32. [Proveniência](shader-provenance.txt) · [Inventário](shader-info.txt) · [Log da v2](C:/Games/VIctory-NVIDIA/2026.11.27.5/custom-profiles/mission-v2-fg2-balanced/victory/logs/victory-nvidia-play-20261127-223857-21032.log#L17961)

A versão anterior e a .5 oficial também têm o contêiner no livro de shaders, mas seus logs disponíveis não mostram um primeiro bind desse hash. Já os dois shaders de iluminação em tiles de água, `5dc3b25986622949` e `6f225b641c5b0708`, têm binds na v1 e na .5. O compute corrigido é outro passe. O Fog Cap roda após `CS_AccumulateLocalLightInscatteringVolume`. O NaN Scrub atua nas saídas de cor dos pixel shaders. Os três mecanismos ficam distintos no código e nenhuma captura estabelece qual deles explica as manchas no pântano. [Contraste dos perfis](shader-profile-contrast.txt)

As tentativas sem alargamento ficaram em Wave64 ou falharam em reduções e leituras de lane sob divergência. O shader usa LDS dentro de uma região divergente e lê lanes da wave. Com alargamento, 15 ramos alcançam as sincronizações necessárias entre as duas metades. A alteração acrescenta o digest DXBC `c40bd953096e8825ce6450b553f1235c` à seleção existente para computes de um grupo de 64 threads. O DXIL tem o mesmo hash curto `6fcb55bcaf70cb2e` que o controle com alargamento explícito. [Recusa inicial](wave32-baseline.log) · [Controle explícito](wave32-wide.log) · [Build corrigida](wave32-candidate.log) · [Override desligado](wave32-override-off.log)

Para repetir no worktree, use o contêiner local `6871d6e4b3ac9a10.cdxil` deste diretório.

```powershell
$shader = 'D:\ReC\Vice-Tay-data\bench\supervisao-20261127\nvidia-5-custom-v2-20261127\checkpoint-local\6871d6e4b3ac9a10.cdxil'
cargo build --locked -p victory
$env:VICTORY_HOST_MAX_WAVE = '32'
$env:VICTORY_WAVE_WHY = '1'
$env:VICTORY_NAN_SCRUB = '0'
$env:VICTORY_BVH_MISS = '1'
$env:VICTORY_EARLY_DEPTH = '1'
$env:VICTORY_VIEW_LIMIT = '1000000'
$env:VICTORY_WAVE_WIDE = $null
& .\target\debug\victory.exe translate --list --validate --pipelines --jobs 1 $shader
```

Aqui `$shader` é o caminho do contêiner. Em `a5f464e`, o resultado esperado é 1 compute emitido, 1 validado e 1 pipeline criado. No checkpoint `b5cb122` com as mesmas opções, a emissão falha. Com `VICTORY_WAVE_WIDE=0` na build nova, o mesmo contêiner volta a ser recusado.

## Pacing e memória

O log da v2 contém duas amostras de 14,0 FPS e 71,4 ms com fila zerada. Às 22:43:12 foram 1.416 draws por quadro e 74 presents com FG inativo. Às 22:43:22 foram 1.458 draws por quadro e 73 presents com FG ativo. A desativação efetiva nesse recorte não equivale a um lançamento com suporte a FG desligado, nem é um A/B. Na amostra observacional da missão das 22:44:07 às 22:44:53, a mediana foi 13,9 FPS renderizados (p95 de 14,0), 3.662 draws por quadro e 38,35 ms de preparo. Com FG efetivo, a mediana das médias por intervalo do `Present()` foi 19,45 ms. A VRAM local mediana foi 5.608 MiB, com folga DXGI de 1.227 MiB. A admissão de texturas excedeu a própria linha em todas as oito amostras. [Amostras](../mission-v2-fg2-balanced/assessment-live.json) · [Log da v2](C:/Games/VIctory-NVIDIA/2026.11.27.5/custom-profiles/mission-v2-fg2-balanced/victory/logs/victory-nvidia-play-20261127-223857-21032.log#L20185)

Os testes locais confirmam o isolamento dos agregados por estado do FG e das janelas de medição, e a regra que evita exigir outro bloco de 64 MiB com pooling desativado. As esperas da fila e do relógio do título vêm de outras threads e podem se sobrepor ao `Present()`. O tempo gasto em cada etapa da execução real ainda precisa ser registrado com `VICTORY_PRESENT_TIMING=1`. [Testes do checkpoint](checkpoint-tests.log) · [Testes de GPU após a correção](candidate-gpu-tests.log) · [Testes de Wave64/Wave32](wave64-tests.log) · [Check com diagnostics](diagnostics-check.log)

Quando houver uma rodada autorizada em jogo, comparar `b5cb122` e `a5f464e` no mesmo trecho do pântano, com as mesmas opções e caches separados por tradução. Confirmar a execução do compute com a fila zerada, salvar imagens sob as mesmas condições e correlacionar o artefato com a saída do passe. A comparação de pacing tem como ponto de partida uma rodada com a instrumentação ligada e amostras separadas por FG, foco e menu.
