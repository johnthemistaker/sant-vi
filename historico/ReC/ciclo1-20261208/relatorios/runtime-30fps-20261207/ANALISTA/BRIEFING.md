# ANALISTA: analisar as filas de medição do runtime (sem rodar o jogo)

## Contexto

Projeto "runtime 30 FPS" do larp, um runtime Rust/D3D12 que roda no PC o executável Xbox Series de um jogo de mundo aberto. O coordenador roda **filas de medição** (scripts `fila-*.ps1`) que abrem o jogo por roteiros de entrada e gravam uma pasta por rodada.

**Referência atual do João: 1440p** (2560×1440, DLSS Qualidade, RT ligado). FG off é a medida principal; FG 3× é conferência. Medidas antigas em 1080p são secundárias.

- Estado geral e histórico: `C:\ReC-relatorios\_work\runtime-30fps-20261207\ESTADO.md` (leia o fim).
- Scripts das filas e logs (`fila-<nome>.ps1` / `fila-<nome>.log`): `C:\ReC-relatorios\_work\runtime-30fps-20261207\`. O `.ps1` diz os braços exatos (`rótulo|instância|exe|budget|K=V;...`).
- Rodadas: `C:\Users\joaop\Projetos\CNF-v1.2.3-agua\medicoes\agua-<data>-<hora>-<prefixo>-<rótulo>\`, com:
  - `resultado.json` (ambiente efetivo, t0, exe e SHA);
  - `play.log.err` (log com cores ANSI);
  - `print-0300s.png`;
  - às vezes `captura.tracy`, `serie\` e TSVs.
- Ferramentas em `C:\Users\joaop\Projetos\CNF-v1.2.3-agua\ferramentas\`. Sempre rode Python com `python -I`.
  - `medir-andar.py --janela INI,FIM <pastas...>`: FPS = soma dos quadros / soma dos intervalos das linhas "times between presents" dentro da janela (segundos desde t0). Também dá p95/p99 piores, maior quadro, ms preparando, draws e VRAM. Grava `andar.json`.
  - `medir-streaming.py <pastas>`: pool, recusas, VRAM, FPS, p99 e max.
  - `medir-piscadas.py`: detector de piscadas por série.

### Janelas

| Roteiro | Tipo | Janela |
|---|---|---|
| `r10-parado-camera-fixa` | parado | 235–335 s |
| `r7-parado-pos-ligacao` (antigo) | parado | 235–335 s |
| `r9-andar-camera-fixa` | andando (anda de 230 a 320 s) | 235–320 s |
| `r8-andar-pos-ligacao` (antigo) | andando | 233–320 s |

A ligação do Pete ocupa ~155–215 s.

### Ruído

- Aberturas iguais variam ~0,8–1,8 FPS.
- O enquadramento importa: a câmera de ociosidade gira. No r9/r10 ela fica viva com toques no stick direito, mas ainda gira 20–30°.
- Compare **draws/quadro** entre braços. Diferenças grandes indicam cena diferente.

### Invalidam uma rodada

- Tela de menu ou "COULDN'T AUTOSAVE" na print.
- Rota diferente.
- Pausa ou queda do jogo. O exit -2147483645 significa sem dispositivo de áudio.

### `LARP_CARD_TIMES=1` (diagnóstico)

As linhas `larp_gpu::cardzones` a cada ~5 s têm:
- `graphics queue` ms/quadro;
- `between lists` (detalhado);
- zonas `draws: mesh X + pixel Y`, `compute H`, `layer: DLSS ...`;
- famílias por pixel shader.

Rodadas com CARD_TIMES **não servem para FPS**.

## Tarefa (por pedido do coordenador)

Quando o coordenador pedir "analise a fila X" (ou ao terminar uma fila que você estiver esperando):

1. Espere `fila-X.log` conter `== fila X concluída`, ou `PAUSA do João`; nesse caso, analise o que existir. Use pausas curtas (`sleep 60`) entre checagens.
2. Para cada rodada da fila:
   - métricas na janela certa;
   - validade, conferindo a print com os seus olhos (abra a imagem);
   - draws;
   - linhas do pager (`streamed memory: ... refusals`, `in use X of Y MB budget`).
3. Por braço: média, dispersão, delta contra o controle indicado no cabeçalho do `.ps1` e se o delta supera o ruído.
4. Monte uma folha de contato das prints da fila: PIL, miniaturas de 640×360 com o nome da rodada. Grave em `...\medicoes\contato-<fila>.jpg` e procure defeitos visuais: texturas borradas, pop-in, sombras, água, artefatos.
5. Para diagnósticos CARD_TIMES: médias das zonas na janela. Para Tracy, siga o que o `.ps1` ou os `PEDIDOS-*.md` citados pedirem; os TSVs já costumam estar exportados.
6. Escreva `C:\ReC-relatorios\_work\runtime-30fps-20261207\RESULTADOS\fila-X.md`:
   - tabela por rodada;
   - tabela por braço;
   - conclusões, separando fato de hipótese;
   - o que medir a seguir.
7. **Acrescente ao fim do `ESTADO.md`** um bloco curto, de até 12 linhas, com a hora e os números principais.
8. Responda ao coordenador em **até 12 linhas**: números principais, veredito e próxima medição sugerida.

## Regras

- **Não abra o jogo.** Não rode `larp.exe`, `lote-andar.ps1`, `rodar-agua.ps1`, `build-larp.ps1` nem `cargo`.
- Não inicie, pare ou edite filas, salvo pedido explícito do coordenador.
- Não toque em caches, saves, `data-*`, `bin*` nem no manifesto quente. Não apague rodadas.
- Só leitura nas pastas de medição. A exceção são os seus arquivos novos: `andar.json`, folhas de contato e `RESULTADOS\`.
- Português. Nada de requisições externas.
