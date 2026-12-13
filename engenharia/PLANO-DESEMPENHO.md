# Sant-VI · arquitetura e resultado em jogo

## Objetivo e limites

Extrair o máximo de FPS base sustentado e regularidade na cidade. Primeiro marco de 30 estáveis, depois continuar. Qualidade fixa em todas as etapas, inclusive diagnóstico. Series X, saída 1920×1080, renderização 1280×720, DLSS Qualidade preset K, RT FP32 Full, iluminação alta, reflexos médios e todos os demais parâmetros do perfil preservados. Sem reduzir resolução, geometria, distância, mips, qualidade, iluminação ou quantidade de trabalho do título. Nunca descartar comandos. FG, RR e Frame Warp desligados. Usar telemetria e profiler para separar custos. O teto de 40 FPS do controle permanece nesta comparação. Se começar a limitar a medição, repetir os dois lados com o mesmo teto mais alto e a mesma imagem.

## Decisão após Fluxo

[Seis passagens urbanas em 08e3148](fluxo/RESULTADO.md). Manter B. F reduziu a chamada de envio a 0,095 ms, enquanto a falta de comandos permaneceu em 11,50 ms contra 11,44 em B. Piorou médias e percentis nos dois pares contra B. Estacionar transferência de espera e ajustes de tradutores. Atacar preparação redundante de recursos por geração, começando pelas submissões de uma lista, e localizar o custo gráfico por passe em janela separada. A entrada em 3D continua custando 1,68–1,83 s. O contador de envio foi corrigido no código depois desta medição. Usar a recontagem indicada no relatório.

## Hipóteses anteriores ao ensaio

Na [bateria urbana](campanha-30/RELATORIO.md), B entregou 21,39 FPS, 46,75 ms por quadro e p95 de 58,40 ms. Faltam 13,42 ms na média e 25,07 ms no p95 para 30. Para 40 faltam 21,75 ms na média. A fila gráfica mediu 32,47 ms e o intervalo sem envio 11,54 ms. Mesmo retirar essa lacuna inteira, mantendo tudo mais constante, deixaria aproximadamente 35,21 ms. É um exercício de limite com agregados diferentes. Os 20,54 ms dentro de Execute medem a chamada do título, incluindo espera de tradução, preparação e envio. Sobrepõem-se a trabalho gráfico e a outras threads. Não os somar à lacuna nem atribuir ao driver.

Nas duas passagens B, os registros de preparação da CPU mostram 14,5 e 14,4 ms por quadro. É um contador agregado que exclui parte das esperas de conclusão. As medianas não podem ser subtraídas diretamente de Execute para calcular tempo de tradução. O [mapa do runtime](fluxo/LEIA-ME.md) registra as oportunidades, escalas e incertezas.

O runtime já traduz em paralelo durante a gravação, agrupa envios independentes e usa esperas de GPU para dependências conhecidas. O ponto serial evitável é a junção de todas as traduções na thread do título antes mesmo do envio antecipado. A última lista tardia da [03A](03a-submissao/RELATORIO.md) costuma ser curta. Ela pode refletir atraso do produtor. O protótipo só pode antecipar trabalho que já foi entregue. Se recuperar um quarto da lacuna sem deslocar a espera, seriam cerca de 2,9 ms. Confiança baixa no tamanho do ganho.

## Primeiro experimento concluído

[Fluxo](fluxo/src/crates/larp-gpu/src/list/thin/flow.rs) transfere gerações fechadas para a fila ordenada, que conclui a tradução, separa os recursos e envia. O produtor pode continuar. Preservar ordem, multiplicidade, cortes de espera e vida útil. O protocolo real de reutilização de recursos pelo jogo ainda precisa de validação. Não promover a versão experimental.

Na [campanha](campanha-30/campanha.py) usar o mesmo binário e o mesmo perfil para B (comportamento cumulativo original), D (envio antecipado existente) e F (entrega antes do fim da tradução). Aquecer em W, que usa B com a sonda de etapas de preparação ligada apenas nesta abertura fora do placar e medir B D F F D B. D versus F separa a transferência da espera. B versus F mede o efeito total, incluindo a diferença de agrupamento do envio antecipado. Nenhuma troca de tradutores, prioridades ou Reflex. Dois pares são triagem. Uma regressão de imagem, ordem, estabilidade ou cauda impede promoção. Se só melhorar o tempo de Execute enquanto cresce a espera em Present, fence ou fila cheia, rejeitar o ganho. Se o trabalho ainda pendente for raro, não ampliar a reescrita da junção.

Validar caixa elétrica, palmeiras e NW3, percurso, foco, sensores e quantidade de trabalho. Repetir só falhas de percurso ou leitura previstas. Não escolher tentativas por FPS. Sem apagar travadas, publicar aproximação e transição separadas do trecho comum. Mostrar porcentagem acima de 33⅓ e 25 ms, p95/p99, tempo sob 30 em janelas de um segundo, sequências de atrasos, pausas acima de 100/500/1000 ms, VRAM, FPS pelo tempo total e diferenças pareadas. Comparar imagem e complexidade antes de atribuir diferenças. Preservar o cache global e separar primeira visita, repetições e aquecimento. A medição de 43 s não representa a cidade toda. Confirmar em trajetos maiores, incluindo direção e rota reservada para PSOs.

## Próxima decisão estrutural

- Se o produtor continuar chegando tarde, correlacionar CPU, submissões e GPU na mesma passagem curta via WPR e sonda. Distinguir trabalho de CPU, thread pronta sem CPU, bloqueio e duração nativa. Se o problema for preparação ou cópia, produzir planos por lista em paralelo e só consolidar na ordem de dependência. Tratar descritores indiretos e aliases desconhecidos como conflitos. Não adiantar leitura de dados mutáveis.
- Se o custo gráfico dominar, medir passes completos, sincronizações e trabalho interno em captura separada com PIX e Nsight. Dez por cento da fila equivalem localmente a 3,25 ms. Investigar um grafo de dependências de recursos e barreiras por subrecurso se o perfil justificar. Mais filas de compute sem provar independência podem criar esperas ou ciclos. Escritas da CPU em memória não se tornam automaticamente fences de GPU. Não ativar fusão de barreiras defeituosa.
- Para reaproveitar tradução, primeiro medir a repetição de operações e argumentos por geração, ponderada pelo tempo de tradução exposto. Mesmo fluxo de operações não garante descritores, endereços, estados e recursos válidos. Considerar modelos parametrizados com remapeamento pelo estado atual e verificação exata. Não executar listas nativas antigas pela coincidência de hash.
- Congelamentos continuam como problema distinto. Comparar as mesmas receitas de PSO com e sem blob, em série e em paralelo. Contrastar custo de boot, demanda e primeira visita em região fora da seleção de aquecimento. Nunca pular desenho em compilação.

## Operação

Engenharia privada e resultados em S, builds de baixa prioridade pela fila compartilhada. C apenas para bancada descartável e execução autorizada. Nenhuma dependência de D. Manter saves, dump, instalação pessoal, cache global NVIDIA e D3DSCache intactos. DRS somente leitura. Não alterar clocks, TDR ou antivírus. Seguir regras de privacidade, contas e GitHub, sem publicar código, dados ou capturas. Jogo, captura e controle do PC apenas em nova janela autorizada. Não iniciar sessão elevada para o jogo. Cabe ao usuário conceder elevação ou aceitar termos de ferramentas quando necessário. Testes offline validam mecanismos. Ganho só existe quando medido no jogo.
