# Runtime 30 FPS ("Sant-VI" é o nome interno; a base é o larp v1.2.4 em que já estamos)

## Pedido do João (07/12/2026, ~19:30)
> "Quero que você transforme o Sant-VI em um runtime muito mais rápido. Precisamos conseguir jogar confortavelmente em cidade densa, com pelo menos 30 FPS reais e sem stuttering perceptível, mantendo 1080p e ray tracing por hardware. Seja ambicioso. Não se limite à arquitetura atual nem às otimizações que já investigamos. Se encontrar uma abordagem radicalmente melhor, explore-a. Desenvolva os meios necessários para testar e verificar seu próprio trabalho. Continue iterando enquanto houver oportunidades relevantes de melhoria. Quero resultados perceptíveis no jogo, não apenas números melhores em testes isolados."
>
> "Sant-VI é o nome interno nosso, mas continue nessa versão que você está agora."

## Critérios de aceite
- **Cidade densa** (save "70%", rua cheia), 1080p, DLSS Qualidade (render 1280×720), DXR do título ligado (ray tracing por hardware), `texture_detail=full`, sem perda de qualidade.
- **≥ 30 FPS reais** (quadros do jogo, sem FG). Mediana ≥ 30 e p10 ≥ 27 com a câmera parada **e** andando.
- **Sem stutter perceptível:** nenhum quadro > 100 ms em 60 s de caminhada (depois do aquecimento); p99 ≤ 50 ms.
- **Prova no jogo:** uma partida do João confirma que ficou perceptivelmente melhor, não só o benchmark.
- **Paridade de imagem:** prints na mesma cena; nada de resolução, RT, LOD ou draws a menos.

## Linha de base (v1.2.4 oficial, 07/12)
- 1080p DLSS Q, FG off, cidade parada: **22,1–22,8 FPS**, GPU ~74%, "preparing" 8,0 ms, 8,2–8,6 mil draws/quadro. **Limite de CPU.**
- 1440p Q FG 3x: 21,8–22,1 FPS, GPU 97–100%; FG off: 24,9; FG 2x: 24,1.
- Pool de streaming sempre cheio (2374 MB, 42–72 M recusas/min); 3200 MB melhora a imagem mas esgota a VRAM.
- Travadas: com o cache quente não há falta de pipeline. Há picos de 1,4–2,6 s em pressão de VRAM e piscadas periódicas de sombra (~5 s).

## Meios de teste (o que construí)
- **Harness:** `C:\Users\joaop\Projetos\CNF-v1.2.3-agua\ferramentas\`.
  - `lote-andar.ps1`: braços `rot|inst|exe|budget|K=V;K=V`, prints e série.
  - `rodar-agua.ps1`: o motor de uma rodada.
  - `build-larp.ps1`: build pela fila.
  - Medidores:
    - `medir-streaming.py`: FPS, p99, maior quadro, VRAM, recusas;
    - `medir-andar.py`: janela de movimento;
    - `medir-piscadas.py`: detector de piscadas de sombra.
- **Cenas:**
  - parada: `r3-carregar-parado.txt`;
  - **andando sem o João**: `r6-andar-cidade.txt`, stick para a frente por 40 s a partir de 175 s.
- **Instância:** `C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste`, com cache quente compartilhado, `data-run` a partir de `data-modelo-70pct` e exes em `bin-*`.
  - **O manifesto quente do João fica guardado e é restaurado antes de ele jogar.**
- **Profilers:**
  - CPU: Tracy 0.14.1 (`C:\Users\joaop\Projetos\ferramentas-perf\tracy-0.14.1\bin`), com build `--profile tracy --features tracy`.
  - GPU: `LARP_CARD_TIMES=1` (tempo de GPU por passe).
  - VRAM: `LARP_VRAM_DETAIL=1` (P4) e `LARP_P5_DIAG=1` (P5).

## Frentes
1. **CPU, caminho crítico** (é o limite em 1080p). Usar o Tracy para descobrir qual thread fecha os ~45 ms: o título, as recording threads (8), a submissão ("preparing" 8 ms), os workers ou as esperas. Depois atacar o maior bloco. Candidatos radicais:
   - **Pipeline de tradução desacoplado:** o título grava, e o larp traduz e submete em threads próprias, um quadro atrás, sem bloquear o título.
   - **Cache de estado de draw entre quadros:** reaproveitar descritores e root signatures de draws idênticos.
   - **Coerência de memória mais barata:** os 39–45 ms de "asks" de memória somados nos workers (P2). Usar GPU_UPLOAD/ReBAR direto para memória que a CPU escreve, em vez de write-watch e cópias.
   - **Escalonamento** para 6 núcleos/12 threads: menos oversubscription (recording threads 8 → 5–7, workers ociosos), afinidade e prioridade.
2. **GPU** (vira o limite depois da CPU: 74% de 45 ms ≈ 33 ms). Usar `CARD_TIMES` para os passes mais caros.
   - Async compute de volta (`LARP_SUBRENDER_WORKERS=5`).
   - Shaders traduzidos mais eficientes (`LARP_VEC_SMEM`, P5 0006).
   - Custo do DXR (builds e refits de BLAS/TLAS).
3. **Stutter e memória:**
   - pool de streaming maior com folga real (`KEPT_MIPS_MB=0`, 333 MB livres presos nos heaps de textura);
   - picos de 1,4–2,6 s;
   - piscada de sombra periódica (PR #2586, `NVIDIA_SHADOW_REPLACE`);
   - processos periódicos de 5 s.

## Processo
Medir → hipótese → patch atrás de `LARP_*` desligada → A/B na mesma cena (parado e andando) → adotar o que ganha sem regressão → integrar na branch candidata **`local/runtime-30`** (a partir de `local/otim-v124`) → partida do João. Repetir.

Delegados só com dados (perfil Tracy/CARD_TIMES em mãos). Um por conta. Codex business com fast mode; Antigravity com no máximo 1 instância.

## Estado
Ver `ESTADO.md` nesta pasta, atualizado a cada marco.
