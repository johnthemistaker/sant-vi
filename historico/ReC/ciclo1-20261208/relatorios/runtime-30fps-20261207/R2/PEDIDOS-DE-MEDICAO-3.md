# R2 Fase 3 — Pedidos de medição

Prioridade em **1440p DLSS Qualidade, hardware RT e FG off**. O candidato contém sondas. O braço de oito é a referência de gravação expandida com async desligado. Os dois braços de cinco conservam o switch nativo. Alternar apenas `LARP_ONE_QUEUE` em cinco mede o roteamento para uma segunda DIRECT sem trocar o número de gravadores. Use os mesmos `settings.ini`, save, percurso, budget de 2374 MB, driver e exe.

## Braços para diagnóstico e release

```powershell
$diag = @(
    'ctl8-a|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=8;LARP_ONE_QUEUE=0;LARP_ASYNC8_VERIFY=1;LARP_CARD_TIMES=1',
    'native5-one-a|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=5;LARP_ONE_QUEUE=1;LARP_ASYNC8_VERIFY=1;LARP_CARD_TIMES=1',
    'native5-dual|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=5;LARP_ONE_QUEUE=0;LARP_ASYNC8_VERIFY=1;LARP_CARD_TIMES=1',
    'native5-one-b|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=5;LARP_ONE_QUEUE=1;LARP_ASYNC8_VERIFY=1;LARP_CARD_TIMES=1',
    'ctl8-b|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=8;LARP_ONE_QUEUE=0;LARP_ASYNC8_VERIFY=1;LARP_CARD_TIMES=1'
)

$release = @(
    'ctl8-a|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=8;LARP_ONE_QUEUE=0;LARP_ASYNC8_VERIFY=0;LARP_CARD_TIMES=0',
    'native5-one-a|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=5;LARP_ONE_QUEUE=1;LARP_ASYNC8_VERIFY=0;LARP_CARD_TIMES=0',
    'native5-dual|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=5;LARP_ONE_QUEUE=0;LARP_ASYNC8_VERIFY=0;LARP_CARD_TIMES=0',
    'native5-one-b|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=5;LARP_ONE_QUEUE=1;LARP_ASYNC8_VERIFY=0;LARP_CARD_TIMES=0',
    'ctl8-b|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste|C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\bin-v126async\larp.exe|2374|LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6;LARP_ASYNC_SUBMIT=0;LARP_ASYNC8=0;LARP_SUBRENDER_WORKERS=8;LARP_ONE_QUEUE=0;LARP_ASYNC8_VERIFY=0;LARP_CARD_TIMES=0'
)
```

## Harness v2

Aquecer os três braços distintos de cada modo (o repetido reutiliza o mesmo manifesto). A chave externa do armazém do harness separa `LARP_ASYNC8_VERIFY`, embora o manifesto interno do runtime o ignore. Por isso aqueça diagnóstico e release antes das respectivas medições. Verifique `manifesto_quente=true`, SHA do exe, o hash do ini e o fechamento limpo em `resultado.json`.

```powershell
$raiz = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua'
$lote = Join-Path $raiz 'ferramentas\lote-andar2.ps1'
$ini = Join-Path $raiz 'medicoes\agua-20261208-022223-gpu-diag-diag\settings-usado.ini'
$r10 = Join-Path $raiz 'roteiros\r10-parado-camera-fixa.txt'
$r9 = Join-Path $raiz 'roteiros\r9-andar-camera-fixa.txt'
& $lote -Bracos $diag[0..2] -SettingsIni $ini -Roteiro $r10 -Aquecimento -Segundos 240 -AndarSegundos 0 -Prefixo 'async8-aquece-diag'
& $lote -Bracos $release[0..2] -SettingsIni $ini -Roteiro $r10 -Aquecimento -Segundos 240 -AndarSegundos 0 -Prefixo 'async8-aquece-release'
foreach ($roteiro in @($r10, $r9)) {
    $nome = [IO.Path]::GetFileNameWithoutExtension($roteiro)
    & $lote -Bracos $diag -SettingsIni $ini -Roteiro $roteiro -ExigirManifestoQuente -Segundos 340 -AndarSegundos 0 -Prefixo "async8-diag-$nome"
    & $lote -Bracos $release -SettingsIni $ini -Roteiro $roteiro -ExigirManifestoQuente -Segundos 340 -AndarSegundos 0 -Prefixo "async8-release-$nome"
}
```

- **Janelas.** Use 235–335 s no r10 e 235–320 s no r9. Confirme percurso, câmera, FPS reais, p10, p99, hitches acima de 100 ms, draws/dispatches, texturas, ray tracing e pressão de VRAM. Use os braços sem `CARD_TIMES` e sem probes para atribuir deltas a FPS.
- **Viabilidade.** Em `native5-dual`, exija trabalho na compute host e compare os passes que migraram, a sobreposição e as esperas com `native5-one`. Cruze a primeira aparição dos IDs de handoff com as alocações/liberações e o intervalo entre os eventos. Se a segunda fila não mostrar trabalho, confirme que o switch do título vale 1, que houve alocações compute e que comandos de tipo 2 chegaram ao host. Se houver migração mas sem melhora em release, separe custo CPU de gravar com cinco e contenção entre filas antes de investir no redesenho.
- **Fences.** O agregado `tracked resource hazards without a covering title wait` contabiliza casos que o host já ordena. Os avisos `no announced signal`, `no host wait or completed fence` e `slot outside` pedem investigação. Para aceitação de um futuro 8+async, confirme também ausência de DRED, paridade visual nos dois roteiros e a timeline de sinais/esperas nos recursos identificados.
