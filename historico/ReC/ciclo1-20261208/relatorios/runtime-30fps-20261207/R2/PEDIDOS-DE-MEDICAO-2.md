# R2d — Pedidos de medição 2

Use o save 70%, 2560×1440 com DLSS Qualidade, render de referência ~1707×960 (largura efetiva conforme o alinhamento), hardware RT e FG off. Fixe o `settings.ini` registrado pelo diagnóstico r10, driver e posição. A resolução passa a 1440p via override e o FG fica desligado na medição principal. Em cada braço o budget `0` mantém o default do runtime, como no diagnóstico. Comece com `bin-r2d` aquecido e faça A/B no mesmo executável. As duas flags novas ficam fora de `blob_env`. A troca do executável muda a identidade do manifesto. Registre SHA-256 efetivo do exe e do ini, log de ativação do heap direto, configuração e perdas de foco antes de comparar. [Configuração de referência](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261208-022223-gpu-diag-diag/resultado.json:4)

## Diagnóstico com CARD_TIMES dos dois lados

Execute A–B–A e A–C–A. Comece pelo r10. No r9, confirme as mesmas tendências durante a caminhada com pontos de rota comparáveis.

```powershell
$diag = @(
    'a1|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1',
    'b-copy|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=1;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1',
    'a2|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1',
    'c-setup|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=1;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1',
    'a3|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1'
)
```

- **B / COPY.** Compare `early owned batches` e staged MB, MB enviados por classe, listas e sinais da COPY, número de waits ainda pendentes, ms atribuídos a `behind a wait for the copy queue` e ms sem submissão. Confira `uploads into texture objects` como atribuição complementar. Um wait pode terminar antes mesmo com número similar de waits. Um ganho nessa categoria pode ser consumido por CPU, cópias extras ou espera em outro lugar.
- **C / setup.** Compare `graphics submission groups per frame` e `compute submission groups per frame`, com `ExecuteCommandLists`, listas e `setup boundaries removed`. Compare `lists of one submission`, `list start`, marcas perdidas e custo de readback dos timestamps. Se não houver limites removidos na janela, a flag não ataca o custo observado naquele cenário.
- Nos dois, confira zonas por shader e DXR, draws/dispatches, pipeline drops, utilização e VRAM. Os contadores de grupos excluem os envios auxiliares separados da gráfica, como uploads em objetos de textura e o relay. Os contadores COPY cobrem as listas da fila COPY.

## Release sem CARD_TIMES e sem RT_CARD_DETAIL

Execute a mesma sequência nos dois roteiros. Repita pares se o delta couber na variação dos controles A. Só combine os dois cortes se cada um passar isoladamente.

```powershell
$release = @(
    'a1|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=0;LARP_RT_CARD_DETAIL=0',
    'b-copy|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=1;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=0;LARP_RT_CARD_DETAIL=0',
    'a2|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=0;LARP_RT_CARD_DETAIL=0',
    'c-setup|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=1;LARP_CARD_TIMES=0;LARP_RT_CARD_DETAIL=0',
    'a3|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=0;LARP_RT_CARD_DETAIL=0'
)
```

## Execução pelo coordenador

Após definir os arrays acima, execute cada chamada com a fila disponível. O r10 dura 340 s e a janela é 235–335 s. O r9 também roda por 340 s e a janela de caminhada é 235–320 s, após o stick entrar em 230 s. `-AndarSegundos 0` deixa ambos os sticks sob controle dos roteiros. Registre percentis da série por quadro aceito (FG off) dentro da janela e confirme marcos, câmera e rota. Para a meta, compare FPS mediano e p10 (≥30 e ≥27), latência p99 (≤50 ms), número de frames acima de 100 ms na caminhada e `ms preparando`. Faça a comparação visual em passada à parte nos mesmos marcos, em especial água, partículas, transparências, reflexos, sombras e estabilidade em movimento. Reprove regressão de imagem, conteúdo ou estabilidade.

```powershell
$raiz = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua'
$harness = Join-Path $raiz 'ferramentas\lote-andar.ps1'
$ini = Join-Path $raiz 'medicoes\agua-20261208-022223-gpu-diag-diag\settings-usado.ini'
foreach ($cenario in @('r10-parado-camera-fixa', 'r9-andar-camera-fixa')) {
    $roteiro = Join-Path $raiz "roteiros\$cenario.txt"
    & $harness -Bracos $diag -SettingsIni $ini -Roteiro $roteiro -Segundos 340 -AndarSegundos 0 -Prefixo "r2d-diag-$cenario"
    & $harness -Bracos $release -SettingsIni $ini -Roteiro $roteiro -Segundos 340 -AndarSegundos 0 -Prefixo "r2d-release-$cenario"
}
```

## Controle exploratório de async em cinco workers

Em r10, se precisar estimar o benefício de uma fila extra antes de investir no tracking de oito, teste A–B–A com cinco workers nos dois lados. O modo `LARP_ONE_QUEUE` existente pode exigir aquecimento por configuração. Confira migração de compute, waits, tempo de gravação e sobreposição na timeline. Repita sem instrumentação para atribuir efeito a FPS.

```powershell
$async5 = @(
    'async5-a1|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=5;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1;LARP_ONE_QUEUE=1',
    'async5-b|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=5;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1;LARP_ONE_QUEUE=0',
    'async5-a2|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=5;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=1;LARP_RT_CARD_DETAIL=1;LARP_ONE_QUEUE=1'
)
```

## Conferência em FG 3×

Depois do A/B principal, use estes braços para conferir os cortes aprovados. Use `$fg3` no lugar de `$release` na chamada do harness e troque o prefixo para `r2d-fg3-$cenario`. Preserve os roteiros, as janelas e os demais parâmetros. Compare cada vencedor com `fg3-a` e repita o controle se a rota divergir. Registre separadamente quadros reais e apresentados com FG, além da paridade em movimento. O critério de 30 FPS reais usa os braços FG off.

```powershell
$fg3 = @(
    'fg3-a|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=3x;LARP_FRAME_GENERATOR=dlss;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=0;LARP_RT_CARD_DETAIL=0',
    'fg3-copy|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=3x;LARP_FRAME_GENERATOR=dlss;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=1;LARP_BATCH_SETUP_LISTS=0;LARP_CARD_TIMES=0;LARP_RT_CARD_DETAIL=0',
    'fg3-setup|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-r2d\larp.exe|0|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=3x;LARP_FRAME_GENERATOR=dlss;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_EARLY_OWNED_COPY=0;LARP_BATCH_SETUP_LISTS=1;LARP_CARD_TIMES=0;LARP_RT_CARD_DETAIL=0'
)
```
