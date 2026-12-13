# Fluxo · comparativo urbano de 13/12/2026

**Decisão** — manter B, com envio antecipado e Fluxo desligados. O jogo devolveu a chamada de envio mais cedo em F, mas não produziu quadros mais cedo. F perdeu 1,01 e 0,69 ms por quadro para B nas duas metades e piorou os dois percentis nas duas. Contra D o tempo médio mudou de sinal. Duas passagens por braço sustentam a decisão de não promover, com incerteza sobre diferenças pequenas.

## Resultado entre caixa elétrica e NW3, passando pelas palmeiras

| Medida | B · controle | D · envio antecipado | F · Fluxo |
|---|---:|---:|---:|
| FPS ida / volta | 21,95 / 22,41 | 21,56 / 21,81 | 21,47 / 22,07 |
| Quadros / segundos | 1.870 / 84,32 | 1.840 / 84,84 | 1.845 / 84,74 |
| FPS pelo tempo total | 22,18 | 21,69 | 21,77 |
| Média em ms | 45,09 | 46,11 | 45,93 |
| p95 / p99 em ms | 54,66 / 61,37 | 57,23 / 63,66 | 56,14 / 62,52 |
| Intervalos acima de 33⅓ ms | 98,29% | 97,77% | 98,21% |
| Intervalos acima de 25 ms | 99,95% | 99,67% | 99,73% |
| Janelas de 1 s abaixo de 30 FPS | 100% | 100% | 100% |
| Maior sequência acima de 33⅓ ms | 278 | 208 | 142 |
| Pior quadro em ms | 85,82 | 108,89 | 79,41 |
| Pausas acima de 100 / 500 ms | 0 / 0 | 2 / 0 | 0 / 0 |
| Pico local de VRAM em MiB | 6.897 | 6.869 | 6.943 |
| Menor folga no orçamento em MiB | 42 | 50 | −41 |

Os percentis usam os intervalos brutos reunidos por braço. As janelas avançam a cada 100 ms e nunca cruzam uma troca de passagem. A sequência máxima de atrasos diminuiu em F, mas não surgiu nenhuma janela a 30 FPS. A ultrapassagem de 41 MiB em F ocorreu apenas na primeira passagem. Não estabelece causalidade.

## Caminho de execução

Média das medianas de blocos das duas passagens, em ms por quadro. Os relógios abaixo se sobrepõem.

| Contador | B | D | F |
|---|---:|---:|---:|
| ExecuteCommandLists emulado | 19,82 | 5,04 | 0,095 |
| Present do título | 2,06 | 8,28 | 10,77 |
| Espera da fila antecipada dentro de Present | — | 6,24 | 8,70 |
| Preparação | 13,85 | 14,55 | 14,70 |
| GPU sem envio | 11,44 | 12,36 | 11,50 |
| Fila gráfica | 31,14 | 31,59 | 32,44 |
| Desenhos por quadro | 11.812 | 11.610 | 11.900 |

F transferiu cerca de 8,75 lotes por quadro. Em média 34 posições de lista estavam pendentes na entrega e 17,46 na retirada. A junção custou 2,57 ms na thread de envio. A espera em Present cresceu 8,71 ms em relação ao controle. A diferença restante de Execute não pode ser alocada subtraindo os contadores. O custo gráfico também foi 1,30 ms maior em F. Câmera, carga da cena e agrupamento podem interferir. O teste não demonstra que a transferência foi a causa de toda a diferença.

O executável 08e3148 usava o número de quadros do último período de cerca de 1 s para dividir acumulados de cerca de 5 s na linha de envio antecipado e Fluxo. A [apuração](apuracao/resumo.txt) reverte a divisão impressa e usa o número de intervalos do mesmo bloco de apresentação. Há pequena imprecisão de arredondamento. A contagem de drenagens converge para uma por quadro. A falha não afeta os intervalos, a linha da chamada do título, a medição de GPU ou as etapas da sonda. Usar os resultados em apuracao em vez dos contadores auxiliares de resultados/rodada.jsonl, prazos.json e resumo original. A correção de origem 1b62779 passou no cargo check de release com testes. O ramo recebeu a identidade de main em 6d38eb7, também verificada com cargo check. A nova revisão não foi executada em jogo. A instalação pessoal permanece intocada.

## Experiência completa e controle

Incluindo o quadro que cruza a criação do DLSS e seguindo até NW3, houve 9, 12 e 8 pausas acima de 100 ms em B, D e F. Cada uma das seis partidas teve uma pausa acima de 1 s na entrada em 3D, de 1,683 a 1,826 s. Após a entrada, 21 pausas acima de 100 ms na aproximação e duas no trecho urbano. Só duas das 23 coincidiram com um intervalo registrado de PSO. Nenhuma acima de 500 ms depois da transição. O percurso aquecido continua sem testar primeira visita em área inédita.

O mesmo executável foi usado do aquecimento ao fim. SHA-256 a2cb7679fa1279161c74c09342b53ed2c4476e5089b9ff17f2456b77caba5e9c. Série W B D F F D B, com W fora do placar. Perfil Series X, 1080p, render 1280×720, DLSS Qualidade K, RT preservado, Reflex Boost, seis tradutores, FG e RR desligados, sem descarte registrado. Seed privado e perfil com hashes fixos. Cache global preservado, DRS idêntico. Sem PIX, Nsight ou WPR nesta rodada.

Foram 11 aberturas. Duas W perderam uma leitura de banda de DRAM no trajeto, uma F marcou 50/60/69 e uma D encontrou obstáculo na saída. As quatro ficaram fora. Antes de B fixei o tratamento para todos os braços. Apenas falha isolada do contador de banda de DRAM é admissível, mantendo ao menos 98% de leituras completas e lacunas menores que 1 s, com foco obrigatório em todas. Excluídas 1 de 333 amostras B, 3 de 329 D e 1 de 336 F. Nenhum intervalo de quadro foi excluído por falha desse sensor. As três passagens de volta têm todas as leituras.

Conferidos os três marcos 50, 59 e 69 em todas as passagens. As 18 miniaturas do replay, salvas em 768×432, foram comparadas localmente por pontos correspondentes. Há variação de câmera e posição. A verificação confirma o percurso e as opções efetivas. Não prova equivalência pixel a pixel, ausência de cintilação ou integridade de todos os recursos.

## Próxima decisão de arquitetura

W registrou 10.225 submissões em 847 intervalos. A etapa de uploads somou 5,39 ms por quadro, a fase order 4,96 ms, steps_flush 4,33 ms e a emissão final 1,47 ms. A sonda também mede trabalho antes da preparação e dentro de chamadas auxiliares. O tempo de order inclui object_send e preparação de sombras de memória. Uploads inclui verificações de objetos, barreiras e sinalização de cópias. Não atribuir esses custos integralmente ao driver, à DMA ou a fences.

1. **Recursos por geração.** As 2.569 submissões com uma lista somam 4,36 ms, incluindo 2,31 de order e 1,36 de uploads. Primeiro discriminar preparo fixo, varredura de objetos e transferências necessárias. Prototipar preparação incremental de pendências por recurso e lote com validação por versão. Preservar o caminho conservador para aliases e escritores desconhecidos. Evitar 25% do custo total desses lotes equivaleria a 1,09 ms local. Para ter escala, a intervenção precisa atingir também os lotes grandes. Um quarto de order e uploads em toda a rota valeria 2,59 ms locais.
2. **Compilador por blocos.** Medir repetição real e custo exposto antes de investir. Mesmo eliminar os 2,57 ms da junção em F não garante redução do tempo de quadro. Estacionar a reescrita da fila de tradução isolada.
3. **Geometria, RT e sincronização.** Medir os passes em captura separada. Dez por cento de 31,14 ms seriam 3,11 ms locais. Atacar famílias de trabalho e dependências verificadas. Congelamentos de entrada e PSOs inéditos exigem medição própria.

Faltam 11,76 ms por quadro na média de B e 21,32 ms no p95 para 30 estáveis. Mesmo o limite ilustrativo de retirar 11,44 ms sem envio deixaria cerca de 33,65 ms por quadro. Para 40, a fila gráfica sozinha excede 25 ms em 6,14 ms. São cenários de sensibilidade com estatísticas agregadas diferentes, sem soma de ganhos.

## Evidência local

[Resultados agrupados](apuracao/bracos.csv) · [Passagens e transição](apuracao/passagens.csv) · [Pares e tentativas](apuracao/resumo.txt) · [Marcos](apuracao/marcos.csv) · [Recontagem](../campanha-30/apurar_fluxo.py) · [Análise dos contadores](../campanha-30/rodada.py)
