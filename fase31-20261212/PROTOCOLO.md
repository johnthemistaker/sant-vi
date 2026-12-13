# Sant-VI 3.1 | Validação futura

Revisão 97d2813. A opção de uso continua em C:\Sant-VI-dev\manual-eab701c. A cópia Validar permanece em S, sem associação ao Vereda, sem partida agendada e sem alterações no C. Os comandos de jogo abaixo são para uso posterior do João ou para uma janela de uso exclusivo expressamente autorizada. O script sem parâmetros só faz conferências offline.

## Instalação isolada

1. Copiar a pasta Validar inteira para uma **nova** pasta C:\Sant-VI-dev\Validar-97d2813. Não misturar com nenhuma versão anterior. O conteúdo inclui dados de jogo privados e deve permanecer local. O ensaio exige o Python 3.12 instalado no C com NumPy e Pillow, Windows PowerShell 7 (pwsh), a instalação do título original e os hashes de referência DRS. OpenCV, telemetria NVML do 04 e a fila de trabalho acompanham o kit. Não há dependência de S ou D na execução local.
2. Abrir PowerShell 7 comum nessa pasta. Verificar o kit com `./Validar.ps1`. O modo offline confere o manifesto, DRS, save de bancada, planos, 104 fotos de referência e o replay visual simulado. Não invoca o coletor nem o host. Não iniciar o executável vodka diretamente.
3. Para uma partida manual isolada, `./Validar.ps1 -Modo Manual -Braco B`. Não há pilotagem nesse modo. Usa o save do teste urbano, não o progresso atual. Cada execução usa uma nova cópia. Não há sincronização de progresso com o perfil pessoal. Saída e temporários ficam em sessoes. O watchdog manual limita a 4 h. Não encerrar a janela da fila durante o jogo.
4. Para uma única passagem automatizada, `./Validar.ps1 -Modo Replay -Braco B`. Deixar o jogo em primeiro plano. O replay só envia comandos com a janela correta, registra os comandos aplicados, limita as correções de câmera e libera as teclas no encerramento. Ele pode falhar por trânsito, perda de foco, outro ponto de partida ou anomalia visual. Não prolonga a sessão com tentativas infinitas. Limite de 820 s por processo e de 340 s a partir do início do percurso. Nenhum desses comandos de jogo foi executado nesta entrega.
5. A verificação anterior à cópia exige mais de 9 GiB livres no C. Reserve também espaço para os arquivos das próximas passagens. Cada uma retém cerca de 2,2 GiB iniciais, além dos logs e, em Trace, da timeline. O supervisor verifica o disco, inatividade de log por 240 s e encerramento de processo. Abaixo de 2 GiB solicita fechamento, e após 18 s ou abaixo de 1 GiB força o encerramento do grupo. Se o DRS divergir, interromper sem editar o driver.

## Braços

| Opção | O que varia |
|---|---|
| A | eab701c com o perfil de telemetria 04 |
| B0 | 97d2813 com todas as chaves novas desligadas |
| B | 97d2813 com LARP_S31_REFILL=1. Primeira candidata |
| CPU | B mais LARP_S31_WATCH_BATCH=1 |
| Trace | B com Timeline V2, FIRST_USE, PASSES e SUBMIT_US=2000. Só para diagnóstico, fora do A/B de desempenho |

Todas as opções usam Series X a 40 FPS de limite, 1080p e DLSS Quality K a 1280 × 720, RT, Full, luz alta e reflexos médios. Mantêm COPY_ORDER e WATCH_SWEEP, páginas staged, RT_INDEXED, alias tiled e bloco superior de 64 MiB. FG, RR, família especulativa, bindings em grupo, índice de feed, escrita direta, detiling e compactação continuam desligados. O S31_FIT e o S31_COPY_ISLANDS permanecem fora dos braços por regressões observadas. O atalho 04 de uso não foi modificado.

## Protocolo mínimo

- Fazer um par A/B. Inverter a ordem em B/A antes de inferir um efeito. Se houver margem para apenas uma passagem, escolher B e registrar como observação individual. Usar B0 para separar o custo do binário da política. Isolar CPU só depois da paridade entre A e B. Nunca executar dois jogos em paralelo.
- Separar a primeira carga das reaberturas. Cada braço extrai uma cópia limpa do cache arquivado de replay08, acrescenta o mesmo diário congelado depois da partida 04 e usa os 19 arquivos data verificados contra o início da 07. O diário conserva a época da amostra deliberadamente, apenas nas cópias do teste. Os SHA-256 de inicio.json devem coincidir. Os caches globais do driver não são limpos. Mudanças de driver ou de perfil invalidam o par.
- Aguardam-se DLSS e carga estável. O cais e o menu ficam fora da média. A aproximação engloba a passagem no estacionamento e na oficina e é apresentada à parte. A travessia exige caixa elétrica, palmeiras, NW 3rd Ave, pilares e curva de saída na sequência, deslocamento visual, streaming e ausência de lacuna na série de Present. Uma imagem imóvel durante uma travada continua contando no tempo entre os marcos. Trânsito, bloqueio, foco perdido ou cena errada invalidam o braço para comparação. A janela de drenagem de 7 s no fim não entra na média. Não recortar quadros lentos.
- O replay grava route.jsonl, route-result.json, capturas e medicao.json em cada logs. Comparar FPS por contagem/tempo total, p50/p95/p99, máximo e pausas estritas >100, >500 e >1000 ms separadas pela presença de espera registrada. Conferir DLSS, tempo de entrada, fila gráfica, notSent e ExecuteCommandLists em gpu-blocos.csv e play.err, potência, clock, atividade, VRAM global, orçamento local DXGI, mediana, pico e tempo acima da meta. Validar visualmente marcos semelhantes, inclusive sombras, reflexos, água, vegetação, distância, mips e RT. Rejeitar perdas visuais, falha de dispositivo, descartes ou telemetria incompleta.
- Trace gera eventos gpu_zone 31, 32 e 33 dos pares listados no relatório. O leitor offline `python -B suporte/trace.py caminho_da_pasta_logs` exige a saída gravada, calcula o tempo pelos ticks e pela frequência da fila, e lista primeiras demandas, criações e tempos de submissão. Excluir traços truncados ou com eventos perdidos. No caminho síncrono o último tempo acaba antes da chamada ao driver. Não confundir esse campo com o envio assíncrono. As leituras de GPU são por par de programas, sem separação de todos os estados gráficos.
- Investigar adicionalmente uma rua não usada no aprendizado com trajeto manual confirmado. Manter o mesmo estado inicial e a mesma hora, câmera e condições possíveis. A amostra 04 não tinha marcos suficientes para essa comparação. Nenhuma aprovação de promoção é automática.

## Retorno

Sair pelo jogo e conservar os logs privados. O braço A do kit é o controle do ensaio. Para voltar ao uso habitual, basta usar a instalação manual anterior já existente no C. Não copiar caches, saves, manifestos ou diário entre perfis. A parte de código pode ser desfeita em árvore limpa com a série de commits ou com patches/changes.patch em sentido inverso.
