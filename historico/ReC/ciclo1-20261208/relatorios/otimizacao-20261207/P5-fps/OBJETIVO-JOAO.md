# Objetivo da P5 nas palavras do João (07/12/2026, ~18:50)

Este texto foi enviado ao delegado por steer e vale sobre o `00-BRIEFING.md` onde houver divergência. As regras operacionais do briefing continuam valendo.

> Objetivo: encontrar e implementar otimizações de alto impacto no `larp v1.2.4` para aproximar o jogo de 30 FPS reais na cidade densa, sem perda de qualidade visual.
>
> Base medida (RTX 5060 Ti 8 GB, Windows, perfil Series S, save 70%):
> - 1080p DLSS Qualidade, FG off: ~22–23 FPS reais (~45 ms/quadro), GPU em ~74%, ~8 ms preparando submissões.
> - 1440p DLSS Qualidade, FG 3x: ~20–22 FPS reais, GPU em 97–100%, VRAM no limite.
> - Streaming em 2374 MB (auto): 42–72M recusas/min, texturas borradas, ~600–900 MB livres de VRAM.
> - Streaming em 3200 MB: 6–12M recusas/min, texturas nítidas, mas só ~77 MB livres de VRAM, spill para RAM e travadas de 1,4–2,6 s.
>
> Já coberto (evite duplicar, salvo se achar gargalo maior no mesmo subsistema):
> - Upstream na v1.2.4: residência WDDM, root constants, copy fence, detile, mimalloc, redução de locks em I/O/DirectStorage e alterações do tradutor.
> - Frente P3 (em teste): divisão de categorias de streaming, blocos de heap de 32 MiB, heaps separados para tiles.
> - Frente P4 (em andamento): mapeamento dos pools de VRAM (1,2 GB não atribuído, cópias de memória, alias pool).
>
> Restrições:
> - Nenhuma degradação visual ou semântica: proibido mexer em resolução, RT, LOD, distância de visão, qualidade de texturas/água/iluminação ou omitir draws.
> - Ignore micro-otimizações triviais: foque apenas no que tem potencial real de cortar milissegundos por quadro ou centenas de MB de VRAM/banda.
> - Separe fato verificado no código de hipótese/estimativa; não assuma ganho antes da medição.
>
> Entrega:
> - Análise direta no código da `v1.2.4` (arquivo, função e custo mecânico por quadro) das oportunidades mais relevantes que você encontrar.
> - Patches isolados sobre a `v1.2.4`, cada um atrás de uma chave liga/desliga (variável de ambiente ou flag) para A/B e rollback simples, indicando risco de regressão/paridade.
> - Se faltar dado de runtime (ex.: captura Tracy ou contadores) para decidir sem chute, diga exatamente o que precisa ser medido ou inclua a instrumentação mínima.

**Conciliação do coordenador**, também enviada ao delegado:
1. O escopo inclui VRAM e banda quando o ganho for de centenas de MB. A P4 já terminou, e o 1,2 GB "não nomeado" continua aberto.
2. A base é `local/otim-v124`, com patches isolados que também apliquem sobre a tag pura.
3. Ordem: análise, depois patches, depois pedidos de medição.
