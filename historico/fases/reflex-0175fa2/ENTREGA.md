# Sant-VI 3.2 · Reflex 2 Frame Warp

Candidata privada a1f94effe3a94254f6b2d21b64c8bfaf08408ef4 na branch local `sant/reflex-0175fa2`, sobre `0175fa2`. Fonte em [p0](S:/Sant-VI-dev/fase3-20261212/p0). Implementação inicial `9a959a4`, conferência do módulo carregado, testes em 1080p e painel F9 em `a1f94ef`. [Patch de código, sem a DLL](reflex.patch).

## Dois perfis e um único contraste

Abra um dos atalhos em [C:/Sant-VI-dev/reflex-32](C:/Sant-VI-dev/reflex-32) com duplo clique normal. Feche o Vereda e qualquer outra partida antes. Mantenha a janela do atalho aberta até a coleta terminar. Não abra o executável avulso.

- [01 · Controle B com Reflex Boost](C:/Sant-VI-dev/reflex-32/01%20-%20Controle%20B%20-%20Reflex%20Boost%20-%2040%20FPS.cmd) fixa Frame Warp em 0.
- [02 · B com Reflex Boost e Frame Warp experimental](C:/Sant-VI-dev/reflex-32/02%20-%20B%20-%20Reflex%20Boost%20%2B%20Frame%20Warp%20EXP%20-%2040%20FPS.cmd) solicita Frame Warp em 1. Para voltar ao controle, encerre a partida e use 01. Não compare o 02 diretamente com o 01 de outra pasta.

Os dois perfis usam a mesma release, GPU, fonte de progresso e plano B. Pedem 40 FPS, Series X, 1920 × 1080, DLSS Quality K a 2/3, Full, RT indexado, FRONTIER 640, REFILL e PIN_CACHE. FG, XeFG e RR ficam desligados por ambiente, mesmo com a entrada antiga de FG 2x no INI. UMAD, ISSUE e WATCH_BATCH ficam desligados. As opções do manifesto diferem somente em LARP_FRAME_WARP. Caminhos graváveis e identidades dos diários são distintos. O limite de FPS é um pedido de configuração, sem garantia de taxa sustentada.

Cada perfil começa com o save normal SARC0015 v398 da sessão das 17h40. As cópias já existentes foram preservadas. Cada uma inicia com 26050 traduções, 5627 blobs e 1999 observações com o mesmo conteúdo inicial em diário próprio. O índice mutável warm-manifest-v1.bin da origem não foi compartilhado. A primeira abertura pode ter trabalho adicional. As partidas persistem separadamente em [01](C:/Sant-VI-dev/reflex-32/perfis/01) e [02](C:/Sant-VI-dev/reflex-32/perfis/02). Trocar de perfil não transfere progresso. Não há dependência de S: ou D: para jogar. Continuam necessárias as dependências instaladas no C:, incluindo o jogo, o driver, Python 3.12 e PowerShell.

## O que entrou

A referência de comparação foi [Clancy 1.8.1](https://github.com/ka1qux/clancy-larp/blob/d2050385f5f13f4beded0bcc384a51bb8c446dd9/crates/clancy-gpu/src/latewarp.rs). Na consulta de 12/12/2026, a [ponta pública](evidence/clancy-remote.txt) ainda coincidia com d2050385. A Sant conserva sua sessão NGX, o caminho próprio de câmera e a calibração de mouse e controle. O registro de Reflex Boost da instalação pessoal indica gerenciamento da fila de baixa latência. O novo teste acrescenta a intervenção na imagem antes da apresentação.

- O perfil fornece um único componente local autenticado. A validação fora do runtime usa tamanho, versão, SHA-256 e assinatura do certificado NVIDIA. O runtime exige o hash BLAKE3 fixado e compara o caminho canônico do módulo carregado após CreateFeature. Um mapa de parâmetros alocado não basta para comprovar criação, avaliação ou apresentação.
- [Gate NGX](S:/Sant-VI-dev/fase3-20261212/p0/crates/larp-gpu/src/framewarp/gate.rs) lê disponibilidade, requisito de driver, versão mínima e resultado da inicialização. A integração verifica o layout de parâmetros e o acesso à câmera. Em caso de bloqueio, mantém a apresentação original. O Boost é independente. Uma DLL ausente ou adulterada interrompe a verificação de integridade do pacote antes de qualquer boot. Não copie versões alternativas nem ignore o manifesto.
- [Framewarp](S:/Sant-VI-dev/fase3-20261212/p0/crates/larp-gpu/src/framewarp.rs) usa os instantes da entrada já consumida e amostras mais novas. Mantém calibração por eixo, amortecimento e proteção contra recuo durante um giro contínuo. Rejeita entradas antigas, giros mínimos, cortes e estados incompatíveis. O limite máximo radial é 1,9°, reduzido conforme intervalo, zoom e modo de câmera. A transformação mantém a posição da câmera, sem deslocamento orbital do personagem.
- [Captura de entradas](S:/Sant-VI-dev/fase3-20261212/p0/crates/larp-gpu/src/dlssfg.rs) reutiliza as cópias do caminho de reconstrução com FG desligado. A lista em voo mantém referências ao objeto NGX, saída, reserva das entradas e cena. Trocas de modo ou tamanho invalidam a geração e preservam os recursos das listas anteriores. Uma falha bloqueia novas tentativas naquele estado em vez de insistir a cada quadro.
- [Apresentação](S:/Sant-VI-dev/fase3-20261212/p0/crates/larp-gpu/src/host.rs) usa a cena reprojetada somente quando a avaliação e as guardas permitem. Depois compõe as camadas de interface e o overlay. FG ativo suspende o caminho para impedir dupla reprojeção. A contagem de aplicados exige que a cena tenha entrado na composição e que Present retorne S_OK. O retorno não mede o instante físico em que a tela acendeu.

## Como reconhecer o resultado

Abra o F9 completo, duas pressões se estiver inicialmente oculto. A barra compacta não contém os contadores. No F10, aba Imagem, role até Reflex 2 Frame Warp. O valor é fixado pelo atalho. Com o menu aberto, a câmera pode estar suspensa. Feche-o para avaliar giros. Observe os campos de estado, avaliações, apresentações e falhas.

| Indicação | Interpretação |
|---|---|
| Desligado | Esperado em 01 |
| Solicitado ou Calibrando | Ainda sem confirmação de aplicação naquele instante |
| Suspenso | Verifique menu, entrada, movimento, corte de câmera, FG ou Present. Sem giro é normal em repouso |
| Indisp. | Motivo informado pelo painel e pelo log. Não contar como prova de Frame Warp |
| Aplicado | Procure o contador de apresentações subindo em giros e confirme a linha de composição no log |

Sob `perfis/01/sessoes` ou `perfis/02/sessoes`, abra os logs da sessão. Em play.err procure `Sant Reflex 2 NGX capabilities`, `Sant Reflex 2 module verified`, `NGX feature 15 created` e `Sant Reflex 2 composition`. A última linha é emitida na primeira apresentação válida, a cada 120 apresentações válidas e nas falhas de apresentação. Registra frame, evaluated, composed, applied, failures, skipped, watermark_age_ms e rotation_deg. Os totais da última linha podem ficar abaixo do fim da sessão. A idade indica o tempo considerado pelo preditor. Não é latência de clique, giro até o fóton ou custo isolado da GPU. Este último está identificado como unmeasured.

## Roteiro manual da rodada

1. Faça Reflex 01 → 02 com o mesmo ponto inicial, câmera, sensibilidade, dispositivo, clima e aplicativos. Anote o tempo de carregamento em separado. Comece a pé em primeira pessoa e gire suavemente por uma rua com postes, grades e placas. Alterne movimentos lentos, reversões e paradas. Faça movimentos naturais, sem automação.
2. Em cada perfil repita os mesmos 60–120 segundos com o mesmo dispositivo. Confira se a rotação parece responder mais cedo sem recuar ao parar. Observe bordas, buracos, arrasto, duplicação, zoom, mira, legendas, radar e estabilidade do HUD. Repita em terceira pessoa, veículo, transição de câmera e ida e volta do F10. Teste mouse e controle em passagens distintas. Se o contador ficar parado em movimento ou houver falha, preserve os logs e use 01.
3. Se houver diferença aparente, repita em ordem 02 → 01 em condições equivalentes. Separe a primeira volta das voltas aquecidas. Compare tempo de quadro, p95, p99, VRAM e estabilidade na mesma rota. Para quantificar resposta, use gravação externa de alta velocidade enquadrando o dispositivo e a tela, com repetições. Separe início do movimento até a primeira resposta visível de clique até ação. A correção atua no giro visual, não na simulação.
4. Para as [variantes de mesh](C:/Sant-VI-dev/experimentos-32), reinicie pelo 01 daquela pasta e faça 01 → 04 → 05. O 04 combina UMAD e ISSUE. O 05 acrescenta WATCH_BATCH. Use 02 (UMAD) e 03 (ISSUE) para separar efeitos. Os dois grupos podem ser avaliados na mesma rodada, em processos separados. Nenhum atalho fornecido combina Frame Warp com essas otimizações. Os controles têm executáveis e diários independentes.

## Verificação offline

- Release x64 compilada em modo release com dependências locais e Cargo bloqueado. SHA-256 do executável **af21393fcff1c1cfc68af148d9926cab0a91dac72f75b09581d88fce377b8298**. O marcador de build corresponde à revisão. O arquivo de dependências contém o backend e a interface. O teste de GPU foi excluído da release e o executável de teste retirado do diretório de uso.
- Componente local da NVIDIA 310.7.0.0, 931.952 bytes. Caminho efetivamente carregado no segundo ensaio **C:\Sant-VI-dev\reflex-32\Jogar\bin\latewarp\nvngx_latewarp.dll**. SHA-256 **4cd075c1602458f731480db39c8c84965fb15c36e77c5ecc3304a6c199a893d2**. Assinatura Authenticode conferida na origem e no destino. A cópia de origem foi preservada. Não redistribuir a DLL.
- [25 testes selecionados](logs/cpu-a1f94ef.log) aprovados, incluindo ausência e incompatibilidade de componente simuladas, suspensão, calibração, inversão, cortes, retenção de recursos e painel F9. O ensaio de GPU é manual, separado desses 25. Não se executou a suíte completa. O [teste F10](logs/reflex-panel-20261212-185712.log) desenhou 20 estados com imagens distintas por resolução em 1920 × 1080, 1280 × 720 e 800 × 450. Ele usa as funções reais de composição do painel e entradas sintéticas. Não testa a navegação por teclado ou controle dentro do jogo.
- [Ensaio D3D12 inicial](logs/gpu-a1f94ef.out) e [ensaio com a instalação no C:](logs/gpu-local-a1f94ef.out) na RTX 5060 Ti. O NGX respondeu disponível 1, driver antigo 0, inicialização 1, mínimo reportado 512.15. A matriz de parâmetros respondeu ao teste de escrita e leitura. Cada passagem criou a função NGX 15, avaliou uma imagem sintética, compôs um marcador após o giro e leu os pixels depois da fence. O módulo efetivo foi verificado em cada passagem. Ambos os ensaios produziram as mesmas cinco leituras.

| Saída | Giro solicitado | X inicial | X longe | X perto | Marcador |
|---|---:|---:|---:|---:|---|
| 512x256 | 1.5° | 256 | 250 | 250 | ff0000ff |
| 1920x1080 | -1.5° | 960 | 985 | 985 | ff0000ff |
| 1920x1080 | 0.75° | 960 | 947 | 947 | ff0000ff |
| 768x384 | -1.5° | 384 | 393 | 393 | ff0000ff |
| 512x256 | 1.5° | 256 | 250 | 250 | ff0000ff |

Os testes usam duas profundidades e um marcador em (68,24). A saída de 1080p usa profundidade em 1280 × 720. Esta é uma prova de avaliação e leitura de pixels. Não passa pela câmera do título, fila real de frames, HUD do jogo ou monitor. As passagens recriam a função, sem reproduzir alternância de tamanho com vários frames concorrentes. A retenção de referências em voo teve cobertura de teste unitário. Não houve medição de ganho de latência, FPS ou custo isolado de GPU.

### Pacote e coleta

- [Manifesto](C:/Sant-VI-dev/reflex-32/Jogar/manifesto.json), [inventário](evidence/verified.json) e [conferência final](evidence/final.json). Foram verificados 202 arquivos do pacote, 63444 arquivos privados contando os diários, 31935 arquivos da instalação pessoal e os 204 arquivos fixos das variantes 01–05. A conferência de identidade de arquivo não encontrou compartilhamento físico entre os dois perfis e a origem. Ficaram 16.11 GiB livres no C: no fechamento.
- Os dois CMD foram executados exclusivamente com --dry-run. Cada um coletou amostras reais de NVML/GPM em janelas de 250 ms e cruzou 48 intervalos sintéticos com os dados da placa. [01](evidence/dry-01.json) registrou 8 amostras e [02](evidence/dry-02.json) registrou 8. Em jogo, conferir gpu-blocos.csv e gpu-fim.json da própria sessão. Não comparar essas amostras sintéticas com FPS de partida.
- Jogo, Vereda e automações de entrada não foram iniciados. Os hashes dos dois bancos DRS ficaram inalterados. Sem alterações de TDR, perfil NVIDIA, antivírus ou overclock. O hardware pode aceitar o recurso e, ainda assim, a câmera real não fornecer entradas válidas. Falhas em cenas específicas, custo adicional das cópias de profundidade e vetores, artefatos nas bordas e estabilidade prolongada permanecem pendentes.
