# Sant-VI NG: segunda geração

Esta é a segunda geração do Sant-VI, sobre uma base derivada da CNF (larp). A pasta foi criada em 05/12/2026.

- **Primeira geração:** as versões 1.0–3.8 foram arquivadas em 06/12/2026 (lote F) em `D:\Sant-VI-Arquivo`, com o mapa no `LEIA-ME.md` da raiz. Elas não são mais testadas.
- **Numeração:** não haverá versão 3.9. A primeira versão numerada da NG ("Sant-VI 1.0" da 2ª geração) só sai com o OK do João.
- **Por enquanto:** a **Candidata 2 (C2)**, `pacotes\ng-c2-b68233be6`, está em validação. O roteiro está em `LEIA-ME-CANDIDATA-2.md`, e a coordenação em `C:\ReC-relatorios\_work\sant-vi-ng-c2-impl-20261206\`. A **Candidata 1 (C1)** é a referência de comparação. A tabela abaixo é da rodada C1.

O relatório completo da rodada (o que mudou, testes, desempenho, rollback e próximos passos) está em `C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205\RELATORIO-CANDIDATA-1.md`.

## Para jogar

Nesta pasta, nesta ordem, num terminal **sem** "Executar como administrador":

| Comando | O que faz |
|---|---|
| `1-testar-coletor.cmd` | Testa o PresentMon da NVIDIA (~1 min). Abre uma janela pequena de teste, que não é o jogo. **Aceite o UAC**: só esse coletor pede elevação. O resultado esperado é `APROVADO` |
| `2-jogar-sant-vi-ng-c1.cmd` | **A Candidata 1.** Pausa a fila pesada, espera a trava liberar e abre o jogo. Aceite o UAC do PresentMon. **Ctrl+Shift+F7** no início da direção e **Ctrl+Shift+F8** no fim do trecho, com a janela do jogo em foco |
| ~~`3-jogar-sant-vi-ng-baseline.cmd`~~ | Arquivado em 06/12, junto com o pacote e o cache do baseline `5302f7e`, em `D:\Sant-VI-Arquivo\NG\`. Na C2, o controle é o braço `controle` do próprio pacote C2 |
| `4-liberar-fila.cmd` | Libera a fila pesada quando você terminar as partidas do dia |
| `opcional-jogar-sant-vi-ng-c1-diagnostico.cmd` | Só quando for pedido. Usa o executável diag e um cache próprio, então a primeira abertura pode demorar |

**Configuração fixada pelos comandos** (o launcher limpa qualquer `LARP_*` herdado e confere no fim o que o runtime ativou):
- Series S, 1280×720 interno → 1920×1080 de saída, DLSS Quality;
- RT por hardware (DXR); FG e Reflex desligados;
- `LARP_DSTORAGE_CACHE_GB=4`;
- perfil NVIDIA original: o 0x001ABC0F é conferido, nunca alterado.

## Onde ficam os resultados

- **Pasta de cada partida:** `medicoes\<braço>-<modo>-<data>\`, por exemplo `medicoes\c1-leve-20261205-…`. Arquivos:
  - `resumo.txt`: FPS do trecho F7–F8 e da sessão, percentis, 1%/0,1% low, travadas por minuto e a validade da comparação;
  - `config.json`: pedido × efetivo, executável e hashes;
  - `play.log`: o log do runtime;
  - `frames.txt` (quadros internos pós-Present), `presentmon.csv`, `contadores.csv` (CPU, RAM e disco), `nvidia-smi.csv` e `marcos.csv`;
  - `intocados.txt`: hashes dos saves originais e do perfil NVIDIA, antes e depois.
- **Partidas técnicas, sem gameplay:**
  - `c1-leve-20261205-154326-897`, `-155819-677` e `-160636-878`: boots de fumaça da frente A, com o executável dela;
  - `c1-leve-20261205-162723-287`: boot técnico da C1 no menu, feito pelo coordenador;
  - `teste-coletor-*`: testes do coletor.

## O que há em cada pasta

| Pasta | O que é |
|---|---|
| `repo` | Repositório git da NG, branch `local/ng-base` (worktree principal). Tags: `local-ng-importacao-srczip` (o `src.zip` da CNF, byte a byte), `local-ng-baseline-1` (`5302f7e`) e `local-ng-c1-candidata-1` (`8edb28c`) |
| `frentes-c2\*` | Worktrees das frentes da C2 (`local/ng-c2-*`). A integração está em `frentes-c2\I2` (`local/ng-c2`, `b68233b`) |
| `frentes\A` … `frentes\E` | Arquivados em 06/12, em `D:\Sant-VI-Arquivo\NG\frentes\<X>.zip`. As branches `local/ng-c1-A` … `E` continuam no `repo` |
| `frentes\I` | Worktree de integração, branch `local/ng-c1`: a candidata. Tem o `target` limpo de onde saiu o pacote |
| `pacotes\ng-c1-8edb28cf8` | **Pacote da C1:** `bin\` (release), `bin-diag\`, `BUILD.txt` e `MANIFESTO.sha256`. Não edite |
| `pacotes\ng-c2-b68233be6` | **Pacote da C2** (em validação). Não edite |
| `pacotes\baseline-local-5302f7e`, `frente-B-c1`, `ng-c2-7b0cc8f2e` | Arquivados em 06/12 em `D:\Sant-VI-Arquivo\NG\pacotes\`, junto com os caches deles |
| `ferramentas` | Launcher, coletores e pós-processador: cópia conferida de `ng/ferramentas` do commit da C1 (`ORIGEM.txt`). **Não edite aqui:** mude no repositório e copie de novo |
| `dados\saves-base` | Cópia controlada dos saves, com manifesto. Cada partida recebe a própria cópia em `dados\partidas\<partida>`; os saves originais nunca são escritos |
| `dados\cache\<identidade>` | Caches do runtime por executável, adaptador e modo. `8edb28cf862f-7C1283884EDB-series-s-leve` é da C1, aquecido por cópia do controle de 05/12, e é a semente somente leitura da C2. Os caches da C2 ficam em `dados\c2-b68233be6` e `c2-*`. **Não apague** |
| `dados\boots\B-1` … `B-5` | Dados dos boots de inicialização da frente B |
| `procedencia` | `src.zip` e `larp.zip` originais da CNF atualizada. O executável que veio no `larp.zip` **não** é executado |
| ~~`target`~~ | O target compartilhado foi arquivado em 06/12. Cada frente usa o próprio target |

## Regras

- **Referências:** a CNF original (`C:\Users\joaop\Projetos\CNF-referencia`) continua como estava. A 1ª geração está no arquivo e pode ser trazida de volta com `ferramentas\restaurar-versao-arquivada.py`, na raiz do Sant-VI.
- **Fila pesada:** build, testes de GPU e boots passam pela fila da rodada (`C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205\fila-pesada.ps1`), com target próprio por worktree (`-TargetDir`). Os comandos de jogar pausam a fila.
- **Caches:** cada executável tem a própria identidade. Não copie caches entre identidades para comparações pareadas sem registrar. O runtime valida chaves e formatos e recompila o que não serve.
- **Commits:** só locais, em branches `local/*`, com autor `john <local@localhost>`. Sem push.
