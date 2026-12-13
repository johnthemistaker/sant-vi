# Sant-VI 3.2 · auditoria das partidas de 12/12/2026

## Decisão

Usar a revisão 0175fa2, perfil experimental 01 B, como controle técnico para evolução do código. Manter o perfil pessoal 5c6e86d independente. Nenhuma variante nova demonstrou vantagem causal que justifique mudar o padrão. O 04 é o único candidato gráfico a manter como desafiante. A prioridade para FPS contínuo é reduzir esperas antes do envio. A prioridade para congelamentos é limitar criação de PSOs no caminho crítico.

**Atualização do jogador.** A batida ocorreu em UI1, a primeira 04 (19h39). UI1 fica no inventário e nas estatísticas gerais, fora do julgamento de qual versão adotar. UI2 é a passagem 04 sem batida, porém repetida no cache aquecido. Sem a UI1 restam 46.414 intervalos em 1.801,55 s, 25,76 FPS, 26,37 no cenário sem esperas e 27,26 no recorte limpo. Das 94 pausas acima de 100 ms, 50 têm PSO e 44 não. Todas as 19 acima de meio segundo têm PSO. A conclusão independe da passagem com interferência.

**Recorte de decisão entre variantes.** Só os cinco perfis de 0175fa2, uma passagem por configuração, excluindo UI1 e toda a linha de Reflex. 32.649 intervalos em 1.256,69 s dão 25,98 FPS, ou 26,47 retirando matematicamente 23,50 s de espera. São 64 intervalos >100 ms, 31 com PSO e 33 sem. Todas as dez pausas >500 ms têm PSO. Nos 138 blocos limpos, 19.200 intervalos em 702,81 s dão 27,32 FPS. 114 blocos ficaram abaixo de 30 e 118 tiveram fila gráfica acima de 25 ms. Um passou de 33,33 ms de fila. Na média ponderada, 36,60 ms por quadro, 27,67 ms na fila, 6,81 ms sem envio e 18,30 ms de CPU em ExecuteCommandLists, com sobreposição. Ver [agregados por população](populacoes.csv).

A análise foi refeita sobre as sessões encerradas. Nenhum processo do título foi iniciado. Nenhum save, cache, perfil ou fonte operacional foi alterado. Os horários são locais de Brasília. Artefatos e dados são privados.

## 1. Identificação e integridade

| ID | Perfil real | Início | Processo (s) | Até DLSS (s) | Blocos | GPU | Diário inicial | Saída |
|---|---|---|---|---|---|---|---|---|
| R1 | Reflex 01 · Boost | 191137 | 450,2 | 136,5 | 84 | 1801 | 1999 | 0 |
| R2x | Reflex 02 · falha | 191915 | 9,2 | — | 0 | 38 | 1999 | 2147483651 |
| R2 | Reflex 02 · nova tentativa | 192205 | 426,9 | 126,3 | 81 | 1708 | 1999 | 0 |
| B | 01 · controle B | 192941 | 550,4 | 248,8 | 103 | 2202 | 1999 | 0 |
| UI1 | 04 · 1ª com batida | 193910 | 349,4 | 127,2 | 66 | 1398 | 1999 | 0 |
| UI2 | 04 · 2ª sem batida | 194529 | 384,7 | 104,2 | 73 | 1539 | 2010 | 0 |
| UIW | 05 · combinação + WATCH_BATCH | 195206 | 512,7 | 251,1 | 99 | 2051 | 1999 | 0 |
| U | 02 · UMAD | 200113 | 1032,1 | 784,4 | 201 | 4129 | 1999 | 0 |
| I | 03 · ISSUE | 201853 | 406,5 | 118,3 | 77 | 1627 | 1999 | 0 |

Os nomes dos dois últimos testes descritos na conversa não coincidem com os registros. Às 20h01 foi UMAD. Às 20h18 foi ISSUE sozinho, confirmado por perfil 03, flags e três chaves carregadas. Só existe uma execução isolada de cada transformação. O 04 foi repetido. O jogador confirmou a interferência na primeira dessas duas execuções.

Ambiente comum confirmado pelos arquivos de configuração e pelos logs de partida. Xbox Series X, saída 1920×1080, criação DLSS em 1280×720, Qualidade K, 40 FPS configurados, FG e RR off, RT indexado, FRONTIER 640, PIN_CACHE, REFILL, COPY_ORDER e WATCH_SWEEP. A camada de perfil prevalece sobre preferências salvas. A criação da feature não certifica cada dispatch. Os dois retornos do perfil Reflex 02 pertencem a a1f94ef, assim como R1. Os demais são 0175fa2. Hash do executável conferido por sessão. RTX 5060 Ti, driver 621.40. 16.493 leituras de GPU, zero parciais declaradas e gpu-errors.log vazio. Os hashes DRS antes/depois coincidiram por sessão. Os blocos exportados concordam com os tempos brutos e a contagem de draws. Não houve registro de marcas perdidas nas zonas nem descarte médio reportado por falta de pipeline. Há perda natural de cobertura no início e fim de processo e agregação dos contadores.

O início do processo até a criação do DLSS inclui permanência em menu e perda de foco. Os 784 s em U explicam a média bruta enganosa. Não interpretar esse tempo como custo do carregador. A primeira tentativa R2x não chegou ao 3D mensurável. Não entra nos FPS.

## 2. Como comparar

O percurso foi o mesmo segundo o jogador. Não há telemetria de posição, gravação de vídeo ou marcos sincronizados para confirmar velocidade, trânsito, câmera, duração e instante da batida. Nenhuma inferência de posição por contagem de draws. As duas passagens 04 permanecem separadas. Não removi seletivamente nenhuma colisão ou trecho lento.

Reconstruí os 130.132 intervalos brutos do título em 784 blocos completos, com 4.011,61 s de apresentações, a partir de end_unix_us e samples_us. Para reduzir contaminação, o **principal** exige blocos iniciados pelo menos 10 s depois da primeira criação do DLSS e média de pelo menos 2.000 draws por quadro. Inclui perda de foco para não apagar congelamentos que a antecederam. Mede carga 3D provável, sem garantia de movimento ininterrupto. O recorte de sensibilidade por foco aparece abaixo. Não confundir o código interno nofocus com ausência de foco exigida. Ele desativa o filtro de foco.

Somar intervalos em microssegundos e dividir a contagem pelo tempo produz o FPS efetivo. p50 é a mediana e p95/p99 usam posto superior. Interseção com PSO usa a união de esperas S3 wait de pelo menos 2 ms e stall on draw/dispatch de pelo menos 50 ms, deduplicadas no relógio de parede da chamada. Só S3 wait altera o total em menos de 2 ms. O indicador pso_wait_ms dos hitches concordou nas 97 classificações. As somas concorrentes dessa coluna não são subtraídas. O limiar é estrito e as colunas de travadas são cumulativas, com PSO / sem PSO.

| ID | Segundos | Quadros | FPS | p50 / p95 / p99 (ms) | Máx. (ms) | >100 | >500 | >1.000 | PSO (s) | Teto¹ | Limpo² |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | 287,8 | 7072 | 24,57 | 37,1 / 57,7 / 74,4 | 7212,0 | 11/5 | 6/0 | 4/0 | 14,18 | 25,84 | 26,70 |
| R2 | 257,0 | 6693 | 26,04 | 36,5 / 56,3 / 71,3 | 1345,5 | 8/6 | 3/0 | 1/0 | 3,73 | 26,42 | 27,61 |
| B | 271,9 | 6791 | 24,98 | 36,6 / 55,0 / 72,2 | 9279,6 | 12/11 | 7/0 | 4/0 | 16,35 | 26,58 | 27,29 |
| UI1 | 199,4 | 5601 | 28,10 | 34,4 / 49,2 / 60,8 | 1049,9 | 3/0 | 1/0 | 1/0 | 1,47 | 28,30 | 28,40 |
| UI2 | 249,8 | 6746 | 27,00 | 35,4 / 54,8 / 70,7 | 815,2 | 3/11 | 1/0 | 0/0 | 1,63 | 27,18 | 28,42 |
| UIW | 239,5 | 6259 | 26,13 | 36,4 / 57,4 / 72,2 | 282,6 | 4/3 | 0/0 | 0/0 | 1,16 | 26,26 | 27,43 |
| U | 224,6 | 5776 | 25,71 | 37,3 / 56,2 / 70,5 | 664,4 | 4/5 | 1/0 | 0/0 | 1,42 | 25,88 | 26,67 |
| I | 270,9 | 7077 | 26,13 | 36,1 / 56,1 / 71,1 | 1206,9 | 8/3 | 1/0 | 1/0 | 2,94 | 26,41 | 26,41 |

¹ Mesmo número de quadros dividido pelo tempo após retirar apenas a união de esperas PSO visíveis. É um cenário aritmético otimista localizado, não o limite absoluto da máquina. ² Blocos do recorte com pelo menos metade das amostras em foco, sem intervalo >100 ms e sem interseção de espera registrada no bloco inteiro. Essa seleção é favorável e não substitui o principal.

**Resultado combinado descritivo.** 52.015 intervalos em 2.000,91 s, 26,00 FPS. Houve 97 travadas >100 ms, 53 com PSO e 44 sem. As 20 acima de 500 ms e as 11 acima de 1 s coincidiram com PSO. Houve 39,98 s de sobreposição nos 41,33 s dos 53 intervalos longos com PSO. Os outros 44 somaram 5,26 s. Tirando 42,88 s de esperas observadas em todo o recorte, a média iria a 26,56 FPS. Logo, eliminar essas esperas seria muito perceptível, mas insuficiente para sustentar 30. Não se trata de oito réplicas equivalentes. Agregar não permite testar significância.

## 3. Sensibilidade à seleção

| ID | Log inteiro | Pós-DLSS | Principal | Foco ≥50% | Foco 100% | ≥4 mil | Janela inicial | Limpo | Limpo 8–10 mil |
|---|---|---|---|---|---|---|---|---|---|
| R1 | 29,15 | 25,08 | 24,57 | 24,57 | 25,14 | 24,57 | 26,57 | 26,70 | 25,95 |
| R2 | 30,66 | 27,29 | 26,04 | 26,04 | 26,04 | 26,04 | 27,96 | 27,61 | 26,65 |
| B | 31,71 | 25,54 | 24,98 | 25,80 | 25,77 | 25,67 | 27,99 | 27,29 | 26,96 |
| UI1 | 32,18 | 28,29 | 28,10 | 28,10 | 28,10 | 27,98 | 27,62 | 28,40 | 27,16 |
| UI2 | 30,44 | 27,54 | 27,00 | 27,00 | 27,00 | 26,42 | 28,64 | 28,42 | 26,40 |
| UIW | 32,86 | 26,50 | 26,13 | 26,13 | 26,13 | 26,08 | 27,61 | 27,43 | 26,61 |
| U | 36,56 | 25,97 | 25,71 | 25,71 | 25,71 | 25,59 | 26,37 | 26,67 | 25,65 |
| I | 29,83 | 26,15 | 26,13 | 25,76 | 25,72 | 25,74 | 27,22 | 26,41 | 26,30 |

Log inteiro inclui somente a cobertura dos intervalos exportados, com menus. Pós-DLSS começa no primeiro bloco completo iniciado após a criação, sem filtro de draws. Foco usa a proporção das amostras NVML com a janela em primeiro plano. As colunas ≥4 mil e janela inicial são variantes do corte com foco ≥50%. A janela inicial restringe os inícios de blocos a 10–160 s após a criação. O último recorte seleciona 8.000 a 9.999 draws por quadro em blocos limpos. Não é pareamento exato. As tabelas por bloco permitem mudar os cortes sem reabrir o jogo.

No controle B, a pausa de 9,28 s começou às 19h34min09,745s. A primeira leitura fora de foco durante a pausa veio aproximadamente 3,17 s depois. Excluir o bloco por foco esconderia o maior congelamento. Em R1 a pausa de 7,21 s precedeu a perda de foco em cerca de 5,69 s. Em I cerca de 41 s saem com o filtro de foco. Não tratar o resultado bruto como comparação justa.

O cap de 40 foi configurado em todos. Só um dos 389 blocos do recorte principal atingiu 39 FPS de média. Apenas 1.054 intervalos ficaram entre 24,5 e 25,5 ms, uma aproximação de cadência que não prova ação do limitador. A carga sustentada da cidade está longe do teto. Não misturar a média de telas leves presas em 40 com desempenho de rua.

## 4. Reflex, falha e validade do contraste

**O Frame Warp não entrou em operação nas duas tentativas.** O segundo atalho solicitou a função e o Reflex Boost continuou disponível, mas ambas registraram available=Some(0), needs_driver=Some(0) e init_result=Some(-1160773628). Em 32 bits isso corresponde a 0xBAD00004, FeatureNotFound no [cabeçalho da NVIDIA](https://github.com/NVIDIA/DLSS/blob/main/include/nvsdk_ngx_defs.h#L94-L115). O controle R1 também fez a consulta com o mesmo resultado. Na segunda tentativa o estado alterna entre Menu e Init, sem registro de Applied, verificação de módulo aplicado, criação bem-sucedida da feature 15 ou composição. failures=0 não conta reprojeções. A barreira de inicialização já impede o uso. Ver [capacidade](R2/play.err:46) e [entrada em Init](R2/play.err:1118). Todos os processos com gameplay usaram Boost via Streamline.

- R2x durou 9,25 s e não produziu intervalos de gameplay. A fila mostrou −1, mas o processo retornou 2147483651, ou 0x80000003. Há uma exceção não tratada na imagem do título em +0x31f50, [linha 167](R2x/play.err:167). O [relatório de crash](R2x/crash.log) diz Game Init, quadro 0, 836 pedidos de streaming. A pilha não estabelece causa. Não apareceu evento correspondente nos canais Application/System no intervalo consultado de 19h18min55s a 19h20min10s. A segunda execução percorreu o mesmo obstáculo NGX sem cair. Não atribuir o encerramento à DLL nem ao streaming sem reprodução.
- O [teste sintético](S:/Sant-VI-dev/reflex-0175fa2/logs/gpu-local-a1f94ef.out) encontrou a função. Prioridade posterior para comparar qual inicialização NGX ocorreu primeiro, módulos e diretórios realmente usados, Streamline, contexto do dispositivo e parâmetros do teste versus o jogo. O código em framewarp/gate.rs guarda a primeira leitura de capacidades. Confirmar uma hipótese de ordem de inicialização antes de alterar qualquer coisa. Exigir criação, avaliação, composição e apresentações com câmera em movimento para declarar funcionamento real.
- R1 e R2 não constituem medição de benefício do Frame Warp. A repetição após falha também não é uma repetição fria garantida. Os tempos de clique e resposta visual não foram medidos.

## 5. Cache e PSOs

| ID | Cortes FRONTIER ≥ | Ahead >100 ms¹ | Demanda >100 ms | Pior intervalo | Sem PSO >100 máx. (ms) |
|---|---|---|---|---|---|
| R1 | 512 | 1516 | 16 | 19:14:49.187 | 178,3 |
| R2 | 256 | 265 | 8 | 19:28:20.182 | 128,5 |
| B | 512 | 1595 | 15 | 19:34:09.745 | 156,9 |
| UI1 | 256 | 272 | 1 | 19:43:37.479 | — |
| UI2 | 64 | 241 | 4 | 19:48:40.283 | 237,1 |
| UIW | s/ registro | 153 | 2 | 19:59:49.185 | 115,3 |
| U | s/ registro | 45 | 4 | 20:17:58.537 | 146,5 |
| I | s/ registro | 46 | 7 | 20:24:04.699 | 108,6 |

¹ Apenas linhas S3 create observáveis com ahead=true e tempo >100 ms durante todo o processo. O logger em pipeline/make/resident.rs emite criações lentas (≥20 ms) ou recusas fora de Trace. Não representa o total criado. Custos paralelos não devem ser somados como tempo de boot. O último contador skips é um limite inferior, porque só é impresso em potências de dois. O prazo e a folga de memória são condições de admissão do FRONTIER. Oferecer 640 não significa começar ou concluir 640.

- As [variantes](S:/Sant-VI-dev/variantes-5c6e86d/ENTREGA.md) tinham cópias privadas do mesmo estado inicial, com 26.050 traduções e 5.627 blobs, além do [controle Reflex](S:/Sant-VI-dev/reflex-0175fa2/ENTREGA.md). O catálogo registra 88.588 receitas nas passagens iniciais e 88.589 no segundo 04. A origem tinha 1.999 linhas de diário. UI2 iniciou com 2.010, já aquecido por UI1. Preservar o cache compartilhado do driver é correto para uso normal, mas produz ordem e efeito residual não controlados. Os novos hashes DXIL também mudam a reutilização de blobs.
- As 57 criações sob demanda acima de 100 ms do principal, relativas a 34 chaves, foram gráficas, com cold_us positivo, cached_us e rejected zerados. São 28 bases e 29 variantes quad contando repetições. Nenhum par exato estava no plano estático nem no diário de origem das primeiras passagens. Isto não exclui histórico nativo, especulação tardia nem o diário ampliado de UI2. Uma chamada sem blob do aplicativo não prova cache interno do driver frio.
- O mesmo grupo 6d148da2, 008852d0, b07acae5 e 81f046d3 bloqueou R1 e B. A mesma chave 6d148da2 levou cerca de 2.046 ms na criação em B e 76 ms em UI1, ambas sob demanda e sem blob informado. Em UI2 as quatro foram criadas antes do uso, com blob, em aproximadamente 25–37 ms por objeto. Os quatro custos podem se sobrepor. Esse é um forte motivo para não creditar o desaparecimento da pausa ao shader otimizado. Testar elegibilidade da receita, prazo, primeiro uso, cache e prioridade por chave. Não codificar uma lista fixa de exceções.
- Em 52 das 53 travadas com interseção de PSO, thin_wait foi a maior dentre as parcelas de hitch comparadas. Nas outras 44 sem interseção, preparação foi a maior em 30, thin_wait em 10, present em 3 e gpu_wait em uma. O pior caso sem PSO durou 237,12 ms em UI2 às 19h51min23,5s e incluiu 137,8 ms de preparação. Nenhum desses 44 casos coincidiu com linha de drivercache dentro do evento ou até 50 ms nas bordas. Isso não exclui trabalho interno do driver.

## 6. Caminho crítico e GPU

| ID | Fila | Lacuna | Sem envio | Atrás COPY | Execute | Uso GPU | SM ativos / ocupação | Banda DRAM | W¹ | CPU eq. | Draws |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | 27,99 | 11,09 | 9,05 | 1,14 | 20,62 | 78,0 | 52,0 / 10,9 | 7,2 | 76,0 | 10,60 | 8484 |
| R2 | 28,02 | 10,29 | 8,19 | 1,08 | 20,36 | 82,0 | 54,3 / 11,2 | 7,3 | 77,5 | 10,72 | 8259 |
| B | 27,82 | 10,90 | 8,89 | 1,06 | 20,70 | 80,0 | 53,1 / 11,1 | 7,3 | 76,6 | 10,68 | 8382 |
| UI1 | 27,47 | 8,33 | 6,34 | 1,02 | 17,05 | 83,0 | 55,1 / 11,8 | 7,7 | 79,2 | 10,70 | 8561 |
| UI2 | 27,89 | 10,12 | 8,09 | 1,06 | 19,50 | 83,0 | 55,0 / 11,5 | 7,5 | 77,6 | 10,68 | 8311 |
| UIW | 28,17 | 10,95 | 8,94 | 0,97 | 20,71 | 80,0 | 53,8 / 11,2 | 7,3 | 77,5 | 10,70 | 8553 |
| U | 27,87 | 11,74 | 9,54 | 1,08 | 20,57 | 79,0 | 52,9 / 11,0 | 7,2 | 76,6 | 10,71 | 8368 |
| I | 28,84 | 9,77 | 7,66 | 1,10 | 20,32 | 82,0 | 55,1 / 11,5 | 7,6 | 78,8 | 10,74 | 8949 |

Medianas dos blocos em ms por quadro, salvo uso e sinais dos sensores em porcentagem. W¹ é a mediana das amostras de média móvel de potência. CPU eq. é o uso do processo em processadores lógicos equivalentes. A fila gráfica já contém trabalho compute executado nela. Sem envio é parte da lacuna. ExecuteCommandLists é custo na CPU que pode coincidir com execução na GPU. Não somar as colunas. Os sensores abrangem toda a placa, com janelas próprias, e não cada shader.

- Em 228 blocos limpos, 31.834 quadros e 1.161,74 s, 27,40 FPS. 185 blocos ficaram abaixo de 30. A fila excedeu 25 ms em 194 blocos, porém só um excedeu 33,33 ms. É forte sinal de oportunidade para 30 via alimentação da fila e necessidade de atacar a GPU para 40.
- Nos 175 blocos limpos com notSent ≥5 ms houve 26,34 FPS, fila mediana 28,07 ms, 7,98 ms sem envio, 19,58 ms em Execute, 81% de GPU e 8.687 draws. Nos outros 53 foram 30,90 FPS, 27,82 ms, 2,59 ms, 16,74 ms, 92% de GPU e 7.032 draws. As cargas diferem. A diferença de FPS não estima o retorno de um patch.
- Na média ponderada dos blocos limpos, o quadro tem 36,49 ms. Para 30 faltam 3,16 ms. Há 6,88 ms sem envio e 27,56 ms de fila, mas parte da tradução é de trabalho futuro e nem toda lacuna é removível. A [análise vinculada anterior](S:/Sant-VI-dev/fase3-20261212/evidence/p0-link-summary.json) mediu cerca de 2,8–2,94 ms da tradução pertencentes à mesma chamada de envio em outra coleta. O primeiro passo precisa reproduzir a dependência por lista.
- Não há sinal de cap de potência nas amostras. Pico de 97,84 W e 65 °C no recorte, clock mediano 3.007 MHz em todas as runs, máscara 0x400 constante. Baixa ocupação média e banda não provam desperdício recuperável. Para reduzir a fila, medir por passe, área, geometria e trabalho efetivo. Aumentar o consumo não é objetivo.

### Trabalho dos três shaders em blocos limpos

| ID | Blocos limpos | df4b · ms e ocorrências | a6a6 · ms e ocorrências | adc5 · ms e ocorrências | Draws | Fila GPU | Sem envio | Execute |
|---|---|---|---|---|---|---|---|---|
| R1 | 33 | 0,573 (30) | 0,585 (17) | 0,408 (24) | 8617 | 27,53 | 7,77 | 17,59 |
| R2 | 28 | 0,656 (24) | 0,483 (19) | 0,468 (20) | 8225 | 27,86 | 6,80 | 18,05 |
| B | 30 | 0,556 (25) | 0,449 (18) | 0,447 (24) | 8143 | 27,82 | 7,69 | 19,57 |
| UI1 | 29 | 0,555 (26) | 0,365 (19) | 0,376 (20) | 8561 | 27,47 | 6,03 | 16,77 |
| UI2 | 32 | 0,625 (29) | 0,411 (24) | 0,401 (25) | 8594 | 27,73 | 6,91 | 17,98 |
| UIW | 27 | 0,664 (22) | 0,435 (17) | 0,422 (18) | 8553 | 28,02 | 6,55 | 18,05 |
| U | 29 | 0,579 (25) | 0,538 (19) | 0,597 (19) | 8248 | 28,12 | 7,82 | 18,31 |
| I | 20 | 0,756 (20) | 0,552 (18) | 0,562 (17) | 9307 | 29,71 | 6,49 | 20,30 |

Cada célula de shader contém a mediana em ms por quadro nos blocos onde o par mesh/pixel aparece entre os mais caros. O número entre parênteses é o de blocos com observação. A ausência não equivale a zero. O [detalhamento](variantes.csv) inclui custo por trecho e contagem de trechos. Esses dados não são um perfil de ocupação por instrução e não permitem normalizar por pixels ou triângulos.

As identidades aceitas e os registros de draws indicam exercício real dos caminhos alvo. Nenhuma recusa explícita das variantes. O UMAD mudou apenas adc5c689b0552cc2. Para df4b2c7798c14c90 e a6a6702e5c2a8ba9 o combinado carrega apenas ISSUE. O perfil U cai no código original nesses dois casos. O 03 carregou ISSUE nos três. WATCH_BATCH foi solicitado só em UIW. O contador de ativação por lote não consta destes logs, portanto não há medida do uso efetivo por lote.

## 7. VRAM

| ID | GPU máx. MiB | DXGI no pior ponto | Folga mín. | Acima / amostras | Compartilhada | Livre / texFree | Fora dos pools |
|---|---|---|---|---|---|---|---|
| R1 | 8036 | 6751 / 6912 | 161 | 0 / 29 | 1130 | 510 / 389 | 933 |
| R2 | 8008 | 6770 / 6910 | 140 | 0 / 28 | 1194 | 542 / 426 | 953 |
| B | 7999 | 6928 / 6915 | -13 | 1 / 27 | 1196 | 583 / 514 | 918 |
| UI1 | 7898 | 6621 / 6935 | 314 | 0 / 21 | 1120 | 698 / 530 | 868 |
| UI2 | 7993 | 6960 / 6943 | -17 | 1 / 28 | 1193 | 684 / 569 | 1001 |
| UIW | 8017 | 6815 / 6940 | 125 | 0 / 24 | 1204 | 612 / 561 | 973 |
| U | 7983 | 6731 / 6909 | 178 | 0 / 23 | 1181 | 470 / 372 | 981 |
| I | 8006 | 6916 / 6912 | -4 | 2 / 29 | 1124 | 569 / 473 | 986 |

Pico de memória dedicada do dispositivo por NVML no recorte principal. Orçamento local DXGI e demais colunas em MB conforme o runtime. Para não perder amostras entre blocos, usei todos os relatórios de memória a partir de 10 segundos depois da criação do DLSS até o encerramento, inclusive pausas. Cada linha de memória descreve o instante de menor folga daquela execução. Livre inclui texFree. Livre interno não equivale a bytes liberáveis integralmente ao sistema.

Há quatro amostras acima do orçamento em 209, em B, UI2 e I. No caso mais apertado, 569 dos 684 MB livres estavam nos heaps de texturas. Merece estudar blocos inteiros ociosos, fragmentação por idade, alias, cópias e geometrias. A medição do DXGI é esparsa, sem prova de paginação responsável por uma pausa. Separar uso do processo de VRAM global e memória compartilhada. Não reduzir mips ou texturas por causa deste dado.

## 8. Decisões e limites

- **Controle B 0175fa2** como ponto de partida de engenharia. Conservar o caminho de controle e instrumentação. FRONTIER, REFILL, PIN_CACHE, COPY_ORDER e WATCH_SWEEP ficam provisórios por continuidade, sem alegar benefício isolado. Incluir ablação automática futura de FRONTIER e do custo de PIN_CACHE.
- **04** é a combinação a preservar como candidata desligada. Nos recortes limpos deu 28,40 e 28,42 contra 27,29 do controle. Entretanto o tempo gráfico mediano foi 27,47 e 27,73 versus 27,82. NotSent e Execute caíram mais e a vantagem desaparece no estrato de 8–10 mil draws. UI1 foi a passagem com batida confirmada e durou cerca de 50 s menos no recorte. Não a usei para escolher o padrão. UI2 ficou 2,03 FPS acima de B no principal, mas a diferença cai a 0,61 FPS no teto aritmético sem PSOs e se inverte para −0,56 FPS no estrato limpo de 8–10 mil draws. O intervalo interquartil dos FPS dos blocos limpos ficou em 25,43–28,11 no controle e 25,95–29,44 em UI2. É dispersão dentro da run, não intervalo de confiança do efeito. Não há repetição independente em condição idêntica para estimar variabilidade entre runs. A descrição dos logs e a escolha dos filtros são retrospectivas.
- **02 UMAD e 03 ISSUE individuais** ficam fora do padrão. Em carga limpa marcaram 26,67 e 26,41. Não há evidência suficiente para anunciar regressão causal nem ganho. Reavaliar só com profiling por passe que justifique o investimento.
- **05 WATCH_BATCH sobre o combinado** fica fora. Apenas 27,43 FPS limpos e p95 de 51,66 ms. A ausência de pausa >500 ms no principal merece registro, não atribuição ao filtro de memória. Não abrir outra rodada manual só para isso.
- **Reflex 2 e FG** ficam fora do desenvolvimento de desempenho principal. Preservar a branch para diagnóstico futuro. O controle mantém Reflex Boost.
- Nenhum destes testes demonstra paridade visual por comparação de imagem e não há A/A intercalado nem ordem randomizada. As versões com o mesmo executável compartilham possível aquecimento global. Não confundir dezenas de milhares de frames correlacionados com dezenas de milhares de experimentos independentes.

## Evidências para reprodução

As pastas R1, R2x, R2, B, UI1, UI2, UIW, U e I contêm as cópias dos logs e da fila quando encontrada. [Inventário de origens](origens.json). Para recalcular nesta pasta use Python 3.12 com -B, primeiro parse.py, depois measure.py e extra.py. Não executar snap novamente. Os scripts só leem as cópias, origens auxiliares e hashes dos binários, produzindo arquivos de análise aqui. O módulo base.py enumera os IDs esperados. Se os originais forem arquivados depois, use as cópias congeladas e o inventário em vez da checagem de presença no C.

- [Sessões](runs.csv), [métricas por recorte](metrics.csv), [sensibilidade](sensibilidade.csv) e [blocos classificados](blocos.csv). Em metrics.csv, nofocus indica o principal, main usa foco ≥50% e clean é o recorte limpo. Use [principal.csv](principal.csv) como referência.
- [97 travadas](pausas.csv), [57 criações lentas](slow-psos.csv), [todas as esperas registradas](ps.csv), [todas as criações registradas](cre.csv) e [carregamento das variantes](mesh.csv).
- [Memória](ram.csv), [relatórios individuais DXGI](mem.csv) e [zonas por estrato](zonas.csv). Cruzamento por tempo aproximado, sem timeline V2. Para comparação de orçamento depois da entrada use ram.csv, não o subconjunto que cai estritamente dentro dos blocos.
