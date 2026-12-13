# Sant-VI 2.5 · Validação privada

## Primeira rodada

Abra [AB](C:/Sant-VI-dev/fase25-20261212/AB) com a conta normal do Windows. Use os atalhos e mantenha a janela aberta até a conferência final. O executável avulso não configura o teste. Feche o Vereda, evite compilações, overlays adicionais e outros jogos durante a passagem.

| Atalho principal | O que mede |
|---|---|
| [01 · Controle Fase 2 a 30 FPS](C:/Sant-VI-dev/fase25-20261212/AB/01%20A%20-%20Controle%20Fase%202%2030.cmd) | Cópia da candidata anterior 9d90fec, agora controle. |
| [02 · Fase 2.5 a 30 FPS](C:/Sant-VI-dev/fase25-20261212/AB/02%20B%20-%20Fase%202.5%2030.cmd) | Candidata c04efd1, sem trace detalhado. Compare diretamente com 01. |
| [03 · Fase 2.5 a 40 FPS](C:/Sant-VI-dev/fase25-20261212/AB/03%20B%20-%20Fase%202.5%2040.cmd) | Só muda o limite de cadência de 02. Use após validar 30. |
| [04 · Diagnóstico completo a 30 FPS](C:/Sant-VI-dev/fase25-20261212/AB/04%20B%20-%20Diagnostico%20completo%2030.cmd) | Perfil 02 com trace F2, fases CPU e timeline V2. Priorize se houver uma pausa longa, defeito visual ou memória acima do orçamento. |

**Comece por 01 e 02.** Use o mesmo save e repita um trecho reconhecível. Sugestão de seis minutos por passagem após a entrada no mundo.

1. Permaneça aproximadamente um minuto na mesma posição, com a câmera apontada para o mesmo local.
2. Percorra o mesmo trajeto até uma região densa. Preserve veículo, direção e velocidade aproximada. Evite menus e Alt+Tab.
3. Volte pelo mesmo trajeto para expor recargas de geometria e texturas. Finalize com uma volta de câmera e um trecho parado.
4. Feche normalmente. Espere a conferência de saída antes da partida seguinte. Se houver artefato ou pausa longa, anote ponto do percurso, horário aproximado e o que estava visível. Mantenha os arquivos mesmo se a sessão for incompleta.

Se 02 continuar congelando, a próxima passagem útil é 04 no mesmo local. Se 02 estiver estável, use 03 para medir margem. A instrumentação de 04 pode alterar o tempo de CPU e o volume de gravação. Use 04 para diagnóstico e confronte com 09 B anterior apenas como contexto. Não misture 04 no cálculo de ganho de 02. Uma rodada 01 → 02 serve para triagem. Para uma afirmação de ganho, repita em ordem inversa em condições comparáveis e com espaço suficiente.

## Condições congeladas

- Series X, texturas Full, streaming 2800, DLSS Quality K a 1280×720 para 1920×1080, FrameGen, XeFG e Ray Reconstruction desligados. O caminho para as bibliotecas Intel é uma dependência herdada do ambiente. A reconstrução selecionada é DLSS.
- O manifesto combina common, braço e ajuste do perfil nessa ordem. Campos nulos removem a opção. As entradas externas de ambiente LARP, SANT, DARNER, CLANCY e VKD3D são removidas antes da composição.
- Cada abertura válida gera uma pasta própria em [sessoes](C:/Sant-VI-dev/fase25-20261212/sessoes). A cópia de dados e cache parte da mesma imagem [pós-R4](C:/Sant-VI-dev/runtime-20261211/partida), com 29.712 arquivos, 3.736 blobs e 25.946 traduções VSH1. O processo recebe cache, dados, TEMP e TMP privados. A conferência de tamanho e SHA-256 detecta alteração antes da abertura. Saves de uma passagem não migram para a próxima.
- Reserve 2,10 GiB por passagem só para os arquivos iniciais, além da alocação em disco, crescimento do cache e logs. O lançador verifica o espaço antes da cópia e exige cerca de 5,21 GiB livres naquele momento. O arquivo da timeline de 09 tinha cerca de 722 MB. O diagnóstico 04 registra eventos adicionais e pode ultrapassar esse tamanho. Confira o espaço antes de repetir. Não apague a referência ou sessões antigas.
- A imagem de cache do runtime é igual entre braços. O estado interno do driver e o cache de arquivos do Windows podem mudar durante a rodada. O driver usado na calibração é 32.0.16.2140. Mudança de driver invalida o par, desativa a gravação de custos calibrados e bloqueia 06. Nenhum perfil NVIDIA deve ser alterado.
- O catálogo de 02, 03 e 04 está congelado. Os relatórios de custo de cada B ficam privados. Só 06 considera sessões anteriores e escreve uma nova seleção no diretório da nova sessão. O controle nunca usa esse histórico. A referência original 3ebf188 segue na Fase 2.
- O modo de apenas conferência exige o argumento verificar. O script [reproduzir.ps1](reproduzir.ps1) oferece os modos Seco, Historico, Analisar e Testes, sem iniciar o título. A execução de gameplay fica com o usuário.

## Leitura dos resultados

O [analisador](analisar.py) gera um JSON por sessão válida em resultados-reais. O log de partida fica em logs/play.err. Preservar também config.json, exit.json, play.log, delta.json, inicio.json, fim.json, costs.s25 e timeline.tsv quando presentes.

- Exigir exit 0, DRS inicial e final iguais, driver compatível, perfil correspondente à revisão, cópia pós-R4, DLSS efetivo K e escala esperada. Uma saída anormal é uma falha de estabilidade a investigar mesmo quando excluída da estatística.
- Medir separadamente o tempo do processo até a criação efetiva de DLSS. Para gameplay, utilizar apenas blocos raw inteiros após esse evento e antes da suspensão. Conferir descontinuidade entre blocos, duração e percurso. FPS efetivo é o número de intervalos dividido pela soma dos tempos. Percentis usam posto superior. Informar pausas estritamente maiores que 100, 500 e 1.000 ms, também por minuto. Confrontar a ida e o retorno.
- Em 04, verificar cobertura de Present, perdas, confirmação de flush, custo com e sem blob, chaves que chegaram tarde ou desapareceram por orçamento, e tempo de fila. Interseções dos waits com os intervalos usam união. O teto com tempo restante fixo não prevê FPS. A associação dos estágios da timeline com os quadros é aceita apenas se os relógios concordarem e o deslocamento for inequívoco. A identificação de uma pausa não implica causalidade.
- Examinar submit_lock, submit_plan, submit_dependencies, submit_sweep e seus filhos, submit_steps, submit_uploads, submit_card_before, submit_send, submit_after_send, submit_sync, relay_wait, thin_promote, thin_seek, thin_assist, thin_wait, thin_table_lock e thin_chunk. As durações são inclusivas e algumas correm em paralelo. Converter notSent e queued pela frequência da própria fila. Não somar essas durações ao tempo do quadro. Eventos perdidos impedem concluir ausência de trabalho.
- Verificar pico local, orçamento na mesma leitura, pior excesso, compartilhada e fração das amostras acima do orçamento. A margem desejada é o alvo interno do runtime. Distinguir reserva, bytes vivos, blocos liberados, memória sem pool e DXGI. Investigar reincidência de cargas e pausas na volta.
- Comparar detalhe à distância, surgimento de mips, geometria, transparências, cabelo, sombras, iluminação, reflexos, água, mudanças de câmera e transições. Conferir velocidade, física, som e entrada em 30/40. Em 03, conferir no log o pedido de 16.667 µs e clock_us=25000 quando o título pedir esse período. Pedidos mais lentos permanecem válidos.

## Aceitação

Meta inicial de zero pausas acima de um segundo, quase zero acima de 500 ms, queda consistente de p95, p99 e eventos acima de 100 ms por minuto, margem DXGI e 30 FPS base sustentados na região densa. Exigir ausência de erros de dispositivo, travamentos, corrupção, regressão visual, alteração indevida da velocidade e falhas de sincronização. Problemas de estabilidade ou de imagem impedem promoção mesmo com FPS médio maior. Reverter ao 01 e preservar os logs se surgir falha. A eventual ativação de XeFG fica para uma fase posterior.

## Opções técnicas

Nenhuma delas é necessária para a primeira rodada. São contrastes diagnósticos em [opcoes](C:/Sant-VI-dev/fase25-20261212/AB/opcoes) contra 02, salvo indicação.

| Número | Diferença |
|---|---|
| 05 | Limite de 60 FPS, após a verificação de 40. |
| 06 | Aprende com até oito sessões B compatíveis encerradas e gera trained.f2. Excluir do A/B congelado. |
| 07 | Compactação adaptativa de texturas. Observar a volta e os tempos de cópia. |
| 08 | Heaps separados, reserva compartilhada entre classes e realocação adaptativa. Experimento combinado. |
| 09 | Desliga a antecipação no bind, mantém catálogo e retenção. |
| 10 | Encaixe de geometria por custo packed em lugar do modo 1. |
| 11 | Crescimento intermediário de 1 MiB para scratch. |
| 12 | Promoção diferida e espera alterada em thin. |
| 13 | Prioridades da Fase 2, sem feedback, antecipação dinâmica ou encaixe. Mantém índices, relógio e correções comuns do novo binário. |
| 14 | Primeiro vão livre em lugar do encaixe em blocos já mapeados. |
