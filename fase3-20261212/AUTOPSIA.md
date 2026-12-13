# Sant-VI • evidências da Fase 2.5 e decisões de migração

Na RTX 5060 Ti 8 GB e Ryzen 5 8400F, o primeiro problema comprovado foi bloquear o desenho ou o dispatch enquanto o driver materializava PSOs desconhecidos do seletor. Também houve chamadas lentas com blob válido. Remover apenas essas esperas não bastaria para atingir 30 FPS na rodada instrumentada.

## Intervalos de Present do título nas quatro execuções originais

| Sessão | Intervalos | s | FPS | p50 ms | p95 ms | p99 ms | Máx. ms | >100 / >500 / >1000 ms | DXGI no pico, usado/orçamento MiB | Acima | União PSO s |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|
|01 9d90fec 30|3559|203,46|17,49|37,39|95,32|365,83|11605,82|173 / 22 / 11|7042 / 7001|7/22|68,12|
|02 c04efd1 30|4957|263,75|18,79|34,96|69,05|255,61|19313,44|144 / 19 / 11|7067 / 7035|3/25|83,82|
|03 c04efd1 40|4912|210,07|23,38|37,05|66,56|98,42|4470,88|49 / 12 / 6|7078 / 7046|3/22|21,01|
|04 c04efd1 30 instrumentada|4665|216,86|21,51|38,90|67,86|105,51|9912,01|54 / 7 / 4|7160 / 7024|17/22|34,12|

Recortes de analisar.py em evidence/sessoes. A soma de interseções usa união temporal por intervalo, sem contar duas vezes workers concorrentes. As primeiras três sessões têm limiar de registro de espera de aproximadamente 50 ms. A quarta usa os eventos detalhados. São trajetórias, durações, condições de driver e custos de coleta distintos. Acima conta amostras DXGI e não fração exata do tempo. Não há causalidade de falta de VRAM dedutível só do orçamento. Os números não são medidas do monitor.

## Respostas sobre os congelamentos

* Em 02, 143 de 144 pausas acima de 100 ms coincidem com espera. O frame 4358 chegou a 19,313 s. Duas receitas compute (prefixos f1b6267 e 374523b), ausentes das 88 prioridades, custaram 11.899,572 e 7.364,830 ms de Create sem blob. Outra pausa de 12,514 s também envolve compute. costs.s25 guarda máximos por identidade e variante, portanto a associação com quadro usa também o log. Não se devem somar indiscriminadamente esses máximos.
* Em 04, 47 de 54 pausas acima de 100 ms coincidem com esperas. O frame 3039 tem 9,912 s, dos quais 9,872 s sobrepostos a PSO e dois computes frios de aproximadamente 5.083 e 4.758 ms. No 2590, dois gráficos com blob válido levaram cerca de 6.352 e 5.917 ms em paralelo. Todas as 21 publicações de pelo menos 100 ms do recorte estavam fora das 88 receitas, nove com blob e doze sem. As 14 reconstruções após descarte chegaram a 98,264 ms. A pressão merece tratamento, mas a evidência não atribui os segundos perdidos a essas reconstruções. Mesmo retirando toda a união das esperas, 4665 / (216,861 − 34,120) dá 25,53 FPS, teto aritmético para essa intervenção isolada.
* A timeline de 918.474.816 bytes forneceu 12.419.324 registros sem perda reportada. O alinhamento é por tempo, pois o ordinal do intervalo e o frame corrente deslocam-se em uma posição. Dos sete casos sem espera sobreposta, o frame 2059 chegou a 1,224 s, com aproximadamente 777 ms em uploads, 402 ms em envio e 34 ms em thin. RT ficou em 0,81 ms e COPY em 1,55 ms. Os cerca de 801 ms de notSent se sobrepõem e não podem ser somados. Nos frames 2236 e 3860 destacaram-se slots (57 e 90 ms), em 2648 e 2933 a espera thin (109 e 75 ms). A versão anterior não distinguia todos os subtipos de upload. Não há evidência suficiente para retirar fences, pular esperas ou ativar FIFO por esse dado.
* Em 03 o relógio manteve 25.000 µs nas cinco configurações, com pedido do título de 16.667 µs. Dos 4.912 intervalos, 4.300 excederam 25 ms (87,54%). O limitador estabelece o intervalo mínimo. O ritmo efetivo ficou em 23,38 FPS.

## O crescimento dos caches

| Rodada | Novos blobs | Novas traduções | Total |
|---|---:|---:|---:|
|01|49|8|57|
|02|81|18|99|
|03|90|28|118|
|04|93|22|115|

Diferença de caminhos dos inventários inicial e final. Nos três B há 36 criações frias recorrentes do catálogo de 88, sendo 23 base e 13 quad. Apenas sete desses blobs aparecem entre as adições de A. Apenas 5, 5 e 6 antecipações tiveram consumo observado nos perfis B. O seletor ampliou gravações sem cobrir as piores chamadas. A rota e as traduções de primeira utilização também variam. Não é justificável atribuir todo o delta a desperdício.

## Decisão de engenharia

A [Vodka v0.6.1](https://github.com/skuza-oss/vodka/releases/tag/v0.6.1) em a3afc7a altera 21 arquivos (+1222/−97) sobre 88d765f7. Restaura o shader original da iluminação da boate e ignora a substituição antiga, compartilha arenas de textura, serializa crescimento por tipo de heap e introduz residência assíncrona com espera nas filas, além de melhorias no alocador, uploads e armazenamento. O alias por tiles, detiling BC e a escrita direta já pertencem à linhagem 0.6. A comparação está em evidence/v061.diff. Referências LarpCity 0992f555 e Clancy a614cb13. O #5692 está parcial, com segregação de tiles fixos RT de 4 MiB e blocos de 64 MiB na placa de 8 GB. Não inclui a realocação completa dos chunks vivos de geometria. O braço combinado anterior passou de 3,50 para 7,56 ms de recriação. Não migrei essa via nem movi AS vivas.

A nova política une a demanda de base e quad de sessões privadas às 3.417 chaves anteriores resolvidas e às descrições compute do título. O plano traz 3.742 pares e há 83.515 descrições deduplicadas para consulta. Seleção e criação são separadas. O runtime usa a assinatura e o manifesto nativos, compartilha por chave, promove pedidos reais e mantém objetos enquanto o orçamento de RAM permite. O histórico nativo de desenhos e quads acompanha o plano. O preload traduz shaders separadamente. Não importei VSH1 ou binários do driver de outra versão. Foram preparados 25.753 de 25.985 shaders em 271 s, com 232 ignorados pelo preparador. Nenhum PSO foi criado nessa etapa.

Simulação sem observar a própria sessão, em evidence/plan.json e holdout.txt, mede apenas cobertura de identidades. Usar só as sessões de treino cobre 0/4 bloqueios ≥500 ms em 04. Acrescentar R4 leva a 2/4, e incluir compute a 4/4. Nos outros recortes a estratégia ampliada cobre 39/40 e 7/18. Isso não garante residência, tempo de carga ou cobertura de rotas inéditas.

A pasta evidence contém autopsy.json, timeline.json, costs2/3/4.json, publications.json e os pareceres técnicos. A pasta arquivo contém os logs preservados e o inventário da limpeza. Foram liberados 24,30 GiB ao remover as 33 árvores descartáveis verificadas de 11 sessões, restando então 27,87 GiB em C. Não foram removidos saves originais, dependências oficiais ou caches globais.
