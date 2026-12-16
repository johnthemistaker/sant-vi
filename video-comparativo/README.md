# Company Cars • projeto de comparação

**Fase 1 — projeto offline para aprovação.** Nenhuma captura real validada. Os números de tests são artificiais. reports/historical.json é um diagnóstico dos formatos antigos. Não usar esses registros para classificar builds.

## Recomendação de captura

1. Começar com o FFmpeg 7.1 do imageio_ffmpeg, fonte ddagrab (Desktop Duplication, D3D11) no monitor SDR 1920×1080, 60 amostras/s, sem mouse, superfície BGRA diretamente no hevc_nvenc, P3, baixa latência, QP constante 17, 4 superfícies solicitadas, GOP 120, sem B-frames, lookahead ou multipass. Sem microfone, áudio, overlays do jogo ou RTSS. O vídeo contém a tela inteira, inclusive janelas alheias durante as pontas. Usar desktop limpo, notificações suspensas e descartar as pontas da edição.
2. Reserva com NVIDIA App 11.0.9.585, captura manual AV1 1080p60, começar em 80 Mb/s se disponível, sem Instant Replay, filtros, HUD ou indicadores. Salvar temporários e vídeos em S. Capturar a área de trabalho para registrar as cartelas. Bloquear se a política de privacidade, a cor ou o modo de exibição impedir as cartelas. A interface não entrega a relação QPC/PTS. Somente o modo external do coletor é necessário.
3. OBS Studio portátil em S como alternativa posterior. O registro do OBS local aponta para o volume excluído. Logs antigos no perfil do Windows indicam 33.0.3, 1080p60, AV1 e Game Capture D3D12 com textura compartilhada. Para este ensaio usar uma fonte de captura de tela DXGI, 1080p60, NV12, Rec.709 limitado, NVENC HEVC CQP 17 P3, uma passagem, zero B-frames, sem lookahead, ajuste psicovisual, preview, replay, filtros, navegador ou redimensionamento. Game Capture pode injetar hook. Composição da cena e conversão de cor ainda usam GPU.
4. Se o vínculo temporal continuar insatisfatório, um coletor próprio WGC pode usar SystemRelativeTime e associar cada textura ao timestamp QPC do compositor. Pool de frames, conversão e filas NVENC continuam existindo. É uma alternativa de engenharia futura. Se todas as capturas locais afetarem as medições, testar uma saída HDMI já existente para capturadora em outra máquina, preservando frequência, VRR e cor. Não publicar uma tomada afetada como se fosse livre de interferência.

**Por que testar primeiro HEVC.** Controle de filas, encoder, relógio e formato, decodificação offline simples e ausência de cena gráfica extra. Não se conhece o menor consumo nesta placa. O AV1 pode economizar espaço na mesma qualidade. Nenhum codec garante preservação dos mips. Testar a mesma região em movimento, vegetação, letreiros, sombras e gradientes. Se a diferença desaparecer após compressão, reduzir QP ou elevar bitrate igualmente em todas as builds e repetir o piloto.

**Custo.** A imagem BGRA de 1080p ocupa 7,91 MiB antes de alinhamento, NV12 ocupa 2,97 MiB. Quatro imagens BGRA equivalem a 31,64 MiB. São contas de superfície, sem duplicação, alocações internas, contextos ou conversão. Uma cópia BGRA 1080p60 para RAM seria 475 MiB/s em um sentido. Evitar hwdownload, captura via CPU e upload, especialmente no PCIe x8. D3D11 na mesma placa reduz essa necessidade. A duplicação e conversão ainda competem por largura de banda, tempo de GPU e VRAM. O NVENC é dedicado, mas não isola o restante. O custo de CPU inclui ETW, consulta de sensores, coordenação e mux. O NVML global não é um medidor exclusivo do motor 3D.

**Espaço e cor.** S tinha cerca de 50,8 GiB livres no inventário. A 80 Mb/s são 10 MB/s, 1,02 GiB por 110 s ou 12,3 GiB por 12 tomadas, fora do master. QP constante varia muito. Medir o tamanho real do piloto, manter ao menos 8 GiB antes de gravar e reservar espaço para exportação. O coletor interrompe abaixo de 5 GiB. Separar a escrita de mídia da unidade do jogo reduz disputa direta, sem garantir contenção zero. Desativar HDR e Auto HDR na rota aprovada, conferir mesmo monitor, resolução e modo de janela. Comparar uma escala conhecida e quadro estático capturado fora da janela de teste. Conferir preto, branco, gama e matiz. Tags Rec.709 limitado no arquivo não provam conversão correta do RGB. Não corrigir seletivamente por build.

## Piloto após aprovação

- Mesmo sistema, energia, clocks, driver, monitor e aplicativos em todas as repetições. Não executar compilação, processamento de vídeo nem outro gravador em paralelo. Confirmar seed 70% Company Cars, SARC0015/v33 e Player/v25, 15 arquivos, prefixo 0adab480ef5a29bf, a cada abertura. Usar os lançadores existentes da bancada, separadamente. Este projeto não os inicia.
- Conferir no log de cada run os valores do manifesto, heap de shader 1.024 MiB inclusive MiniXS, bibliotecas iguais, overlays desligados e nenhum pipeline em preparo na janela. A aplicação efetiva do heap MiniXS continua por comprovar. Sant-VI requer aquecimento novo com LARP_LAZY_PIPELINES=0 e LARP_PRELOAD_NO_DEPTH=all. O log antigo era 1 e drawn. O aquecimento do Clancy terminou com fechamento da janela. Não é uma tomada válida.
- Primeiro ensaio no trecho de menor folga da Sant-VI. A é PresentMon e sensores sem gravador. B é a mesma coleta com gravação. Repetir A–B–B–A, depois B–A–A–B se houver dúvida. Fazer pelo menos um par de verificação nas demais builds, estender ao bloco completo para a seleção final. Comparar também janelas nativas de uma passagem sem coletor se houver suspeita de custo do ETW.
- Critérios propostos antes de olhar os resultados. Repetir o bloco se os controles variarem acima de 2% em FPS ou 5% no 1% low. Não aceitar perda mediana acima de 2% em FPS, 5% no 1% low ou aumento de P99 acima de 5%. Investigar novos picos, erros ETW, saturação do orçamento, queda persistente da folga, crescimento compartilhado, mudanças de pressão, resolução e cor. Se houver mudança sistemática de qualidade ou paginação, reprovar mesmo com FPS estável. Diferença pequena dentro da variabilidade é inconclusiva. Comparar a alternativa nas mesmas condições. Esses limites são editoriais e não garantem equivalência estatística.
- Para o vídeo escolher a passagem válida mais próxima da mediana das tomadas gravadas de cada build, definir o desempate pela primeira em ordem cronológica e publicar dispersão e identificadores no relatório. O vídeo mostra os números da própria tomada. Não transferir o desempenho da tomada A para a imagem B.

## Rota de 60 segundos proposta

A posição inicial e os marcos da rua não foram observados nesta etapa. No reconhecimento salvar três imagens de referência e o caminho escolhido em design/rota. Não atribuir nomes fictícios a ruas. Se o ponto inicial não permitir o trajeto, fixar outro ponto antes da bateria inteira.

1. Carregar o seed aquecido. Aguardar 30 s com controle liberado e imagem estável. Mesma câmera em terceira pessoa, horário e clima. Fixar o enquadramento do primeiro marco. Descartar spawns incompatíveis.
2. Iniciar o coletor por 110 s. Exibir a cartela pre no desktop, retornar ao jogo e estabilizar antes do sinal de 25 s. No controle A repetir os mesmos passos de foco. Não abrir menus na rota.
3. No sinal, andar em frente sem correr. Usar o primeiro quadro de deslocamento como T0. Manter a câmera sem giro manual. De 0 a 30 s seguir pela mesma calçada até um marco fixo. De 30 a 60 s continuar na mesma direção até o segundo marco. Escolher marcos estáticos com passagem próxima de 30 e 60 s no piloto e congelar seus tempos reais. No segundo sinal terminar o percurso com pelo menos 2 s adicionais de folga. Exibir a cartela post no desktop e deixar o coletor terminar.
4. Alinhar os vídeos uma única vez em T0. Para cada marco medir a diferença do tempo relativo ao piloto. Repetir com desvio maior que 250 ms, colisão, obstrução, mudança de câmera, clima ou percurso. Registrar variação de tráfego. Não esticar tempo, interpolar nem esconder travamentos. No controle sem vídeo o sinal QPC é aproximação da partida humana. Considerar essa incerteza no A/B.

## Ferramentas e comandos

PowerShell na pasta do projeto. Python 3.12, Pillow e imageio_ffmpeg já encontrados. A DLL NVML vem do driver. O executável Console portátil 2.6.1 foi obtido do repositório oficial, assinatura Authenticode válida e SHA-256 809c339627136cb618b1c702a330045614d90bed42a9a4c74f0d817d8142845a. A ajuda foi validada. A permissão ETW do usuário ainda precisa do piloto. FFprobe não é necessário. FFmpeg inspeciona PTS e decodifica os arquivos.

Somente plano e testes offline, sem gravação

    python -B capture.py sant r01 --pid 123
    python -B -X utf8 test_offline.py 4k

**Apenas após aprovação**, com o PID real do processo já em jogo. Usar consoles separados para o coletor e para as cartelas. Os exemplos são tomadas distintas. O monitor 0 precisa ser o primário da RTX e estar em 1920×1080. Interromper caso o arquivo indique outra resolução. Em modo external iniciar o gravador manual antes da cartela e parar depois dela.

    python -B capture.py sant a01 --pid 123 --mode baseline --record
    python -B capture.py sant r01 --pid 456 --mode video --record
    python -B capture.py sant ext01 --pid 789 --mode external --record

Para cada tomada substituir sant/r01 pelo ID respectivo. Cartelas em janela comum em primeiro plano no desktop, com alternância de branco e preto somente antes e depois do trecho. Não usar se houver sensibilidade a flashes.

    python -B sync.py sant/r01 pre
    python -B sync.py sant/r01 post

Depois de encerrar a build, copiar play.err, play.log e config.json da run correta para runs/<id>/<run>/ sem tocar nos originais. Em external, remuxar o vídeo para capture.mkv sem alterar a cadência antes de buscar os PTS. Evitar armazenar cópias de saves. Usar estes arquivos de exemplo para indexar as imagens cerca das duas cartelas e do começo, ajustando os tempos conforme a tomada. Os argumentos são início e duração em milissegundos. O nome de cada JPEG termina no PTS real.

    python -B sync.py sant/r01 frames 1000 8000
    python -B sync.py sant/r01 frames 24000 3000
    python -B sync.py sant/r01 frames 88000 9000

Em sync.json, preencher start_pts_ms com o primeiro quadro da rota. Registrar os oito PTS de transição branco, preto, branco, preto das duas cartelas, em ordem. Os valores abaixo são ilustrativos.

    python -B sync.py sant/r01 fit 3000 3400 3800 4200 93000 93400 93800 94200
    python -B analysis_run.py sant/a01 sant/r01

O ajuste usa o deslocamento mediano dos oito pares PTS–QPC, recusa erro residual maior que 16,67 ms e mantém a velocidade. As cartelas datam o retorno de DwmFlush. Isso testa o caminho de desktop e a deriva, sem provar latência absoluta do conteúdo na tela ou identidade entre Present e scanout. Confirmar o caminho do jogo com o modo de apresentação e transições visíveis. Se uma cartela não aparecer ou o relógio mudar, repetir. start_qpc do controle é gravado no sinal de 25 s. Revisar pm.log, ffmpeg.log, cobertura e troca de swapchain. Em caso de mais de uma, escolher explicitamente a cadeia principal do jogo em swapchain, sem misturar janelas.

Preencher middle_offset_ms e end_offset_ms pelo desvio dos marcos. Somente marcar verified como true depois de verificar entrada, cor, perfil, aquecimento, sincronismo, rota e aprovação A/B. A auditoria automática complementa essa revisão. Não detecta toda perda ETW nem imagens duplicadas pelo capturador. Inspecionar em movimento, confrontar com presents exibidos e verificar cobertura do arquivo externo, que não tem pts.txt. Conferir também a identificação do executável completo quando Vodka e Sant usarem vodka.exe.

    python -B compose.py

## Edição em três partes

Escolher run em builds.json. O master silencioso 3840×2160 a 60 fps usa libx264 CRF 16, yuv420p e Rec.709. Cada página em exports inclui um MP4, o JSON de auditoria com o frame e os limites do recorte, e uma pasta com três PNGs. O processo recusa sobrescrever o vídeo. As durações padrão são 60 + 10 + 12 segundos. Todos os cortes são secos, sem alteração da velocidade das tomadas.

O compositor usa uma única grade de 48 px nas laterais e intervalos de 24 px em 1080p, dobrados em 4K. Os três capítulos compartilham cabeçalho, número de seção, tipografia e identificação das builds. O vídeo mantém os cortes diretos. Só o relógio, o progresso e a telemetria acompanham a passagem do tempo. A versão anterior da composição e seus exemplos estão preservados em design/antes-taste.

1. **Comparativo de builds.** Três colunas de 592 px com FPS e 1% low lado a lado ou grade 2×2 com imagem de 576×324 px por build em 1080p. A curva cobre 5 s com eixo fixo de 0 a 100 ms e marca a última leitura. O contador de picos acumula a rota completa. Com quatro participantes, os indicadores ficam ao lado de cada imagem e o gráfico ocupa a largura do painel abaixo dela. CPU Prep é o último valor em ms preparing da janela nativa, com validade de 7 s. Um traço indica ausência de leitura válida. Os eventos de pressão determinam o nível exibido. Mostram-se memória local, orçamento e compartilhada do processo em GB decimais a partir dos MB do log, separados da leitura global do NVML.
2. **Zoom em detalhes.** O quadro congelado corresponde a zoom.at_s segundos de rota, arredondado ao quadro mais próximo da timeline comum, antes da redução para o mosaico. Os PNGs de gameplay e zoom usam o mesmo instante. O resumo usa o trecho inteiro. O centro zoom.center é [x, y] em pixels da origem 1920×1080 com origem no canto superior esquerdo. Os valores iniciais servem de exemplo até reconhecer a rota. Ajustar zoom.subject, zoom.description e zoom.seconds. O retângulo branco na miniatura da primeira build representa a região aplicada a todas. Cada pixel do recorte ocupa 2×2 pixels na saída, por vizinho mais próximo. A área depende da largura de saída e do número de participantes. Em 4K são 592×532 pixels de origem para três e 438×532 para quatro. O programa rejeita áreas fora da imagem. A VRAM é a amostra vigente nesse instante.
3. **Resumo geral.** Barras ordenadas pela média de FPS. A escala parte de zero e cobre o maior resultado. Os cartões incluem 1% low, frametime médio e pico amostrado de VRAM local. A nota de arquitetura acompanha o cartão de cada build. A conclusão calcula a diferença entre maior e menor média da página, respeita empate na precisão exibida e informa a pressão máxima registrada durante a rota. Não infere diferenças de nitidez ou causa a partir da memória. Ajustar summary_seconds para o tempo de leitura.

O manifesto separa version e commit, define color e low_color, além dos campos editoriais tag, pool, detail e note. Antes de marcar verified, conferir o hardware e esses metadados contra a sessão. Somente métricas e eventos saem automaticamente da telemetria. O modelo Vodka reserva o verde e fica bloqueado na produção até a identificação do commit.

As prévias tests/live-N.png, tests/zoom-N.png, tests/numbers-N.png e tests/demoN.mp4 são geradas por test_offline.py. Para auditar o layout, o teste usa a primeira cena da referência visual recebida como fundo estático igual para todos. Os dados e o nível de pressão são sintéticos. O zoom preserva as limitações dessa referência, sem introduzir desfoque por build. O MP4 curto a 12 fps serve só para revisar os cortes e gráficos. O teste opcional 4k também codifica e decodifica trechos curtos a 60 fps, sem iniciar hardware de captura.

Para mais builds, copiar design/vodka.json para a lista builds, definir ID único, nome, versão, executável, tomada e notas verificadas. Fornecer a mesma estrutura de entrada. A quinta gera páginas 3+2, as seguintes se distribuem em páginas de até quatro. Para formatos nativos novos, fornecer play.err normalizado com os formatos reconhecidos em telemetry.py ou acrescentar um adaptador de fonte. Não presumir a arquitetura da futura Vodka. Não é necessário alterar o layout, as métricas nem a linha do tempo.

O teste também verifica a grade, as caixas dos textos em posições distintas da rota, os campos sem leitura e as duas fronteiras de corte no MP4. Ver reports/offline-taste.txt e a amostragem de contraste em reports/contraste.txt. A verificação visual se aplica aos quadros renderizados, sem dependência de um site.

## Métricas auditáveis

- Mesmo PresentMon Console com --v1_metrics --qpc_time por PID. QPCTime em ticks no início de Present, msBetweenPresents, Dropped e SwapChainAddress. FG deve estar desligado. FPS do aplicativo é 1000 / média dos intervalos que terminam em [T0,T0+60). Incluir presents não exibidos na cadência submetida e reportar suas contagens em separado. Conferir msUntilDisplayed e msBetweenDisplayChange no CSV quando aplicável. Um quadro do arquivo nunca vale como prova de um frame renderizado. A origem temporal do gráfico é a submissão do aplicativo.
- FPS móvel de 1 s, gráfico de frametime dos últimos 5 s até 100 ms com picos superiores destacados. 1% low acumulado após 100 intervalos, calculado por 1000 / média dos ceil(N/100) maiores intervalos. P99 pelo posto mais próximo superior. Pico acima de 50 ms e de duas vezes a mediana de até 30 intervalos anteriores. Nos primeiros dez usar acima de 100 ms. Unir consecutivos. São critérios explícitos de análise.
- GetSystemTimes para CPU do sistema e NVML para GPU e VRAM globais, consultados a cada 200 ms. A janela interna de utilização pode ser maior. A memória do processo vem do orçamento e uso local e compartilhado DXGI registrado pelo próprio jogo, mantido até nova amostra por no máximo 12 s. Não somar o uso global e o do processo. Não confundir shared com paginação demonstrada. Sem interpolação de picos inexistentes.
- Sant-VI antigo registrou 4.351 intervalos brutos e mínimo de 72 MB livres no orçamento em uma amostra de 6.856 / 6.928 MB. Esses intervalos internos são para auditoria, sem equivalência automática ao Present do Windows. MiniXS quente atingiu pressão 4/4 com 2.799 / 2.800 MB. O valor de aproximadamente 950 MB de economia veio do relato da bancada e não foi isolado neste ensaio. Não anexar esse ganho à tomada. Apenas indicar o nível registrado, o pool, a categoria principal e a arquitetura confirmada de cada projeto.

## Referências de implementação

- [Filtro ddagrab e limitações de cadência](https://ffmpeg.org/ffmpeg-filters.html#ddagrab) e [implementação 7.1](https://github.com/FFmpeg/FFmpeg/blob/n7.1/libavfilter/vsrc_ddagrab.c)
- [NVIDIA sobre FFmpeg, multipass e uso de memória](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.1/ffmpeg-with-nvidia-gpu/) e [gravação AV1 no NVIDIA App](https://www.nvidia.com/en-us/geforce/news/gfecnt/202411/nvidia-app-download-and-features/)
- [OBS sobre custo de composição e sobrecarga de GPU](https://obsproject.com/kb/encoding-performance-troubleshooting)
- [Console PresentMon 2.6.1](https://github.com/GameTechDev/PresentMon/releases/tag/v2.6.1) e [campos reais do CSV](https://github.com/GameTechDev/PresentMon/blob/v2.6.1/PresentMon/CsvOutput.cpp)
- [Memória DXGI](https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_4/ns-dxgi1_4-dxgi_query_video_memory_info), [utilização NVML](https://docs.nvidia.com/deploy/nvml-api/620/api/structnvmlUtilization__t.html), [DwmFlush](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/nf-dwmapi-dwmflush) e [QPC no WGC](https://learn.microsoft.com/en-us/uwp/api/windows.graphics.capture.direct3d11captureframe.systemrelativetime)

