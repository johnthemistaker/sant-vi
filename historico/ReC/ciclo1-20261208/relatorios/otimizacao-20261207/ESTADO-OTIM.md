# Estado da otimização (fonte da verdade do coordenador). Atualizado em 07/12, 18:55.

## Pedido em vigor
"Estarei fora do PC, pode continuar até conseguir a otimização, tome cuidado com os próprios limites para não parar toda a run." (João, ~18:53)
- Meta: perto de 30 FPS reais na cidade, sem perda de qualidade.
- Pedido extra: VRAM e streaming de texturas, porque as texturas da rua ficam borradas.

## Ambiente
- Instância de jogo **v1.2.4**: `C:\Users\joaop\Projetos\CNF-v1.2.4` (lançador `JOGAR-CNF-v1.2.4.cmd`, liberada às 18:17).
  - **O manifesto quente do João** está guardado em `CNF-v1.2.4\evidencias\manifesto-do-joao\warm-manifest-v1.bin`, SHA `acaeccf2…`.
  - **Antes de ele jogar**, ele tem de ser copiado de volta para `Larp-teste\cache\pipelines\blobs-…\warm-manifest-v1.bin`.
- Os testes rodam na instância da v1.2.4, com cache compartilhado e `data-run` próprio (cópia do save de 70%).
  - Harness: `CNF-v1.2.3-agua\ferramentas\lote-andar.ps1`, com braços `rot|inst|exe|budget|K=V;K=V`. `-AndarSegundos 0` = parado.
  - Resumo: `medir-streaming.py`. Janela de andar: `medir-andar.py`.
- Builds: `CNF-v1.2.3-agua\ferramentas\build-larp.ps1 -Rotulo X -Worktree W`.
  - O exe vai para `CNF-v1.2.4\Larp-teste\bin-X\larp.exe`.
  - `bin-otim` = `local/otim-v124` (3171927): v1.2.4, mais o log de P2 e os knobs de P3.

## Resultados (cidade, save 70%, 1440p Q FG 3x; "correndo" = o João andando)

| Rodada | Pool | VRAM própria | Folga mín | Compart. | Recusas/min | FPS | Maior quadro | Obs |
|---|---|---|---|---|---|---|---|---|
| parado-v123 | 2374 | 6440 | 618 | 897 | 42–68M | 22,0 | 259 | v1.2.3 parado |
| parado-v124 | 2374 | 6072 | 918 | 863 | 51–62M | 22,1 | 255 | v1.2.4 parado |
| tex-sb-auto | 2374 | 6119 | 883 | 869 | 58–68M | 23,9 | 144 | correndo |
| tex-sb2800 | 2800 | 6850 | 208 | 1053 | 12–34M | 20,2 | 2612 | correndo |
| tex-sb3200 | 3200 | 6983 | **77** | 1017 | 6–12M | 17,5 | 1435 | correndo; **o João achou bem mais bonito** |
| vram-otim-base | 2374 | 6042 | 714 | 873 | 57M | 20,1 | 1755 | exe otim, knobs off, João andando |
| vram-otim-heap32 | 2374 | 6326 | 630 | 1116 | 46–65M | 21,8 | 2010 | `TEXHEAP_MB=32` pior; **descartado**. O João achou mais feio (andando) |
| vram-otim-keep | 2374 | 6136 | 751 | 886 | 63M | 22,3 | 91 | `STREAM_CATEGORIES=keep`; VRAM igual (esperado), recusas iguais. Início com o João andando |
| vram-otim-tiles | 2374 | 6264 | 732 | 992 | 62M | 24,2 | 304 | `TILE_HEAPS=1`: +~200 MB e mais memória compartilhada; **descartado** |
| vram-otim-mips128 | 2374 | 6011 | 965 | 999 | 62M | 23,6 | 226 | `KEPT_MIPS_MB=128`: dentro do ruído (±150 MB entre rodadas) |

**Leitura dos knobs de P3:** nenhum economiza VRAM de forma relevante. A variação entre rodadas é de ±150 MB, e o orçamento DXGI oscila entre 6779 e 7058 MB.
- As prints paradas não têm enquadramento idêntico (a câmera muda entre aberturas), então a comparação visual depende do João.
- **Sombras** que piscam (relato do João): ver `C:\ReC-relatorios\_work\sombras-20261207\NOTA.md`. Candidato: PR #2586 (wave32 tiled shadows, muda o tradutor).

## Frentes
- **P4 VRAM** (Codex snowxyd): entregue `local/otim-p4` 101b539, worktree `P4-vram\wt`. Knobs:
  - `LARP_VRAM_DETAIL=1` (telemetria);
  - `LARP_TRIM_CARD_SPARES=1` (0–256 MB);
  - `LARP_TIGHT_OWNED_SLABS=1` (~48 MB);
  - `LARP_COPY_WINDOW_MB=384` (~128 MB).
- **P5 FPS** (Antigravity neon high): em andamento. Objetivo nas palavras do João em `P5-fps\OBJETIVO-JOAO.md`.
- **Água D** (js8): o contorno já está no MRT0 antes de `577248…`. O suspeito é `0d95a0…`. Patch de diagnóstico para a v1.2.4 pronto. Ver `agua-margem-20261207\ESTADO.md`.

## Próximos passos
1. Fim do lote `vram-*` (keep, tiles, mips128) por volta das 19h; resumir com `medir-streaming.py`.
2. Build de `local/otim-p4` (Worktree `P4-vram\wt`, Rotulo `otim4`).
3. Lote **parado** com o exe otim4:
   - controle com `LARP_VRAM_DETAIL=1`;
   - um braço para cada um: `TRIM_CARD_SPARES`, `TIGHT_OWNED_SLABS`, `COPY_WINDOW_MB=384`;
   - depois a combinação dos que ajudarem, com pool 2800/3000.
4. Quando a P5 entregar: build e medições conforme `PEDIDOS-DE-MEDICAO.md`.
5. Água: checar o contorno na v1.2.4 (sarc0000, 1080p Q, FG off, parado).
6. Antes de o João jogar: **restaurar o manifesto dele**. Retomar o B.2 do disco (apagar `disco-20261207\parar-lote.txt` e rodar `limpeza.py`) só com a fila ociosa.

## 19:15: fila noturna encadeada
- Script `C:\ReC-relatorios\_work\otimizacao-20261207\fila-noite.ps1`, solto (pid 38148), com log em `fila-noite.log`. Se parar, retome com `-De <etapa>`.
- **Etapas:**
  - 0: build sombra (PR #2586, worktree `sombras-20261207\wt`, branch `local/sombra-2586`);
  - 1: build p5a (`P5-fps\wt-buildA` em d0f53c3);
  - 2: aquecimento da sombra (cache de shaders separado em `CNF-v1.2.4\cache-sombra`, pipelines no cache do João);
  - 3: lote sombra (pr2586 × oficial);
  - 4–6: lotes da P5 (controles 1440/1080, diag com `LARP_P5_DIAG` e `LARP_CARD_TIMES`, `KEEP_DRAWN_PIPELINES=0`, `SUBRENDER_WORKERS=5`, flags v1.2.4, patches 0002–0005).
- **P5 entregue** (Antigravity neon): `local/otim-p5` 703a343, `PEDIDOS-DE-MEDICAO.md`. O 0006 (`LARP_VEC_SMEM`, tradutor) fica para depois, com cache isolado.
- Ainda falta, da P5: a captura Tracy 0.14.1, que exige baixar o `tracy-capture`, um binário externo.

## 19:27: lote P4 (exe otim4, parado, 1440p Q FG 3x, pool 2374)

| Braço | VRAM | Folga | Compart. | FPS | Maior quadro |
|---|---|---|---|---|---|
| ctl (`VRAM_DETAIL`) | 6053 | 940 | 866 | 21,8 | 124 |
| trim spares | 6149 | 821 | 1006 | 23,5 | 1483 |
| tight slabs | 6113 | 849 | 995 | 24,0 | 227 |
| copy window 384 | 6142 | 857 | 882 | 23,7 | 1429 |
| **FG off** | **5747** | 1179 | 853 | **24,9** | 105 |
| **FG 2x** | 6198 | 748 | 994 | **24,1** | 194 |

- **Os patches da P4 não economizam VRAM mensurável:** tudo dentro do ruído, e dois braços tiveram travadas de ~1,4 s.
- **FG:** FG 3x custa ~300 MB de VRAM (`unnamed` cai de 1203 para 926 sem FG) e 3,1 FPS do jogo (21,8 contra 24,9). FG 2x dá 24,1 (+2,3). É uma troca de configuração; a decisão é do João.
- **Decomposição em regime** (`LARP_VRAM_DETAIL`, ctl):
  - used 6054
  - unnamed 1203
  - texture_heap_free **333**
  - buffer_heap_free 126
  - kept_mips **244**
  - copies_local 660
  - owned_copy_heap 240 (live 225)
  - alias_heap 639
- **Candidatos com folga real:**
  - `LARP_KEPT_MIPS_MB=0` libera ~244 MB, ao custo de reler mips ao revisitar;
  - os 333 MB livres presos nos heaps de textura (fragmentação no D3D12MA; o heap de 32 MB piorou).
- **Próximo lote de VRAM:** pool 2800/3000 com `KEPT_MIPS_MB=0`. Medir folga, recusas e travadas.
