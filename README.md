# Sant-VI · engenharia

Esta branch guarda os planos, relatórios, análises, evidências e scripts da engenharia do Sant-VI, copiados de `S:\Sant-VI-dev` em 13/12/2026. Os caminhos são os mesmos de lá. O código do runtime está nas branches `main` e `sant/*`.

Pontos de entrada:

- `engenharia/PLANO-DESEMPENHO.md`: o plano de desempenho em vigor.
- `engenharia/campanha-30/`: a bateria de jogo de 13/12 (relatório, resultados e scripts).
- `engenharia/01-cpu-r2`, `02-pso-r2`, `03a-submissao`: entregas das frentes, com relatórios, checkpoints e pareceres da coordenação.
- `engenharia/investigacao-30/`: as investigações sobre o intervalo de envio e o consolidado.
- `analises/`: diagnósticos, como o de GPU de 12/12 e a análise dos repositórios Mothercore e Clancy.

## O que não está aqui

- arquivos do jogo, dumps, saves, caches de shader e de pipeline, blobs e capturas de tela;
- material do SDK privado (a pasta `engenharia/investigacao-30/sdk-privado` e notas derivadas dele);
- executáveis, builds (`target*`), instaladores, downloads e o cache do Cargo;
- cópias de repositórios de terceiros (Vodka, Clancy, LarpCity e outros) e as cópias de trabalho do código (`src`), que estão nas branches de código;
- registros brutos das partidas (`logs`, `resultados`, `sessoes`) e arquivos de texto acima de 3 MiB.

Regra do projeto: nunca reduzir qualidade gráfica ou resolução, nem para diagnóstico.
