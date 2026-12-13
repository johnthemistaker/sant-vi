# Estado: runtime 30 FPS

**07/12 19:35.** Plano escrito (`PLANO.md`).
- **Na fila** (`C:\ReC-relatorios\_work\otimizacao-20261207\fila-noite.ps1`, reiniciada na etapa 2):
  - aquecimento da sombra;
  - lote de sombras (oficial / PR #2586 / `NVIDIA_SHADOW_REPLACE=0` / sb3200, com série e detector de piscadas);
  - lotes da P5 (1440p e 1080p FG off: diag, `KEEP_DRAWN=0`, `WORKERS=5`, flags v1.2.4, patches 0002–0005).
- **Próximo:**
  1. build Tracy (`--profile tracy --features tracy`) de `local/otim-p5` d0f53c3;
  2. captura de 20 s na cidade em 1080p Q FG off, parado;
  3. exportar as zonas com `tracy-csvexport`.
- Tracy 0.14.1 baixado e conferido em `C:\Users\joaop\Projetos\ferramentas-perf\tracy-0.14.1`.

**19:45**
- Delegada a **R1** (arquitetura radical de CPU) na thread da P5 (Antigravity neon high, mesmo contexto). Briefing em `R1-BRIEFING.md`, saída em `R1\`, branch `local/runtime-r1`.
- `fila-tracy.ps1` solta (pid 5480): espera a `fila-noite`, depois:
  - build Tracy;
  - captura parada e andando (r6);
  - pool de streaming em 1080p FG off (auto/3200/3600) andando;
  - exporta os CSVs.
- Harness: `-Tracy 'início,s'` e `-Serie 'i,f'` no `rodar-agua`/`lote-andar`; `build-larp -Perfil tracy -Features tracy`.
- **R2 (GPU):** lançar quando houver `CARD_TIMES` dos lotes da P5 (`diag1080`/`diag1440`).
- **Orientação do João:** livre para delegar; a cota do coordenador é a mais importante. Delegar análise e código; o coordenador só orquestra e mede.

**~19:58**
- **R1 entregue** (Antigravity): `local/runtime-r1` dc95acd. Ver `R1\DESENHO.md` e `R1\RESUMO.txt`. Achados:
  - heapfeed com lock global FEED ~5.900×/quadro (4,16 ms) e 4.938 CopyBufferRegion/quadro (91% da copy_queue);
  - `Host::submit` (8 ms) síncrono;
  - `State::memo` com 9,7% de acerto.
- Patches, todos desligados por padrão:
  - `LARP_FEDHEAP_DIRECT`: FedHeap em GPU_UPLOAD/ReBAR;
  - `LARP_ASYNC_SUBMIT`: thread `larp-submit`;
  - `LARP_FAST_BIND_CACHE`;
  - zonas Tracy.
- Montei `local/runtime-r1q` = d0f53c3 (P5 0001–0005, cache quente) + R1 0001–0004 (a82f062), worktree `wt-r1q`.
- `fila-tracy.ps1` reiniciada (pid 3472):
  - espera a `fila-noite`;
  - build tracy (r1q);
  - build r1q;
  - captura Tracy parado e andando;
  - R1 A/B parado e andando (ctl/fedheap/async/bind);
  - sb1080;
  - CSVs.
- **Sombras:** o detector automático não pegou a piscada no enquadramento parado (ver `sombras-20261207\NOTA.md`). O próximo passo é teste humano.

**20:15: linha de base no alvo** (v1.2.4 + P5 d0f53c3, knobs off, settings do João, **1080p Q FG off**, parado, cidade)
- **24,9–25,0 FPS**, p99 80 ms, maior quadro em jogo 128 ms. A travada de ~1,4 s é a entrada no mundo; o medidor agora pula os primeiros 20 s.
- 1440p Q FG 3x: 21,3 FPS.
- **`LARP_CARD_TIMES` em 1080p** (`p5-diag1080`):
  - a fila gráfica soma 28,3 ms/quadro, dos quais **18,1 ms são intervalos**;
  - **14,6 ms com a "submission not yet sent"**: a GPU fica ociosa esperando a CPU enviar;
  - 2,5 ms enviada e não iniciada; 2,1 ms atrás da copy queue.
- **Título:** **10,1 ms/quadro dentro de `ExecuteCommandLists`** (o larp submetendo). Isso confirma o alvo da R1 `LARP_ASYNC_SUBMIT`.
- **R2 (GPU)** delegada (Codex js8 sol high, priority): `R2-BRIEFING.md`, saída em `R2\`, branch `local/runtime-r2` a partir de `local/runtime-r1q`.

**20:30: R2 entregue** (`R2\RESUMO.txt`)
- Em 1080p Q FG off, a **GPU marca 30,46 ms de trabalho por quadro** (mais 10,6 ms de intervalos). O teto de GPU é ~32,8 FPS: há folga, mas pouca.
- 1080p: DLSS 1,45 ms, builds DXR 0,43 ms, espera de cópia 1,73 ms.
- 1440p FG 3x: 43,4 ms marcados (FG 4,17, DLSS 2,52).
- Prioridade de GPU em 1080p:
  1. heapfeed / espera de cópia (R1 `FEDHEAP_DIRECT`);
  2. async compute com 5 workers (testar 2 filas e `LARP_ONE_QUEUE=1`);
  3. `VEC_SMEM` no `915ed81e…`;
  4. UAV do postbuild do DXR.
- Branch `local/runtime-r2` a999145 = r1q + 4 patches opt-in (`R2\PEDIDOS-DE-MEDICAO.md`).

**21:35: resultados** (exe `bin-r1q` ou `bin-p5a`, 1080p Q FG off, settings do João; uma rodada por braço; FPS = mediana do mundo sem os primeiros 20 s)

| Braço | Parado | Andando (r6) | p99 parado | Obs |
|---|---|---|---|---|
| ctl r1q | 24,1 | 25,8 | 63 | |
| **FEDHEAP_DIRECT** | **26,1** | **27,0** | **54** | "mapped directly in GPU_UPLOAD VRAM" confirmado no log |
| ASYNC_SUBMIT | 24,9 | 25,7 | 75 | sem ganho, p99 pior |
| FAST_BIND_CACHE | 25,2 | 25,3 | 72 | neutro |
| ctl p5a (20:03 / 20:44) | 24,9 / **27,7** | | 80 / 57 | **ruído entre aberturas iguais: até ±1,8 FPS** |
| flags v1.2.4 (TEXTURE_AT_CACHE + COPY_MEMO + DESCRIPTOR_STRIPES) | 26,1 | | 58 | |
| OVERLAP_COPY_SEND | 26,1 | | 61 | |
| SPLIT_TABLE_COUNTS | 26,3 | | 54 | |
| FAST_SUBRENDER_TRACK | 23,5 | | 65 | pior |
| SUBRENDER_WORKERS=5 (async compute) | 23,0 | | 90 | pior em 1080p; 1440p 22,2 |
| KEEP_DRAWN_PIPELINES=0 | 23,7 | | **3653** | travada de 3,6 s; **descartado** |

- **Leitura:** só o FEDHEAP aparece como ganho nos dois cenários. O resto está dentro do ruído.
- Tracy capturado (`agua-20261207-205311-tracy-parado-t1080\captura.tracy`, 56 MB, 20 s, e `...-205744-tracy-andando-t1080`). Os CSVs saem no fim da `fila-tracy`.
- **`fila-combo.ps1`** (pid 31016): ABAB depois da `fila-tracy`. Controle contra combo (FEDHEAP + flags v1.2.4 + OVERLAP + SPLIT_TABLE), 3× parado e 2× andando, intercalado.

**21:50: Tracy** (exe tracy = r1q, todos os knobs desligados, 1080p Q FG off, 20 s; tabelas em `…-tracy-*\zonas-self.tsv`)
- Parado, 22,6 quadros/s sob o Tracy. Tempo próprio somado entre threads:
  - **`heapfeed: written` 835 ms/s** (~37 ms/quadro, ~8,7 mil chamadas/quadro de 4,3 µs);
  - **`draw: rebuild table list` 687 ms/s** (~30 ms/quadro, ~15 mil chamadas/quadro de 2 µs);
  - `wait: the card (fence)` 732 ms/s (6,4 esperas/quadro de ~5 ms);
  - DirectStorage read + inflate ~507 ms/s, em threads de fundo.
- **`subrender: frame_run_render_phases` dura em média 34,6 ms por quadro:** é o quadro.
  - Fases mais longas: 65 (g-buffer, depth prepass) 13,5 ms; 69 (batch lod) 11,9; 1 (lighting) 11,6; 78: 8,8; 76 (trees) 8,4; 70 (lod) 7,3; 74 (decals) 6,4.
- Andando: o mesmo perfil, com 33 quadros/s sob Tracy (?), heapfeed 1034 e rebuild table 896 ms/s.
- **Leitura:** o caminho crítico são as fases de gravação nas recording threads, onde o custo do larp por draw (heapfeed + tabelas) pesa. O FEDHEAP ataca a parte do lock.

**Streaming em 1080p FG off** (andando, exe oficial)

| Pool | FPS | Folga | Recusas/min | p99 |
|---|---|---|---|---|
| auto | 25,2 | 1533 | 51 M | 55 |
| 3200 | 24,2 | 741 | 44 M | 134 (pico 344) |
| **3600** | **25,1** | **667** | **5,7 M** | **54,5** |

**Em 1080p, o pool de 3600 cabe com ~670 MB de folga e corta as recusas 9×, sem perder FPS.** Repetir para confirmar.

**22:05: R1 fase 2 entregue** (`local/runtime-r1b` 48ecee0, sobre r1q; ver `R1\DESENHO.md` §5–6)
- **Caminho crítico:** `frame_run_render_phases` = 94,6% da parede.
- **A fase P1 (lighting) fecha 99% dos quadros:** começa tarde (rank 55/62, em t≈23,9 ms) e roda **sozinha por ~6–7 ms** com 7 workers ociosos. Potencial de 5–7 ms com rebalanceamento.
- **`rebuild table list`:** 100% dentro das fases. Responde por 22–33% das fases P1/P69/P67/P70/P74.
- **`heapfeed`:** 85% em 5 threads de jobs, mais a P85. Mesmo com `FEDHEAP_DIRECT` há 8,7 mil sfence/quadro e 17,5 mil LOCK XADD.
- Patches (todos opt-in):
  - `LARP_FEDHEAP_FAST_DIRECT`;
  - `LARP_FAST_TABLE_REBUILD`;
  - `LARP_FAST_DRAW_STATE`;
  - zonas Tracy 0005.
- **`fila-r1b.ps1`** (pid 29148), depois da `fila-combo`:
  - build r1b;
  - parado: ctlfed, table, fastfed, drawstate, all, ctlfed, all;
  - andando: ctlfed, all, table, ctlfed, all;
  - build tracyb;
  - Tracy do "all" parado;
  - TSVs.
- **R3** (mesma thread Antigravity): engenharia reversa de `frame_run_render_phases`/worker (0x43C38A0/0x43C41DB) para antecipar a P1 com segurança. Saída em `R3\`, branch `local/runtime-r3`.

**22:30: ABAB do combo** (exe r1q; combo = FEDHEAP + TEXTURE_AT_CACHE + COPY_MEMO + DESCRIPTOR_STRIPES + OVERLAP + SPLIT_TABLE)
- Parado: ctl 24,6 (24,8 / 24,1 / 24,9) contra combo 24,9 (23,1 / 24,7 / 26,9).
- Andando: ctl 26,6 (26,7 / 26,5) contra combo 27,55 (28,1 / 27,0).
- **Ganho real do combo: ~+0,3 parado e ~+1 andando.** O "+2 FPS" do FEDHEAP numa rodada só era ruído. As micro-otimizações não fecham a conta.
- **O ganho grande tem de vir do escalonamento da P1 (R3)** e dos patches da R1b.
- **Ruído:** o combo parado variou 23,1–26,9. A janela de medida inclui a ligação do Pete (~155–215 s). Para validar o final, usar rodadas mais longas e medir depois da ligação.

**22:37**
- O R3 parou por cota do Antigravity (volta em ~1 h). A thread foi trocada para Codex main (gpt-6.2-sol **xhigh**, priority) e a tarefa R3 reenviada.
- As cotas semanais Codex renovaram: todas LIVRE às 22:35.
- `fila-r1b`: build r1b ok (086849BC…); lote `r1b-parado` (7 braços) em curso.

**22:55: R3 entregue** (Codex xhigh; `R3\ANALISE.md`, `DESMONTAGEM.txt`)
- **Mecanismo:** o título usa dois anéis. A thread de render consome as fases na ordem de inserção e enfileira slots num FIFO de gravação.
  - Entrada do worker: 0x43C4140.
  - A entrega para submissão segue a **ordem dos slots originais** (0x43C3D54–0x43C3D75).
  - Trocar a P1 de lugar no anel também troca a ordem de entrega.
- **Só priorizar o despacho** é viável, mas exige provar a independência de CPU entre P1 e P47/P66/P71 e o progresso das reservas entre slots. **Sem patch por enquanto.**
- **Caminho imediato:** encurtar a P1 e as outras fases pelo custo do larp dentro delas (R1b `FAST_TABLE_REBUILD`: 22% da P1). Fases mais curtas também fazem a P1 começar mais cedo.

**23:30: R1b medido** (exe r1b, 1080p Q FG off; base = `FEDHEAP_DIRECT`)
- Parado: ctlfed 24,45 (22,5 / 26,4) contra **all** 26,95 (26,9 / 27,0), p99 50–52 contra 67–84. Isolados: table 23,0; fastfed 23,8; drawstate 25,5.
- Andando: ctlfed 26,75 (25,8 / 27,7) contra all 26,95 (26,6 / 27,3); table 26,3.
- **Tracy, antes (r1q ctl) e depois (r1b all):**
  - `heapfeed: written` caiu de **835 para 96 ms/s** (4,3 para 0,5 µs/chamada; o FAST_DIRECT funciona);
  - `rebuild table list` foi de 687 para 628 ms/s (o FAST_TABLE quase não mudou);
  - **`frame_run_render_phases` foi de 41,8 para 42,3 ms/quadro (sem mudança)**.
- **Leitura:** cortar ~33 ms/quadro de CPU somada nas threads de jobs **não encurta o quadro**. O caminho crítico continua nas fases, sobretudo na cauda da P1. Ganho real do pacote até aqui: ~+1–2 FPS parado e ~0 andando, dentro do ruído de ±1,5.
- **Medição:** precisa de janela pós-ligação e rodadas mais longas (roteiro r7).

**23:40: R1 fase 4 entregue** (`local/runtime-r1c` 60b8926, `R1\DESENHO.md` §7, `FASE4-*.tsv`)
- **P1 = 16,5 ms**, dos quais **8,9 ms são o bind do larp** (inclusivo) e 7,0 ms ficam fora de zonas (título).
- A cauda da P1 é de 5,0 ms/quadro, com 3,1 ms de bind (1,6 de listas e 0,9 de rebuild).
- A P1 fecha 356/445 quadros; a P30/HUD, 84.
- **Concorrência na cauda:** o DirectStorage roda junto. Saber se divide o núcleo físico exige ETW.
- Patches opt-in:
  - `LARP_RECORDING_SCHED=priority|split`;
  - `LARP_FAST_TABLE_STANDING`;
  - `LARP_FAST_BIND_USER_DATA`;
  - `LARP_BIND_DETAIL` (Tracy).
- **`fila-r1c.ps1`** (pid 11116, depois da `fila-r1b`):
  - build r1c;
  - 8 braços de **340 s com r7** (parado depois da ligação; medir com `medir-andar.py --janela 235,335`): ctl, tableoff, standing, userdata, priority, split, storage6, ctl;
  - restaura o manifesto do João no fim.

**00:35: r1c medido** (r7, janela 235–335 s; `medir-andar.py --janela`)
- ctl 26,7 / 29,1 · tableoff 25,6 · standing 27,45 · userdata 26,6 · priority 24,7 (pior) · split 27,0.
- storage6 deu 37,1, **mas é inválido**: o jogo mostrou "COULDN'T AUTOSAVE" (tela de menu) na janela de medida.
- **Ruído explicado:** com o boneco parado, a **câmera de ociosidade** gira e muda o enquadramento a cada abertura (`medicoes\contato-r1c-0300.jpg`). Por isso o FPS oscila de 22 a 34 numa mesma rodada.
- **Correção do método:** o benchmark parado passa a usar **primeira pessoa** (`LARP_FIRST_PERSON=on`), com a vista fixa.
- **`fila-fp.ps1`** (pid 36224): ctl, storage6, ctl, storage6, ctl. Mede a variância em FP e confere o storage6 e o autosave.
- Disco C: 28 GB livres às 00:30.

**01:05 (08/12): fila-fp medida** (r7, 340 s, `LARP_FIRST_PERSON=on`, janela 235–335 s)
- ctl 29,12 / 28,63 / 28,34 · storage6 29,68 / 29,35 → **storage6 ≈ +0,8 FPS**, sem repetir o "COULDN'T AUTOSAVE".
- Ruído entre ctl iguais caiu para ~0,8 FPS (era ±1,8), porque a janela pós-ligação é mais limpa.
- **A primeira pessoa não pega no parado**: o log mostra `first_person=on (LARP_FIRST_PERSON)` e nenhum aviso do gancho, mas as prints de 300 s (`medicoes\contato-fp-0300.jpg`) estão em terceira pessoa com enquadramentos diferentes. A câmera de ociosidade do título passa por fora do seletor. Não vale investir mais; o andando (r8) tem câmera determinística.
- **`fila-final.ps1`** (pid 32756): oficial (`bin\larp.exe`, só 1080p FG off) × best (`bin-r1c` + C + FAST_TABLE_REBUILD + DSTORAGE_WORKERS=6) × best+stream budget 3600. Parado r7: O,M,O,M,O,M,MS. Andando r8: O,M,O,M,MS. standing/split ficaram de fora (dentro do ruído na r1c). Restaura o manifesto do João no fim.

**01:20**
- **R1 fase 5** enviada à thread da R1 (Codex main, sol xhigh): `R1\FASE5-BRIEFING.md`.
  - Amostrador de CPU dentro do processo, `LARP_SAMPLER`. A conta não é admin, então ETW/WPR estão fora.
  - Próximo corte estrutural no bind da P1.
  - Branch `local/runtime-r1d` (wt `R1\wt-r1d`). Compila só pelo `build-larp.ps1`.
- `build-larp.ps1` agora copia o `larp.pdb` para `bin-<rótulo>`, para o amostrador simbolizar.
- `rodar-agua.ps1` agora **espera** a trava pesada e o larp (até 90 min) em vez de falhar. A trava é tomada com CreateNew. A pausa do João continua encerrando na hora.
- Montei `local/runtime-r2c` aae4e6e = r1c + os 4 patches da R2 (UAV do postbuild, detalhe DXR, dump por hash, flags fora do manifesto). Worktree `R2\wt-r2c`.
- **`fila-gpu.ps1`** (pid 31720), depois da `fila-final`:
  - build r2c;
  - 1 diagnóstico `CARD_TIMES` + `RT_CARD_DETAIL` na pilha atual;
  - A/B best2 × uav ×2 (r7).
- `VEC_SMEM` (703a343) fica de fora: muda o tradutor, a chave do cache e obriga a retraduzir tudo.
- Workers 5 / async também ficam de fora enquanto a CPU fechar o quadro.
- **R3 fase 2** delegada (Codex snowxyd, sol xhigh): `R3\FASE2-BRIEFING.md`.
  - `LARP_PHASE_TRACE`: publicação, pop e entrega de cada fase, para saber se a P1 espera na fila ou nasce tarde.
  - Se for viável, `LARP_PHASE_EARLY`: a P1 sai antes quando estiver pronta, com a entrega na ordem nativa e um verificador.
  - Branch `local/runtime-r3a`, wt `R3\wt-r3a`.
- **01:25: R3 fase 2 entregue.** `local/runtime-r3a` 62bafb3, `bin-tracy3`, `LARP_PHASE_TRACE`. Ficou sem seletor: reservas entre slots e espera por objeto ainda impedem provar a antecipação. `R3\ANALISE.md` §Fase 2, `PEDIDOS-DE-MEDICAO-2.md`, `ANALISAR-FASES.py`.
  - **`fila-r3.ps1`** (pid 8436), depois da `fila-gpu`: Tracy ctl/fila em r7 (250,5) e r8 (260,5); exporta e roda o analisador em cada `*-fila`.
- **R1 fase 5 entregue.** `local/runtime-r1d` 96713f5, `bin-r1d` com PDB. `LARP_SAMPLER` pronto, com testes 2/2. O corte do bind ficou condicionado à captura com `LARP_BIND_DETAIL=1`. Ver `R1\DESENHO.md` §8 e `PEDIDOS-DE-MEDICAO-5.md`.
  - **`fila-r1d.ps1`** (pid 6892), depois da `fila-r3`:
    - r8: s1000 e ctl;
    - r7: s1000;
    - Tracy `bin-tracy3` + `BIND_DETAIL` no r8 (255,3), com export `-u` e `-e`.

**02:25: fila final medida** (oficial = `bin\larp.exe` v1.2.4 só com 1080p e FG off; best = `bin-r1c` + C + FAST_TABLE_REBUILD + DSTORAGE_WORKERS=6)

| Cenário | oficial (FPS) | best (FPS) | best + stream budget 3600 (FPS) |
|---|---|---|---|
| Parado r7, 235–335 s | 22,31 / 24,04 / 26,07 (média 24,1; p99 61–91 ms) | 26,74 / 29,37 / 28,97 (média **28,4**; p99 54–63 ms) | 27,81 (p99 101) |
| Andando r8, 233–320 s | 24,76 / 22,95 (média 23,9; p99 57) | 28,52 / 24,94 (média **26,7**; p99 48–66) | 27,7 (p99 46,5) |

- **Ganho da pilha: +3 a +4 FPS (~+15–18%)** e p99 menor.
- "ms preparando": 7,0 no oficial contra 3,4 no best (metade).
- **O trajeto andando NÃO se repete.** O stick segue a câmera, e a câmera de ociosidade já girou antes da caminhada. Cada rodada parou num lugar (parede, árvore, rua; `medicoes\contato-final-andando.jpg`). O par 2 teve 9.161–10.120 draws contra 8.300–8.600 no par 1.
- **Correção:** roteiros novos com a câmera mantida viva (toque direita/esquerda de 0,2 s no stick direito a cada 10 s):
  - `r9-andar-camera-fixa.txt`: anda de 230 a 320 s;
  - `r10-parado-camera-fixa.txt`: mantém a câmera até 330 s.
- `fila-gpu` foi parada antes do diag e reiniciada na etapa 2 (pid 29932). `fila-r3` (29188) e `fila-r1d` (35876) também foram reiniciadas. As três usam r10/r9.
- A primeira rodada (gpu-diag) serve para conferir se o enquadramento fica estável.

**02:45: diagnóstico de GPU na pilha atual** (`agua-20261208-022223-gpu-diag-diag`, r10, CARD_TIMES + RT_CARD_DETAIL)
- **A GPU virou o gargalo.** A placa fica 87–93% ocupada e a fila gráfica tem 31–33 ms por quadro.
- A espera da GPU pela CPU (`submission not yet sent`) caiu de **14,6 para 3,2–5,9 ms**.
- Sobrecusto entre listas: `lists of one submission` 1,11 ms (~204 trechos), `list had/not begun` 0,65, `list start` 0,47. Total ~2,2 ms.
- Esperas da copy queue ~1 ms. DLSS 1,45 ms.
- Famílias de pixel: `19acd330` 2,54 ms e `2af15279` 1,77 ms. Compute serializado na fila gráfica: ~3–4 ms (`compute queue 0`).
- Pool de streaming cheio (2374/2374 MB, recusas aos milhões).
- Câmera do r10: o diag e o best2 ficaram na câmera normal, na mesma rua (`medicoes\contato-gpu.jpg`). Ainda giram ~20–30° entre rodadas; bem melhor que o r7.
- **R2 fase 2** delegada (Codex jpao43220, sol xhigh): `R2\FASE2-BRIEFING.md`. Alvos: sobrecusto entre listas, waits da copy queue, async compute com 8 workers. Branch `local/runtime-r2d`, wt `R2\wt-r2d`. Sem mexer no tradutor.

**~03:00: nova direção do João**
- **A referência passa a ser 1440p**: DLSS Q, render ~1707×960, RT por hardware. FG off é a medida principal, com conferência em FG 3×.
- O tradutor de shaders fica liberado, inclusive com recompilação total do cache.
- 30 FPS não é teto. A meta é ótima fluidez, texturas nítidas, sem stutter e sem defeitos.

**Upstream:** v1.2.5 (cb5d7f63) e v1.2.6-rc.1 (6e1c82a2 = origin/main), ambas com Cache NONE.
- Perf: #1230 (pula listas vazias, `LARP_OPT_SKIP_UNTOUCHED_LISTS`), #1557 (estado fixo dedup), #1448 (present rápido).
- Correções de fence, barreiras, sparse e readbacks.
- `LARP_HOST_FLOAT` (#484/#3059) foi revertido e volta na v1.3.0.
- **Decisão:** migrar a base de desenvolvimento para a v1.2.6-rc.1.

Binários e espaço:
- Zips UPDATE em `C:\Users\joaop\Projetos\CNF-v1.2.6\origem` (SHA ok).
- `bin-v125` e `bin-v126rc1` na instância de teste: cópia do bin + bin do UPDATE, SHA do exe ok.
- Apaguei binários e targets de teste obsoletos meus: `bin-otim`, `-otim4`, `-p5a`, `-r1b`, `-r1q`, `-tracy`, `-tracyb`, `target-diag`, `target-otim`. Está registrado em `evidencias\limpeza-propria.tsv`. C: ficou com 27,8 GB livres.

Delegados:
- **V126** (Codex js8, sol xhigh), `V126\BRIEFING.md`:
  - porta v1.2.4..r2c + 96713f5 + 62bafb3 para `local/runtime-v126`;
  - `local/runtime-v126-tr` = + #484 + #3059 + 703a343 (VEC_SMEM);
  - builds `bin-v126` e `bin-v126tr` com `-Alvo v126`.
- **UPSTREAM** (Codex snowxyd, sol high): pesquisa issues e PRs (#3285 streaming cheio, v1.3.0, async, tradutor). Sai em `UPSTREAM\ACHADOS.md`.
- **R2 fase 2** recebeu um steer: rebase para a v1.2.6 e os commits #1230/#1557/#1448/#3033, além da referência em 1440p.

Filas:
- **`fila-1440.ps1`** (pid 23812), depois da `fila-gpu`:
  - parado r10: o124, o126, best, o126, o124, best;
  - andando r9: o126, best, o124, o126, best;
  - FG 3×: o126fg3, bestfg3.
  - best = `bin-r2c` + K (1440p).
- `fila-r3` (14840) agora espera a `fila-1440`. Depois dela vem a `fila-r1d` (14084).

**02:55 (08/12 BRT): análise da fila GPU concluída**
- r10, 1080p, FG off, 235–335 s. best2 24,58 / 25,84 FPS (média 25,21); uav válido 22,51 FPS (−2,70 vs. média). O uav de 33,24 FPS foi invalidado pelo modal “COULDN’T AUTOSAVE”.
- Par em gameplay: 25,84 → 22,51 FPS; pior p99 51,7 → 140,2 ms; 9.138 → 8.810 draws/quadro. Um único uav válido, com variação de cena. Manter a barreira como padrão.
- CARD_TIMES, 19 blocos / 2.356 quadros: gráfica 32,37 ms/quadro, compute dedicada 0, entre listas 8,67 (6,48 sem próxima submissão enviada; 0,81 atrás da copy queue), DLSS 1,45 e builds RT 0,31.
- Compute na gráfica ≥3,82 ms; famílias de pixel 19acd330 / 2af15279 em 2,85 / 1,81 ms. Pool ~2.374 MB cheio ou quase cheio nas cinco rodadas.
- Próxima medição: repetir o A/B em 1440p, DLSS Qualidade, RT ligado e FG off, com pares de cena comparável. Detalhes e folha de contato em [RESULTADOS/fila-gpu.md](RESULTADOS/fila-gpu.md).

**02:58:11 (08/12 BRT): fila r2d iniciada**, PID 18620, aguardando a conclusão da fila r1d.
- r2d 625960a, 1440p DLSS Qualidade, RT, FG off. Oito rodadas release: CTL–COPY–CTL–SETUP no r10, SETUP–CTL–COPY–CTL no r9.
- Dois diagnósticos r10 CTL/COPY com CARD_TIMES antes do release. O primeiro diagnóstico também aquece o executável. [fila-r2d.ps1](fila-r2d.ps1)

**03:21:24 (08/12 BRT): fila r2d reiniciada**, PID 13924, ainda aguardando fila r1d. PID anterior 18620 encerrado antes do primeiro braço.
- Harness v2 com cópia de dados por rodada validada por tamanho e SHA-256, junção estável para manter a identidade e armazém de manifestos por braço. Harness original preservado.
- Pré-aquecimento de 240 s para CTL, COPY e SETUP no r10 e no r9. Rodadas de diagnóstico e release registram se o runtime carregou o manifesto. [fila-r2d.ps1](fila-r2d.ps1)

**03:46:53 (08/12 BRT) — filas V126 e TR iniciadas pelo harness v2.**
- fila-v126 PID 32120 espera a r2d. Triagem de seis binários, com 240 s de aquecimento e CARD_TIMES de 340 s em r10 por binário. Pool comum de 2.374 MB e AUTO_TEXTURE_DROP=0 no #2346 e combinado.
- O release aguarda RESULTADOS\selecao-v126.json, após validação dos tempos de GPU e das capturas. Combinado e até dois PRs individuais contra v126, mais referência oficial. O manifesto mestre do João é restaurado ao final. [fila-v126.ps1](fila-v126.ps1)
- fila-tr PID 26384 espera a v126. Preload com catálogos semeados da v1.2.3 e ambos os braços em cache-tr. HOST_FLOAT=1 e VEC_SMEM=1 no TR. Referências visuais de r10/r9 aos 245, 300 e 318 s. [fila-tr.ps1](fila-tr.ps1)

**03:49:44 (08/12 BRT) — fila-tr reiniciada no PID 27368, aguardando a fila-v126.**
- Controle bin-v126 no cache normal da instância e v126tr em cache-tr, ambos em C:. O controle r10 usa o mesmo K e isolamento da fila-v126 para reaproveitar a chave, com aquecimento de 240 s se o arquivo não estiver utilizável.
- O resultado de cada rodada registra cache efetivo e os dois caminhos. Release r10 exige confirmação de manifesto carregado. A fila repõe a cópia ativa do manifesto do João após usar o cache normal. [fila-tr.ps1](fila-tr.ps1)

**03:54:34 (08/12 BRT) — fila-v126 reiniciada no PID 1264, aguardando a r2d.**
- Triagem agora com oito braços. bin-v126 w5 e w5q1 ganham, cada um, 240 s de aquecimento e 340 s de CARD_TIMES no r10. w5q1 força uma fila; os demais parâmetros dos dois braços são iguais.
- A seleção registra w5_no_release após conferir compute nativa, gráfica, preparo e tempo sem envio. Se aprovado, w5 entra em ABAB contra 8 workers e uma dupla em r9, além dos PRs escolhidos e do combinado. [fila-v126.ps1](fila-v126.ps1)

**04:12:48 (08/12 BRT) — fila-mapa PID 29840, imediatamente após a fila-1440; fila-r3 reiniciada no PID 29200.**
- Ordem 1440 → mapa → r3 → r1d → r2d → v126 → tr. R3 aguarda o marcador de conclusão da fila-mapa.
- bin-v126 com harness v2, r10 em 1440p. Sete diagnósticos CARD_TIMES de 340 s, com 240 s de aquecimento apenas se faltar manifesto. RT off fica indisponível no bin-v126: LARP_ALLOW_NO_RT não desativa DXR em hardware compatível.
- Cópias do ini em MAPA para iluminação medium, reflexos low e água default. O ini original foi mantido. [fila-mapa.ps1](fila-mapa.ps1) · [fila-r3.ps1](fila-r3.ps1)

**04:14:00 (08/12 BRT) — fila-mapa reiniciada no PID 2968, ainda aguardando a 1440.**
- LARP_RT_CARD_DETAIL=1 apenas no base. O relatório atribui um limite inferior ao RT pela soma de zonas não sobrepostas de DXR e passes confirmados por hash/TraceRayInline. [fila-mapa.ps1](fila-mapa.ps1)

**~04:40: SHADER entregue**
- Branch `local/runtime-v126-sh` aa18f07, `bin-v126sh`. Chaves opt-in `LARP_COMPACT_F16_ROUND=1` e `LARP_SKIP_REDUNDANT_FMINMAX_ZERO=1`.
- Efeito estático pequeno: −1,67% de instruções DXIL nos 8 shaders-alvo. As cargas não mudam; o VEC_SMEM herdado tira 2.342 → 2.000.
- Paridade bit a bit nos testes (GPU/WARP), com 69 testes ok.
- **Medição em jogo adiada.** Ela exige mais uma pré-carga completa (30–60 min) para um ganho esperado pequeno. Fica para depois do veredito do benchmark determinístico (`V126\BENCH.md`), ou entra junto com o tr se o tr ganhar.

**04:17:11 (08/12 BRT) — prioridade GPU em 1440p.**
- Filas r3 (PID 29200) e r1d (PID 14084) canceladas durante a espera. As medições de CPU foram adiadas e os scripts preservados para depois. [fila-r3.ps1](fila-r3.ps1) · [fila-r1d.ps1](fila-r1d.ps1)
- R2d reiniciada no PID 32660, aguardando o marcador da fila-mapa. Ordem 1440 → mapa → r2d → v126 → tr. [fila-r2d.ps1](fila-r2d.ps1)

**04:32:52 (08/12 BRT) — Fechamento antecipado do ciclo 1 — filas preservadas para o ciclo 2.**
- Mapa, r2d, v126 e tr foram canceladas pelo coordenador antes do primeiro braço. As seis retomadas agendadas do analista foram desativadas. A fila 1440 seguiu para o fechamento normal.
- Mapa: orçamento de GPU e de VRAM em 1440p por CARD_TIMES (incluindo limite inferior de RT, FG 3× e pool 3600), alternativas de qualidade e comparação visual. [fila-mapa.ps1](fila-mapa.ps1)
- R2d: COPY antecipada e agrupamento de listas de setup contra controle, em r10/r9, com diagnóstico de COPY. [fila-r2d.ps1](fila-r2d.ps1)
- V126: triagem GPU dos quatro PRs, do combinado e de cinco workers com/sem fila compute nativa, seguida de A/B release dos elegíveis. [fila-v126.ps1](fila-v126.ps1)
- TR: pré-carga isolada e A/B de HOST_FLOAT + VEC_SMEM contra o controle no cache normal, com paridade visual por marcos. [fila-tr.ps1](fila-tr.ps1)

**04:34:38 (08/12 BRT) — fila-1440 consolidada.** 13 rodadas completas; manifesto do João restaurado às 04:33:32 BRT.
- R10 FG off: o124 24,31; o126 23,87; best 25,22 FPS renderizados em média. O delta da best fica na faixa de ruído histórica. R9 comparável: o126 23,62 FPS/p99 64,2 ms; best 23,84/66,8. A o126 das 03:45:27 terminou na cerca e ficou fora do A/B.
- FG 3× r10: o126 22,71 FPS renderizados, pior p99 61,2 ms, folga mínima 814 MB; best 23,18 FPS, p99 70,4 ms, folga mínima 647 MB (6.381/7.028 MB). Pool automático de 2.374,3 MB. [Resultados da 1440](RESULTADOS/fila-1440.md)

## Fechamento · 08/12/2026

Candidato congelado de r2c/aae4e6e. O orçamento de 2800 MB chegou ao jogo no r9, mas a execução saiu aos 258,4 s por 0xC0000005 no driver NVIDIA, com 555 MB de folga observada na janela. A condição para testar 2600 não ocorreu. O lançador fica bloqueado para partida. O manifesto de ciclo foi aquecido e guardado, os saves reais conferiram e o manifesto oficial retornou ao SHA mestre. [Provas e print](RESULTADOS/CICLO1-VALIDACAO.md)
