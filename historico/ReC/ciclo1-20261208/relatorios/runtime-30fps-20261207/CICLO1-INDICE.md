# Índice do ciclo 1 · 08/12/2026

O C: continua sendo a cópia principal. O bundle e a cópia em `D:\ReC\ciclo1-20261208\` serão produzidos pelo script de preservação quando o coordenador o chamar. O candidato escolhido é `local/ciclo1-candidato` (`aae4e6e`), com o pacote congelado de `bin-r2c` em `bin-ciclo1`.

## Lançamento

- `ciclo1.json` aponta para `bin-ciclo1`, com SHA-256 do binário medido e ambiente do r2c. O orçamento final vem da validação de fechamento. `LARP_CACHE_DIR=null` usa `Larp-teste\cache`. A alternativa medida para o tradutor é `CNF-v1.2.4\cache-tr`. O lançamento conserva Series S e o save real `Larp-teste\data`, com `7952987A\settings.ini` em 1440p, DLSS Qualidade e FG 3×. [Lançador](/C:/Users/joaop/Projetos/CNF-v1.2.4/JOGAR-CICLO1-1440-FG3.cmd) · [Script](/C:/Users/joaop/Projetos/CNF-v1.2.4/ferramentas/jogar-ciclo1.ps1) · [Config](/C:/Users/joaop/Projetos/CNF-v1.2.4/ferramentas/ciclo1.json)
- `-Seco` mostra os parâmetros e o hash do ambiente. A chave do armazém segue o harness v2: SHA-256 do EXE e hash do JSON de variáveis em ordem ordinal, na subpasta identificada pelo hash do caminho `blobs-*`. O aquecimento precisa usar o path real `LARP_DATA_DIR`, o cache, o orçamento e os demais argumentos do lançamento. A chave obtida com a junção do harness não vale automaticamente para a partida. Com `cache-tr`, a conferência usa o manifesto do armazém ou `manifestoIdentidade` na config.
- A partida verifica o SHA, pausa as filas, confere a trava e guarda cinco backups datados do save. No cache compartilhado, o manifesto mestre volta no encerramento. Logs em `CNF-v1.2.4\medicoes\ciclo1-*`. [Manifesto mestre](/C:/Users/joaop/Projetos/CNF-v1.2.4/evidencias/manifesto-do-joao/warm-manifest-v1.bin)
- A escolha exige ganho acima do ruído em 1440p, sem piora de p99 ou travadas, sem regressão visual e sem risco de estabilidade em aberto. Tradutor exige ganho e paridade visual. Orçamento depende da folga de VRAM com FG 3×. O PIX foi interrompido, e o protótipo fica como referência. [Fechamento](/C:/ReC-relatorios/_work/runtime-30fps-20261207/FECHAMENTO.md) · [Estado](/C:/ReC-relatorios/_work/runtime-30fps-20261207/ESTADO.md) · [PIX e benchmark](/C:/ReC-relatorios/_work/runtime-30fps-20261207/V126/BENCH.md)

## Binários, relatórios e medições

- Binários em `CNF-v1.2.4\Larp-teste`: `bin` é o lançador oficial atual; `bin-v125` e `bin-v126rc1` são referências; `bin-r1c`, `bin-r1d`, `bin-r2c`, `bin-r2d`, `bin-tracy3` e `bin-sombra` são variantes anteriores. V126 usa `bin-v126`, `bin-v126pr2253`, `bin-v126pr2335`, `bin-v126pr2346`, `bin-v126pr3326`, `bin-v126prs`, `bin-v126tr`, `bin-v126async`, `bin-v126sh` e `bin-v126bench`. `bin-ciclo1` é cópia verificada dos 259 arquivos de `bin-r2c`, sem recompilação. [Instância](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste) · [Mapas e hashes V126](/C:/ReC-relatorios/_work/runtime-30fps-20261207/V126/RESUMO.txt)
- [Runtime 30 FPS](/C:/ReC-relatorios/_work/runtime-30fps-20261207) · [Otimização](/C:/ReC-relatorios/_work/otimizacao-20261207) · [Sombras](/C:/ReC-relatorios/_work/sombras-20261207) · [Margem da água](/C:/ReC-relatorios/_work/agua-margem-20261207)
- [Resultados consolidados](/C:/ReC-relatorios/_work/runtime-30fps-20261207/RESULTADOS) · [Porte e PRs](/C:/ReC-relatorios/_work/runtime-30fps-20261207/V126/PORTE.md) · [Medições originais](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes) · [Roteiros](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros)

## Decisão de fechamento

O coordenador escolheu r2c pelas cerca de 30 rodadas sem erro, pelos ganhos de 15% em 1080p e cerca de 4% em 1440p parado, e pelo preparo de CPU de 7,0 para 3,4 ms. V126, PRs, R2d, TR e SH ficam preservados para o ciclo 2. O pacote selecionado conserva as chaves da pilha medida e a qualidade do João.

A fila 1440 concluiu as medições e restaurou o manifesto em 08/12 às 04:33. O mapa, R2d, V126 e TR foram cancelados antes de rodar no fechamento antecipado. R3 e R1d foram canceladas durante a espera, com as medições de CPU adiadas. [1440](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-1440.log)

| Fila cancelada | Script | Registro |
| --- | --- | --- |
| mapa | [fila-mapa.ps1](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-mapa.ps1) | [log](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-mapa.log) |
| r3 | [fila-r3.ps1](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-r3.ps1) | [log](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-r3.log) |
| r1d | [fila-r1d.ps1](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-r1d.ps1) | [log](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-r1d.log) |
| r2d | [fila-r2d.ps1](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-r2d.ps1) | [log](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-r2d.log) |
| v126 | [fila-v126.ps1](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-v126.ps1) | [log](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-v126.log) |
| tr | [fila-tr.ps1](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-tr.ps1) | [log](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-tr.log) |

## Arquivo em D:

| Destino relativo | Conteúdo |
| --- | --- |
| `larp-ciclo1.bundle` | Branches e tags locais do ciclo. O script executa `git bundle verify` e confere as referências contra o snapshot. |
| `REFERENCIAS.csv` e `SHA256-ARQUIVOS.csv` | Manifestos de refs e inventário de cópias com bytes, SHA-256 e origem. Uma origem opcional ausente aparece em `ORIGENS-AUSENTES.txt`. |
| `relatorios/` | As quatro pastas de relatório, incluindo `RESULTADOS` de runtime. |
| `ferramentas/`, `roteiros/`, `manifestos/` | Ferramentas e insumos de `CNF-v1.2.3-agua`, com o armazém de manifestos quando presente. |
| `medicoes/` e `lancador/` | Resultados JSON e prints das raízes de medição, além de CMD, script e config vigentes na hora da cópia. |

Worktrees, targets, binários de relatório, `play.log*`, `.tracy`, `.wpix`, saves pessoais e o instalador PIX ficam fora da cópia. Alterações de worktree sem commit permanecem no C:. O script só publica a pasta final depois de verificar tamanho e SHA-256 das cópias. [Preservação](/C:/ReC-relatorios/_work/runtime-30fps-20261207/preservar-ciclo1.ps1)

## Branches e tags

Snapshot de orientação. O script resolve novamente as branches no momento da chamada e inclui `local/ciclo1-*` que existirem naquela hora.

| Branch | HEAD visto | Tag prevista | Conteúdo |
| --- | --- | --- | --- |
| `local/agua-margem-base` | `eb85fe3` | `ciclo1/agua-margem-base` | Base local da margem da água. |
| `local/agua-margem-diag` | `2b62de6` | `ciclo1/agua-margem-diag` | Auditoria e reversão experimental da margem da água. |
| `local/otim-p1` | `5bf5974` | `ciclo1/otim-p1` | Backports GPU e streaming. |
| `local/otim-p2` | `ce09344` | `ciclo1/otim-p2` | Preparo e sinal da COPY. |
| `local/otim-p3` | `98bc17c` | `ciclo1/otim-p3` | Heaps de backing para tiles. |
| `local/otim-p4` | `101b539` | `ciclo1/otim-p4` | Limite de janelas mapeadas. |
| `local/otim-p5` | `703a343` | `ciclo1/otim-p5` | Pilha de GPU e VEC_SMEM. |
| `local/otim-v124` | `3171927` | `ciclo1/otim-v124` | Pilha P5 portada para v1.2.4. |
| `local/runtime-r1` | `dc95acd` | `ciclo1/runtime-r1` | Primeiro corte de CPU e bind. |
| `local/runtime-r1b` | `48ecee0` | `ciclo1/runtime-r1b` | FedHeap, tabelas e draw state. |
| `local/runtime-r1c` | `60b8926` | `ciclo1/runtime-r1c` | Escalonamento, bind e zonas Tracy. |
| `local/runtime-r1d` | `96713f5` | `ciclo1/runtime-r1d` | Amostrador por fase. |
| `local/runtime-r1q` | `a82f062` | `ciclo1/runtime-r1q` | Variante intermediária de fila e bind. |
| `local/runtime-r2` | `a999145` | `ciclo1/runtime-r2` | Primeira pilha DXR. |
| `local/runtime-r2c` | `aae4e6e` | `ciclo1/runtime-r2c` | DXR, dumps e manifesto. |
| `local/runtime-r2d` | `625960a` | `ciclo1/runtime-r2d` | COPY antecipada e listas de setup. |
| `local/runtime-r3a` | `62bafb3` | `ciclo1/runtime-r3a` | Instrumentação das fases de render. |
| `local/runtime-v126` | `9b44f55` | `ciclo1/runtime-v126` | Controle v1.2.6-rc.1 com R2d. |
| `local/runtime-v126-async` | `fe3da1a` | `ciclo1/runtime-v126-async` | Slots async nativos e dependências entre filas. |
| `local/runtime-v126-bench` | `c4858b8` | `ciclo1/runtime-v126-bench` | Gatilho PIX. Preparação de replay interrompida. |
| `local/runtime-v126-sh` | `aa18f07` | `ciclo1/runtime-v126-sh` | Lowering compacto de float opt-in. |
| `local/runtime-v126-tr` | `c443f96` | `ciclo1/runtime-v126-tr` | #3354 e VEC_SMEM. |
| `local/sombra-2586` | `ffc30c5` | `ciclo1/sombra-2586` | Lane pairs de sombra. |
| `local/v126-pr2253` | `19c67b1` | `ciclo1/v126-pr2253` | COPY antecipada e ordem de readbacks. |
| `local/v126-pr2335` | `a89d98c` | `ciclo1/v126-pr2335` | UAV de contadores DXR em VRAM. |
| `local/v126-pr2346` | `0be4519` | `ciclo1/v126-pr2346` | Streaming, heaps e reclaim. |
| `local/v126-pr3326` | `1bf0f72` | `ciclo1/v126-pr3326` | Submissão em grupos e proteção da RC. |
| `local/v126-prs` | `16ddc90` | `ciclo1/v126-prs` | Os quatro PRs de runtime combinados. |
| `local/ciclo1-candidato` | `aae4e6e` | `ciclo1/ciclo1-candidato`, `ciclo1/candidato` | Pilha r2c medida, sobre v1.2.4. |

## Fechamento · 08/12/2026

Candidato congelado de r2c/aae4e6e. O orçamento de 2800 MB chegou ao jogo no r9, mas a execução saiu aos 258,4 s por 0xC0000005 no driver NVIDIA, com 555 MB de folga observada na janela. A condição para testar 2600 não ocorreu. O lançador fica bloqueado para partida. O manifesto de ciclo foi aquecido e guardado, os saves reais conferiram e o manifesto oficial retornou ao SHA mestre. [Provas e print](RESULTADOS/CICLO1-VALIDACAO.md)
