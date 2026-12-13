# Migração Vodka 0.5.2 e comparação Clancy 1.7.5

## Autópsia da 0.4.15 CPU

A última sequência registrou a remoção do D3D12 em 22h27min52s UTC. O primeiro erro de textura foi uma alocação de 64 KiB que já recebeu `0x887A0005`. O diagnóstico final registrou `0x887A0005`, tentou obter breadcrumbs e recebeu `0x887A0004` nessa consulta. A fronteira da fila era a submissão 1090369, fence 1152561, com 33 listas. A seguinte, 1090370, ficou em voo. O aviso `NvAPI_DRS_SetSetting: status -137` confirma que o ajuste de 1 GiB faltava naquela execução. A remoção e o aviso tornam a hipótese do shader heap importante, mas o log não contém contagem do heap, série DXGI local ou um marcador de esgotamento. Não é possível distinguir causalmente o shader heap, outras causas de VRAM/driver e as alterações do port. [Aviso](C:/Sant-VI-dev/vodka-20261210/capturas/20261210-180924-619-profunda-cpu-uso/play.err:22) · [Queda](C:/Sant-VI-dev/vodka-20261210/capturas/20261210-180924-619-profunda-cpu-uso/play.err:3373)

Dos 674 resumos do título com ao menos 5.000 draws, as medianas foram **23,25 FPS**, **12,0 ms de preparo** e **9.619 draws** arredondados. A última linha resumida foi **20,1 FPS**, **18,5 ms de preparo** e **6.613 draws**. Houve 227 registros de stall (`graphics_no_depth` em 226), até 869 ms. A espera isolada de **2,4954 ms** do `heapfeed` ocorreu às 21h12 UTC, cerca de 76 minutos antes da remoção. Os 937 resumos de sendprep não reportaram violações de ordem nem dependências não enviadas. Esses contadores cobrem condições específicas. A candidata `b9c94dc` permanece apenas como evidência da sessão. [Espera do heapfeed](C:/Sant-VI-dev/vodka-20261210/capturas/20261210-180924-619-profunda-cpu-uso/play.err:456) · [Último resumo](C:/Sant-VI-dev/vodka-20261210/capturas/20261210-180924-619-profunda-cpu-uso/play.err:3337)

## Triagem de release

| Eixo | Vodka 0.5.2 `9ce1d887` | Clancy 1.7.5 `fa05f2fd` |
| --- | --- | --- |
| Identidade | `vodka.exe` compilado do release com export opt-in de intervalos. Release fornece replacements próprios. | `bin/clancy.exe` oficial no ZIP `Clancy-1.7.5.zip`, SHA-256 publicado na API de releases. Linhagem Clancy 1.7.3/1.7.4, com importações seletivas do larp, incluindo `f5fb9e2` no input. |
| VRAM e FG | Pacing do Streamline, margem de admissão para RR/FG, ring maior de cópias. | Classes de texheap e trim já têm equivalente na Vodka. GPU_UPLOAD pode acrescentar memória local. Nenhuma das releases comprova FG 2× sem erro 39 no nosso perfil de 8 GB. |
| CPU | Deferred lists, async compute e batching de envios. | Cópias de buffer diretamente em GPU_UPLOAD/ReBAR (`b7352bf`), com ganho de espera de cópia medido em RX 7800 XT. A ativação na NVIDIA depende de suporte e configuração. |
| GPU e imagem | Otimizações DXIL, correções de autoexposição RTX 50 e compactabilidade de AS pós-update. | Micromaps de opacidade DXR 1.2 (`568d8d1`, `c15d581`). O modo de quatro estados encaminha regiões incertas ao shader. O fabricante da release ainda não mediu ganho na sua máquina de desenvolvimento. A alocação adicional e a equivalência temporal de sombras precisam ser medidas. |
| PSO | Limites nas filas de compilação e de escrita de blobs sob pressão de commit. | Manifesto de warm start, cache de blobs e receitas. Reaproveitamento no boot e ausência de stalls durante jogo são resultados distintos. |

O Clancy passa para a triagem em jogo por micromaps, GPU_UPLOAD e manifesto. Sua release também diferencia a semântica de `--stream-budget 2800`: substitui o teto total de streaming, enquanto a Vodka preserva o total nativo e reduz categorias. O protocolo mantém o argumento pedido e exige conferir recusas, mips, LOD, geometria, sombras e RT antes de classificar o FPS. [Release Clancy](https://github.com/ka1qux/clancy-larp/releases/tag/v1.7.5) · [Micromaps](https://github.com/ka1qux/clancy-larp/commit/568d8d1f79c5b89b447949103fc6ea15b25d4614) · [Release Vodka](https://github.com/skuza-oss/vodka/releases/tag/v0.5.2)

## Preparação e condição de início

As cinco instâncias descartadas foram arquivadas em S:, conferidas pelo SHA no destino e pela releitura do ZIP e da origem antes da exclusão. A candidata que caiu, a referência instrumentada e o cache `B-sonda/cache` continuam no SSD. Início da auditoria com 37,90 GiB livres e após a limpeza com 39,09 GiB. Após a preparação dos dois braços, 38,39 GiB livres. [Log de limpeza](./migracao052-limpeza-20261210-194330.log) · [Arquivos preservados](./descartadas-0415/)

O build release da Vodka tem `f4c40ca5d014bdbc7ee6045b78c571f339e52db0` sobre a tag solicitada, com uma alteração de 14 linhas no export de intervalos, desligada por padrão. Testes GPU release offline: 272 passaram, 11 ignorados. Os ZIPs em S: batem com o SHA-256 publicado. O runtime oficial do Clancy, a Vodka compilada, os diretórios de cache próprios e as cópias físicas do save de 70% e do save atual estão no SSD. [Build](./migracao052-build-20261210-194425.log) · [Preparação](./migracao052-preparar-r2-20261210-194940.log)

João confirmou o perfil de 1 GiB. A consulta NVAPI somente leitura confirmou `0x40000000` para as três rotas completas dos executáveis. As DLLs Agility, DLSS e Streamline foram pareadas por SHA-256. A Vodka 0.5.2 encerrou o preparo com código 0: 25.753 de 25.985 shaders, todos novos, 25.753 pipelines e 232 entradas puladas. [Execução do preparador](./migracao052-aquecer-20261210-200338.log)

O primeiro boot do Clancy confirmou DXR 1.2, OMM e a capacidade de dimensionar uma estrutura ligada à micromapa. O padrão assa e vincula micromaps, mas mantém os loops de alpha do shader. Remover esses loops depende de opção experimental. A condição da release entra no A/B sem habilitar essa opção. O executável oficial restringe o log a INFO. O preflight do PresentMon também confirmou `Access denied` para ETW. Isso preserva os resumos de frame, GPU e DXGI de origem, mas deixa quantis globais, 1% low, residual detalhado e descartes de mips do executável oficial do Clancy sem uma fonte comparável nesta sessão. [Código OMM](https://github.com/ka1qux/clancy-larp/blob/fa05f2fd4d6a73352b525dcd40aa8b2179fa9c86/crates/clancy-shader/src/emit/omm.rs#L51-L93) · [Preflight ETW](./presentmon-preflight.err) · [Capacidades no boot](C:/Sant-VI-dev/vodka-20261210/profunda-capturas/20261210-203106-587-migracao-clancy-aquecimento/play.err:27)

1. Confirmar com João o ajuste de perfil por executável de **1 GiB** antes de aquecer ou abrir jogo. Usar executáveis e hashes do plano.
2. Aquecer apenas a Vodka com `prepare-shaders --pipelines`, e excluir o primeiro boot do Clancy, que aquece no próprio runtime, da janela comparativa.
3. FG off no save de 70% com cena e câmera pareadas. Comparar intervalos nativos em Vodka, DXGI, GPU/CPU e churn. No Clancy oficial, tentar ETW ou declarar explicitamente a lacuna de quantis globais se o coletor não conseguir observar o processo. Não tratar quantis por bloco como p95/p99 da rodada.
4. Repetir com FG 2× em movimento controlado e imagens pareadas. Usar o 0.4.15 recompilado de referência e o mesmo perfil de 1 GiB para evitar confundir mudança de driver com mudança de runtime. O efeito isolado 512→1024 MiB requer amostras equivalentes sob os dois perfis; o log manual anterior não fornece essa série DXGI.
5. Só partir para retenção de PSO, alocação ou CPU/GPU na base vencedora após classificar estabilidade, imagem e desempenho. A promoção no Vereda depende da revisão do João.

## Resultados da primeira sessão com 1 GiB

Na referência 0.4.15, a amostra FG off completou 30 s. Na 0.5.2, o boot padrão ainda represou a entrada no menu com a fila de PSOs do próprio título. O modo `LARP_LAZY_PIPELINES=1`, documentado para benchmarks, aqueceu a rota com o cache de tradução já preparado e preservou os blobs que cada passagem gravou. O primeiro recorte da 0.5.2 teve 11,96 FPS reais e P99 de 438,41 ms. O recorte de confirmação abaixo usa o cache da rota já reaproveitado. A rua e o ângulo geral aparecem nos dois braços, com variação de pose ociosa, telefone e tráfego. Isso não certifica paridade temporal durante missão ou direção. [Capturas](./resultados/cameras-vodka-off-confirmacao.png)

| FG off, 30 s | Vodka 0.4.15 | Vodka 0.5.2, confirmação |
| --- | ---: | ---: |
| FPS real do título | 20,03 | 21,93 |
| P50 / P95 / P99, ms | 48,01 / 58,96 / 66,41 | 40,23 / 62,46 / 164,93 |
| 1% low, FPS | 5,67 | 1,90 |
| Preparo CPU mediano, ms | 12,4 | 8,8 |
| Trabalho gráfico / lacuna pré-envio, medianas em ms | 32,10 / 14,21 | 31,95 / 8,84 |
| Pico DXGI local / não local, MiB | 7.240 / 1.058 | 7.540 / 1.265 |
| Pico do residual local, MiB | 753 | 977 |
| Descartes de mips em intervalos completos | 1.390 | 1.540 |
| União das esperas de PSO, s | 0,74 | 3,63 |

A 0.5.2 fez +9,5% de FPS real nesse par e a cauda ainda teve pausas maiores. No pico de cada execução, **224 MiB dos 300 MiB de diferença local** vieram do saldo entre DXGI e os pools nomeados. Essa diferença não atribui os bytes a um componente interno. [Dados 0.4.15](./resultados/20261210-203746-212-migracao-ref-off.json) · [Dados 0.5.2](./resultados/20261210-210158-447-migracao-vodka052-off-confirmacao.json)

**FG 2×.** A referência registrou retorno 39 antes do trecho de movimento, com **7.200/7.021 MiB** no snapshot cerca de 54 ms anterior, excesso de **179 MiB**. A janela da referência perdeu foco e não vale como amostra completa de frametime. A 0.5.2 registrou `presented_each=2` antes da janela e depois retorno 39. O snapshot DXGI mais próximo ficou cerca de 2 s antes do aviso, em **6.983/6.967 MiB**. Durante os 60 s com três segundos de movimento, o pico foi **7.682/6.964 MiB**, excesso de **718 MiB**, com 1.397 MiB não locais, 1.257 MiB de residual no pico e 6.933 mips descartados nos intervalos completos. Sem nova confirmação 2× dentro da janela, **17,48 FPS** são do título. As três janelas completas acima não registraram `DEVICE_REMOVED`, com encerramentos comandados pelo coletor. O erro 39 persiste com o perfil de 1 GiB. [Referência FG](C:/Sant-VI-dev/vodka-20261210/profunda-capturas/20261210-210400-987-migracao-ref-fg2x/play.err:445) · [Dados 0.5.2 FG](./resultados/20261210-210658-933-migracao-vodka052-fg2x.json)

## Aquecimento dedicado do Clancy

A primeira partida fria foi fechada normalmente no menu para liberar a fila da Vodka. Ainda havia 58.846 pipelines sendo feitas após cerca de seis minutos. Foram preservados 1.651 arquivos de shaders e 1.708 de pipelines no cache privado. Após autorização do João, o aquecimento foi retomado às **21h16 BRT**, sessão privada `12832`, fila `5552`, com limite de preparação de dez horas. A fila fica com o Clancy enquanto essa sessão dedica o PC à compilação. Os resultados frios são excluídos do A/B. A comparação em jogo do Clancy, a escolha da base final e qualquer promoção estão pendentes. [Marcos do aquecimento](C:/Sant-VI-dev/vodka-20261210/profunda-capturas/20261210-211614-904-migracao-clancy-aquecimento/marcos.log) · [Wrapper da fila](./clancy-longo-fila.ps1)
