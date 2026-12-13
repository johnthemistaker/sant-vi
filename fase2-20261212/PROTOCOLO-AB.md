# Sant-VI Fase 2 · Protocolo privado de A/B

A referência é a [seção 7 do guia](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/GUIA-SANT-VI-3ebf188-TRES-PARTIDAS.md#7-ab-para-a-próxima-etapa--proposta-sem-execução-nesta-auditoria). A base dos atalhos 01, 02 e 03 é DLSS Quality, preset K, com FrameGen desligado. O modo seco dos 29 atalhos foi conferido em [dry.json](evidence/dry.json). As duas sessões A30 com XeSS e a passagem com pedido de XeFG 2× anteriores à correção devem ficar fora dos pares desta base.

## Como iniciar quando chegar a hora

Abra [AB](C:/Sant-VI-dev/fase2-20261212/AB) com a conta normal do Windows. Use os arquivos CMD. O executável avulso não carrega este perfil. A janela do atalho deve permanecer aberta até a saída e a conferência final. Use um dispositivo de áudio funcional, mantenha a máquina ociosa e feche o Vereda. Se só quiser conferir a configuração, execute o atalho com o argumento `verificar` ou use `reproduzir.ps1 Seco`. O script PowerShell de partida exige `-Jogar` para permitir o processo real.

| Atalho | Pergunta |
|---|---|
| [01 A · Controle 30](C:/Sant-VI-dev/fase2-20261212/AB/01%20A%20-%20Controle%2030.cmd) | Referência binária 3ebf188, mesmo save e imagem inicial |
| [02 B · Fase 2 30](C:/Sant-VI-dev/fase2-20261212/AB/02%20B%20-%20Fase%202%2030.cmd) | Resultado do conjunto seguro a 30 FPS |
| [03 B · Fase 2 40](C:/Sant-VI-dev/fase2-20261212/AB/03%20B%20-%20Fase%202%2040.cmd) | Só muda LARP_FRAME_RATE para 40 em relação a 02 |
| [04–29 · Opções](C:/Sant-VI-dev/fase2-20261212/AB/opcoes) | Ensaios controlados da tabela abaixo |

O perfil está no [manifesto](C:/Sant-VI-dev/fase2-20261212/AB/candidata/manifest.json). A configuração efetiva vem de `common`, seguida de `controle` ou `candidata`, seguida dos ajustes de `profiles`. Um valor nulo remove a variável. `{base}` é a pasta do braço, `{run}` é a sessão privada. O campo `shortcuts` mapeia o nome exato de cada CMD. O manifesto e os hashes estão fixados. Use os perfis prontos para manter a auditoria válida.

## Estado inicial e isolamento

- A imagem inicial é o conjunto pós-R4, com 29.693 arquivos de cache e 19 de dados. O [inventário](C:/Sant-VI-dev/fase2-20261212/AB/estado.json) fixa nome, tamanho e SHA-256 dos 29.712 arquivos. O original está em `C:\Sant-VI-dev\runtime-20261211\partida` e é apenas fonte de leitura. A semente original também integra cada pacote. As listas de criação, histórico, variantes quad, cache de DirectStorage, blobs e traduções estão incluídos.
- O modo seco confere pacotes, título, bibliotecas, perfil NVAPI e principais arquivos mutáveis. A auditoria independente compara o conjunto completo. Na partida real o launcher reserva a fila, cria uma pasta inédita em [sessoes](C:/Sant-VI-dev/fase2-20261212/sessoes), copia e valida todos os bytes antes da execução. Qualquer divergência interrompe o lançamento. Não há links físicos entre os braços, junções nem atualização da referência. O programa só recebe as pastas privadas de dados, cache e temporários. O estado global de SDK, driver e sistema que não puder ser isolado continua sendo um fator de ordem.
- A passagem grava `inicio.json`, `fim.json`, `logs/config.json`, `logs/play.log`, `logs/play.err`, `logs/exit.json` e `logs/delta.json`. Em 09 também solicita `logs/timeline.tsv`. A falta de inventário final ou de log de saída deve ser tratada como encerramento incompleto. Não excluir esses casos da análise.
- Cada execução usa cerca de 2,10 GiB iniciais no C:, além de logs e crescimento. Oito passagens ocupam pelo menos 16,77 GiB antes de considerar a alocação do sistema de arquivos. Não há limpeza automática. Os contrastes seguintes podem exigir arquivamento autorizado. O modo seco não cria cópias nem sessões.
- O controle original não reconhece `LARP_NVPROFILE_READONLY`. O launcher só permite o perfil preexistente de `vodka.exe` em `larp` com valor `0x40000000`, consulta novamente antes da execução e confere os bancos ao sair. A lógica de 3ebf188 não salva o perfil quando o aplicativo e o bit já estão presentes. A candidata também tem o bloqueio interno de escrita na inicialização do dispositivo. Nenhum perfil deve ser editado.

## Ordem de medição

Primeiro use 01 contra 01, em processos separados, para estimar o ruído de A/A. Depois use 01 contra 04 para medir o custo de cronometrar a GPU. Antes de atribuir um efeito ao catálogo, compare 05 contra 02. Compare 01 contra 02 para o efeito conjunto. Faça no mínimo quatro pares por contraste, em ordem AB, BA, AB, BA. Separe o efeito da ordem, medianas e a pior repetição. Amplie a amostra quando a diferença couber na dispersão de A/A.

| Comparar | Variável a isolar |
|---|---|
| 01 × 04 | Tempos de GPU do controle |
| 01 × 21 | Binário e instrumentação estrutural, com seleção e proteções novas desligadas em 21. Não equivale ao A/A |
| 05 × 02 | Seleção direta do catálogo, incluindo criação com blob e retenção |
| 02 × 06, 07 ou 20 | Limite de retenção zero, pré-leitura desligada ou criação antecipada de objetos com blob desligada. Em 06, zero também impede criar antecipadamente a partir de blob |
| 02 × 08, depois 08 × 09 | Custo do log detalhado, depois custo adicional da linha do tempo |
| 02 × 12, 13 ou 14 | Posições RT expandidas, descritores sem páginas ou heaps mixed128, um por vez |
| 02 × 15 ou 16 | Compactação de texturas ou ends64 |
| 02 × 17, 18 ou 19 | Retirada de buffers, agrupamento de descritores ou busca de conflitos |
| 02 × 22 ou 23 | Encaixe em chunks mapeados ou chunks de 1 MiB |
| 02 × 24, 24 × 25, 25 × 26 | Tiles fixos de RT, depois separação da geometria, depois realocação com split já presente |
| 02 × 27, 28 ou 29 | Temporário de stencil, buffers intermediários ou inicialização de alias |
| 02 × 10 | Ambos usam DLSS Quality sem FG. O atalho 10 foi mantido por compatibilidade e equivale a 02. Não usar este par para comparar upscalers |
| 02 × 03, depois 02 × 11 | Pedido de 30 contra 40 e contra 60 FPS no mesmo binário. Confirmar 33,333 / 25,000 / 16,667 ms no log, inclusive depois de transições |

O grupo acima oferece opções de diagnóstico, sem obrigação de percorrê-las todas. Os testes de 40 e 60 ficam separados da decisão de estabilidade a 30. FG e RR permanecem desligados. O FIFO não tem atalho.

## Condições e critérios da seção 7

1. Fixar GPU, driver, perfil, áudio, save, câmera, entrada, clima, horário e rota. Usar Series X, saída 1920 × 1080, DLSS Quality (K) com interno esperado 1280 × 720, texturas Full e orçamento 2800. Conferir os valores aplicados e os eventos de troca de intervalo. Não misturar mudanças de limite, upscaler e runtime.
2. Separar boot, entrada no mundo, travessia densa de pelo menos 120 s, transição com aumento de geometria/RT, retorno, volta aquecida e encerramento. Fixar o intervalo até iniciar a rota. Registrar pausas externas e os marcos, sem apagar travadas. Validar intervalos brutos antes do p99.
3. Esta imagem mede regime pós-treinamento. As capturas R1–R3 orientaram o catálogo. Para generalização reservar outra rota, sem reutilizá-la para escolher chaves. A incidência de PSOs novos exige uma imagem parcial independente de antes da rota, com bytes e histórico verificados. Ela ficou fora deste pacote. Não reconstruir R2 a partir de nomes ou esvaziar caches. Não tratar o driver como frio.
4. Medir boot e travessia separados e somados. Por minuto, registrar pausas acima de 100 ms com e sem PSO e seu tempo total. Para PSO conhecido buscar zero pausas acima de 1 s e informar também criações de 1 s ou mais, chaves, tomadas, descartes e o custo inicial. Conferir no log o número de receitas aceitas. Um arquivo válido não garante 63 acertos.
5. Medir pico DXGI local, compartilhada, orçamento, alvo, blocos devolvidos após retorno, uploads e recriações. Não somar espaço livre de heaps, reserva virtual e DXGI. Se as amostras forem esparsas, usar o termo máximo observado. Rejeitar queda obtida com piora consistente em p95/p99 ou regressão visual. Comparar transparências, reflexos, cabelo, sombras, detalhe remoto, geometria, texturas e atraso de mips.
6. Em 09 correlacionar `frame/call/submission`, ID da lista e grupo. `submit` carrega fila, contagem, instante de aquisição da trava, instante de registro e domínio. `gpu_list` e `gpu_zone` carregam ticks de GPU. Em `gap`, os campos a–f são lista, fila, notSent, tempo em fila, indicador de atraso e frequência. Não subtrair clocks de CPU e GPU diretamente. Correlacionar `copy_signal`, `copy_wait` e `fence` por valor e fila. Um Wait enfileirado não mede sozinho espera da CPU. Inspecionar o contador cumulativo `dropped` e o corte final do arquivo.
7. Só reivindicar ganho se exceder a variação A/A. Para >30 sustentados, confirmar limite superior e mais de 30 FPS reais em cada janela móvel de 60 s do trecho denso, incluindo pausas, sem FG. Repetir o finalista por pelo menos 30 minutos, rever as últimas voltas e documentar saídas anormais.
