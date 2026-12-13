## Construção e decisões

A base congelada é Vodka v0.6.1, commit a3afc7a. A revisão Sant-VI ee54fe974ca3eb346156694cc12403431a305fd4 tem nove commits, reproduzíveis em patches. O SHA-256 da release é 9577830a5ac017ab9a662acf9e0877a8141b9cdf1ef4bcb04411eda02480a6dd. A migração foi mantida pelo conjunto da preparação, estabilidade de cauda e memória observadas. Não isolei uma vantagem do código original da tag sozinho.

* O comparativo local entre [0.6.0 e 0.6.1](evidence/v061.diff) cobre 21 arquivos. Foram preservadas as correções visuais da linhagem, inclusive a restauração da iluminação da boate, as proteções de alias e o fluxo de RT. Foram examinados também LarpCity 0992f55, com verificação de pacotes e diagnósticos de cópia, Clancy a614cb1, com mudanças de controles e micromapas em placas anteriores à RTX 40, e Vodka f6e2b6c após a tag. Nenhum desses diferenciais demonstrou nesta placa uma razão para trocar a referência de teste.
* O seletor une identidades exatas de base e quad, histórico de uso local e todos os compute do catálogo. Lê as descrições e os contêineres de shader, materializa os objetos nativos e espera antes de liberar a entrada do menu. Não considera um blob pronto para desenho. A fila tem seis workers durante a preparação e dois no mundo. A demanda pode promover uma criação, tentar de novo depois de falha especulativa e obter progresso mesmo sem workers. A política preserva objetos enquanto houver RAM. O limite interno de VRAM permanece em orçamento menos 1/16. Atingir esse limite não zera o catálogo. A proteção de RAM permanece.
* Foram preparadas 25.753 de 25.985 traduções em 271 s. O preparador ignorou 232. A primeira materialização em f923228 levou 1.137,39 s até a liberação do menu. Os pacotes usam o cache privado já preparado. Uma mudança de driver ou limpeza pode devolver custo substancial à abertura. Foram preservados os manifestos de descrição, sem importar blobs de driver ou traduções VSH1 da 0.5.2.
* A seleção inicial de 3.742 pares chegou a 3.827 com o histórico e a 3.860 com a rua. As seis identidades novas fora do índice usado na última expansão estão em [learn-street.json](evidence/learn-street.json), incluindo 6a213cfb. Quantidade de pares no plano, descrições encontradas e objetos únicos prontos são contagens distintas. Descrições repetidas, compute e histórico local ampliam ou deduplicam o trabalho.
* Foram preservados os seis leitores de posição FP32, as páginas de descritores preparadas em etapas e o relógio de 30/40/60. A revisão corrigiu a janela mista GPU/CPU, barreiras UAV e marcação de escrita de RT mesmo em saídas antecipadas. A telemetria liga as fases anteriores ao envio à submissão sem antecipar a reciclagem dos recursos. Mantive as dependências de fila, as esperas do pipeline e da variante quad. Desativei a adaptação de detalhe por pressão e o pager elástico. Não habilitei antecipação de submit, mesclagem experimental de barreiras ou desvio de espera.
* A parte de segregação de #5692 já está na base para tiles fixos de RT em heaps de 4 MiB. A realocação de chunks vivos não entrou. Recriá-los já havia aumentado o custo do teste anterior de 3,50 para 7,56 ms. Esse resultado é de bancada. O teste de compactação abaixo é de texturas.

## Cais e estacionamento, carga leve

Resultados de janelas de cerca de um minuto, com apenas 10,7 s de comandos direcionais programados. As cenas diferem. Servem para triagem. A [matriz](evidence/matrix.json) guarda as amostras e a configuração de cada braço. Os pares do diagnóstico com e sem tiles partiram do mesmo cache na mesma release.

| Configuração | FPS | p95 / p99 ms | >100 / >500 / >1.000 ms | DXGI mediana / pico MiB |
|---|---:|---:|---:|---:|
| Controle c04efd1 quente | 26,48 | 46,17 / 64,49 | 6 / 1 / 1 | 6.779,5 / 6.801 |
| 32 MiB sem tiles | 27,65 | 42,77 / 48,36 | 0 / 0 / 0 | 7.404 / 7.418 |
| 32 MiB com tiles | 23,50 | 55,22 / 63,36 | 1 / 1 / 0 | 6.627 / 6.691 |
| 64 MiB com tiles | 28,98 | 39,39 / 43,11 | 0 / 0 / 0 | 6.631,5 / 6.636 |
| 128 MiB com tiles | 28,65 | 41,01 / 46,41 | 0 / 0 / 0 | 6.715,5 / 6.721 |
| Escrita direta | 28,86 | 40,00 / 44,77 | 0 / 0 / 0 | 6.527,5 / 6.590 |
| Detiling BC na GPU | 21,11 | 54,52 / 68,86 | 4 / 4 / 2 | 6.751 / 6.797 |
| Compactação de texturas | 25,78 | 42,06 / 47,70 | 1 / 1 / 1 | 6.485,5 / 6.589 |

O pool de alias caiu de 1.217 para 388 MiB. A mediana de uso local DXGI caiu 777 MiB entre os dois braços de 32 MiB. As seis amostras acima do orçamento passaram a zero em seis. É evidência de redução líquida observada no processo neste cenário. Não se deve aplicar esse delta a toda a cidade. O bloco de 64 MiB em combinação com tiles apresentou boa cauda e pico inferior ao de 128. O tamanho de bloco não altera resolução ou nível de mip.

A via opcional de escrita direta do heap alimentado foi exercitada. Chegou a 67,98% das faixas no último bloco observado. Mantive a cópia convencional para esse heap, sem alterar o uso nativo de GPU_UPLOAD nas demais estruturas. O detiling e a compactação sofreram 5,51 s e 4,43 s de espera de pipeline. Não há estimativa causal do custo isolado desses recursos nem uma prova de equivalência pixel a pixel. Ficaram desligados.
