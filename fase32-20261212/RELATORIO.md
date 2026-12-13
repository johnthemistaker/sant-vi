# Sant-VI 3.2 • candidata 5c6e86d

Revisão completa `5c6e86d399a13c7b73aede3d1452e3478c1c990f`, construída sobre `97d2813b38e83783ab881efd0e60b31ac5276c5d` em S:. A instalação manual da 3.1 no C: foi preservada. Não houve partida, preload, replay de entradas, janela do jogo, captura de foco nem teste de desempenho com a GPU. A candidata permanece na [bancada de validação](Validar). Os tempos históricos pertencem à 3.1. Os resultados da 3.2 são verificações de software, testes sintéticos e projeções.

## Interface entregue

A terceira proposta foi desenhada a partir das três referências fornecidas pelo João. O primeiro acionamento de F9 mostra uma faixa de 536 × 34 px em 1080p com a escala de referência. Ela contém FPS do título, tempo de quadro, mínimo de 1%, gráfico, uso e orçamento de VRAM e uso de GPU. O segundo acionamento troca para o painel vertical de 300 px de largura. O terceiro oculta. A altura depende dos dados que o runtime disponibiliza. Em telas baixas, o painel pode usar duas colunas para caber.

No painel completo, os FPS gerados só aparecem à parte quando há geração de quadros. A marca da barra representa o alvo interno de memória. O valor depois da barra é o orçamento do processo. O destaque âmbar identifica compilação em curso. A linha de Reflex 2 só usa tempo quando há medição confiável de idade de entrada do Frame Warp. Esse valor não mede latência completa até o monitor. Sem a medição, o painel apresenta o estado disponível ou o pior quadro. Para reduzir a densidade, a vista principal combina CPU do processo e pico de uso da thread e não mostra o volume de upload por quadro nem o uso de CPU do PC inteiro.

O F10 agora tem 608 × 562 px na prévia de 1080p, com dez opções por tela, destaque lateral, abas sublinhadas e ajuda embaixo. A primeira tela reúne modo de janela, HDR10, limite, reconstrução, qualidade, nitidez, Ray Reconstruction, geração de quadros, NVIDIA Reflex e texturas. O filtro de nitidez e o gerador específico continuam acessíveis por rolagem. Cadeados identificam opções fixadas pelo ambiente. Os comandos de navegação mantêm o comportamento do runtime, com as setas laterais para trocar abas e Enter para editar. A troca para XeSS indica a necessidade de reiniciar.

A superfície usa texto proporcional no F10 e monoespaçado no F9, com suavização em tons de cinza e fallback local. Mantive o caminho de cópia RGB existente. O fundo é opaco, sem desfoque do cenário. Transparência real exigiria validar uma etapa de composição em todas as saídas suportadas. Os valores visíveis nas prévias são simulados.

- [F9 compacto](menu-v3/f9-compacto-1080p.png) · [F9 completo](menu-v3/f9-completo-1080p.png) · [F9 denso em 450p](menu-v3/f9-completo-450p.png)
- [F10 Imagem](menu-v3/f10-imagem-1080p.png) · [Edição](menu-v3/f10-edicao-1080p.png) · [Em teste](menu-v3/f10-em-teste-540p.png) · [Vínculo](menu-v3/f10-vinculo-720p.png) · [Bloqueio](menu-v3/f10-bloqueio-720p.png)
- [12 testes](menu-v3/testes.txt) com 28 opções de imagem, 81 experimentais e 45 controles em quatro resoluções. Foram 616 combinações verificadas por dimensionamento e rasterização, além dos estados de edição, cancelamento, bloqueio, captura e navegação. As medianas de 16 redesenhos em CPU com cache de glifos foram 26 µs na barra, 196 µs no painel cheio e 204 µs no menu de imagem. Não incluem upload, composição ou apresentação.

## Congelamentos e seleção de PSOs

Nas [três partidas pessoais da 3.1](../analises/20261212-1558-97d2813/DIAGNOSTICO.md), 52 criações gráficas lentas tinham descrição no catálogo, mas não estavam na seleção estática. Todos os oito congelamentos acima de um segundo coincidiram com esperas de PSO. O máximo de B2 teve 10,209 s de espera em 10,241 s. A execução CPU foi em cenário mais leve. Não é um A/B de WATCH_BATCH.

O novo seletor usa as etapas e o estado gráfico fixo para agrupar receitas. O hash de grupo só orienta a ordem. A identidade final continua exigindo a descrição e os shaders originais. O código considera um representante por sequência de shaders, prioriza grupos grandes pouco representados e reserva até 1/8 do limite para estados únicos. Exclui compute, usos já conhecidos e entradas sem os contêineres necessários. Não inventa variantes quad. As previsões entram depois do catálogo obrigatório, histórico e seleções anteriores. Se uma demanda já chegou, continua valendo o caminho normal com espera.

O limite de 60 s começa ao iniciar a seleção, incluindo fila. Ele barra novos inícios especulativos e não interrompe uma criação já em andamento. O menor valor entre RAM disponível e margem de commit deve atingir 4 GiB. Não há garantia de teto rígido para o custo total do boot. A seleção de 640 receitas consumiu de 0,817 a 0,954 s no teste de CPU de baixa prioridade. Esses tempos não incluem a criação nativa.

| Limite adicional | B1, de 18 | B2, de 23 | CPU, de 11 | B2 de pelo menos 500 ms, de 10 | União de esperas potencialmente removível em B2 |
|---:|---:|---:|---:|---:|---:|
| 96 | 0 | 6 | 0 | 3 | 2,542 s |
| 192 | 0 | 7 | 0 | 4 | 3,308 s |
| 384 | 0 | 9 | 0 | 5 | 4,415 s |
| 512 | 0 | 16 | 1 | 8 | 7,243 s |
| 640 | 0 | 19 | 1 | 9 | 11,427 s |
| 768 | 0 | 19 | 1 | 9 | 11,427 s |

[Projeção detalhada](evidence/projection.json) com 88.579 descrições e 19.050 contêineres. O replay parte do plano e das listas anteriores, revela as falhas de cada partida depois de projetar aquela seleção e usa o novo conhecimento para o próximo corte. É uma aproximação cronológica, pois a bancada não possui todas as criações rápidas e todas as mudanças de histórico entre os três boots. A própria arquitetura foi escolhida após observar o padrão de B2. A amostra não é independente para estimar a capacidade de prever outra rua.

Escolhi 640 para o perfil B. As últimas 128 seleções não aumentaram a cobertura. As nove criações de meio segundo ou mais cobertas em B2 não representam necessariamente nove congelamentos removidos. A redução máxima de 11,427 s vem de retirar somente os intervalos cobertos por essas chaves e recalcular a união das esperas restantes. A primeira seleção exploratória alcançava oito chaves em B2. A ordenação atual alcança 19. Em B1 nenhuma das 18 foi prevista.

O modelo de prazo desconta o tempo desde o início do envio das receitas até a liberação histórica do menu e o tempo de seleção. Com seis workers e custo assumido de 200 ms para cada criação sem tempo conhecido, ele projeta nenhuma nova partida de trabalho em B1, cerca de 23,4 s extras em B2 e 21,4 s na cena leve. Com 1 s por criação desconhecida, apenas 286 das 640 partiriam em B2, cobrindo oito casos lentos. Não é uma medida da duração que a nova versão terá no PC. O custo real depende de cache do driver, concorrência, pressão e ordem de conclusão. A VRAM e a RAM extras dos objetos nativos não foram medidas.

## CPU, filas e memória

O cache opcional de referências COM usa oito entradas por gravação. A referência original permanece viva até a conclusão da tradução ou o descarte da gravação. Um conflito de índice usa o caminho conservador. O reset limpa a janela de referências. A alteração não reordena comandos, não muda o momento de fechamento das listas e não antecipa o retorno de alocações em voo.

| Objetos alternados | CPU de referência | Com cache | Variação | Pares favoráveis |
|---:|---:|---:|---:|---:|
| 1 | 583,55 µs | 544,20 µs | −6,7% | 8/10 |
| 4 | 2.129,85 µs | 912,55 µs | −57,2% | 10/10 |
| 16 | 2.056,00 µs | 1.488,30 µs | −27,6% | 10/10 |
| 128 | 2.076,45 µs | 1.509,90 µs | −27,3% | 10/10 |

[Resultados por repetição](evidence/pin-replay.json). Cada repetição incluiu 8.192 lotes e 97.797 pedidos de retenção. Os tamanhos vieram da instrumentação anterior e os endereços e distâncias de reutilização são simulados. Com um único objeto, ambos os caminhos já evitavam duplicatas consecutivas. A diferença nesse caso não prova melhoria estrutural. Os testes conferem retenção durante a gravação e liberação final única. Não há uma taxa real de colisões de COM medida em jogo.

A nova política de blocos de textura só reconsidera uma parte da lista de recursos de cache quando o orçamento já exigiria descarte. Exige bloco frio com ocupação conhecida, ausência de uso e de referências externas e déficit suficiente. A revisão identificou um caso em que retirar 4 MiB e depois 8 MiB descartaria 12 MiB para um déficit de 8 MiB. A proteção agora calcula o prefixo real do LRU e não aceita mais bytes ou mais vítimas. O teste varreu 9.180 combinações adicionais de tamanhos e déficits. A simulação uniforme de 64 cenários não encontrou melhora ou regressão na contagem de blocos recuperáveis. Não há economia DXGI demonstrada. Mantive a opção desligada no braço B. Não houve alteração na política de qualidade dos mips, no pager ou na margem de 1/16.

## GPU e tradutor

O [ramo de laboratório](gpu) ficou separado do runtime jogável. Na revisão 095d38c, as duas transformações só compilam para teste. Os nomes da matriz distinguem UMAD e ISSUE juntos e recusam sobrescrever uma saída divergente. O código-fonte de um tradutor alterado participa da identidade de cache. Por isso, não apliquei esse delta ao binário 5c6e86d nem carreguei o tradutor experimental com caches de uso.

UMAD tenta contrair multiplicação e adição escalares de 32 bits no mesmo bloco, com produto de uso único. Houve teste com 100 mil combinações de aritmética modular. Apenas o mesh adc5c689b0552cc2 mudou de bytes nessa transformação isolada. O tamanho passou de 92.096 para 92.140 bytes. Não há prova de menor custo de GPU por isso.

ISSUE antecipa leituras escalares SRV dentro de um bloco, com distância limitada e sem atravessar definições dos operandos, outras leituras, chamadas, efeitos colaterais ou controle de fluxo. A [prova de ordem](gpu32.py) confere instruções e operandos após renumeração dos valores SSA, além das instruções atravessadas. O resultado foi o mesmo com e sem UMAD.

| Mesh | Pixel associado | Leituras movidas | Alteração no pixel |
|---|---|---:|---|
| df4b2c7798c14c90 | d9fcb8a4425fc59b | 3 | Nenhuma |
| a6a6702e5c2a8ba9 | 43fc2af1f70920f1 | 3 | Nenhuma |
| adc5c689b0552cc2 | 64ea0f3428db6a24 | 6 | Nenhuma |

[Resultados das 24 variantes](evidence/gpu-matrix.json) e [log do tradutor](logs/shader-095d38c.log). Em cada uma das quatro configurações passaram 147 testes ativos, oito estavam ignorados e um teste adicional de corpus foi chamado explicitamente. As seis traduções sem transformações coincidiram com os DXIL arquivados da 3.1. O validador de software aceitou os seis programas em cada modo. Essa prova não certifica desempenho, uso físico de registradores, ocupação nem equivalência visual em hardware. O compilador do driver pode reorganizar as instruções. As mudanças não entram em nenhum braço jogável da matriz.

## Entrega e limites

A [candidata](Validar/B) acompanha o [controle](Validar/A). Os dois usam o plano estático de 3.926 pares com o mesmo SHA-256. O modo B acrescenta FRONTIER=640 e PIN_CACHE=1. O braço B0 serve para testar a interface nova sem os experimentos de desempenho. Somente Mem habilita EMPTY_BLOCK. O [protocolo](PROTOCOLO.md) descreve as sete combinações, o save de bancada, o isolamento e o retorno. O [verificador offline](logs/kit32.log) reconheceu os cinco marcos em imagens antigas, preservou uma pausa simulada de 8,05 s e recusou sequências inválidas. Nenhuma entrada real foi emitida.

- [Release](Validar/B/bin/vodka.exe) com SHA-256 22e7a3e1fb666e6e975e583c3eb1b14aaf3d6633c82846cf88b43546a6c3dddf. O binário de controle coincide com o da instalação manual no C:.
- [Auditoria](evidence/audit.json) com 611 arquivos no kit, 192 no braço B, 30.903 entradas verificadas da semente privada, 177 arquivos de substituição inalterados, seis leitores FP32 e os dois hashes DRS conferidos. O tradutor principal, o manifesto e as chaves da versão de uso foram preservados. A verificação excluiu marcadores conhecidos de teste e dos experimentos DXIL do executável final.
- [Testes](logs/checks-5c6e86d.log) com 84 aprovações por configuração, além do catálogo e do replay de referências. A mensagem de asserção em malformed_payload_never_reaches_unsafe_slice é esperada pelo teste negativo. Não foi executada a suíte de hardware.
- [Compilação](logs/release-5c6e86d.log) de 7 min 13 s em prioridade ociosa, um job. Avisos de código sem uso em BAND_CALLS, adaptive_drop e disc e mensagem informativa do linker. Sem erro de compilação.
- [Sete commits](patches/commits.txt), [patch reversível](patches/changes.patch) e [série Git](patches/series.mbox). O patch foi aplicado e revertido num índice privado com conferência dos dois identificadores de árvore. O [patch de laboratório](patches/gpu-test-only.patch) parte de 9afcaf2 e não faz parte da série da release.

A versão 3.2 está pronta para validação controlada. Não há FPS real da nova revisão. Continuam pendentes a cobertura em ruas inéditas, o custo do menu, a memória sob sessões longas, a aparência sobre a imagem em SDR/HDR e a paridade de movimento, entrada, RT e qualidade visual. A VRAM real não foi medida nesta rodada. Não é possível afirmar que os congelamentos foram eliminados nem que 30 ou 40 FPS foram atingidos.
