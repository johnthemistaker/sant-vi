# Sant-VI • F9 e F10 • segunda proposta

O redesenho usa azul-noite, marfim, coral e verde-água. O monograma inclinado, a orla ao pôr do sol e os ícones são desenhados na superfície RGB pela CPU. A lista de 14 linhas deixa a descrição, o valor por extenso, a aplicação e os avisos em um painel à direita. A faixa marfim indica a seleção e a coral indica edição ou captura. O cadeado indica bloqueio por ambiente, o relógio indica aplicação ao iniciar e o asterisco remete à recriação dos recursos do renderizador.

O F9 mantém a telemetria e a cadência de atualização. O gráfico usa até 120 medições. Os pontos corais mostram quadros acima de 1,5 vez a mediana. Em saídas de até 740 px de altura e ao menos 720 px de largura, o modo completo usa duas colunas, preservando cada seção. O compacto também exibe o gráfico.

## Prévias

As imagens são recortes integrais dos pixels produzidos pelo código Rust. A resolução no nome é a da saída simulada. Não houve captura de jogo nem pós-processamento visual. O script converte a saída PPM em PNG sem redimensionar.

- [Imagem em 1080p](f10-imagem-1080p.png) e [450p](f10-imagem-450p.png)
- [Edição em 1080p](f10-edicao-1080p.png), [bloqueio por ambiente em 720p](f10-bloqueio-720p.png) e [ajuda em 450p](f10-ajuda-450p.png)
- [Em teste em 540p](f10-em-teste-540p.png) e [captura de vínculo em 720p](f10-vinculo-720p.png)
- [F9 compacto em 1080p](f9-compacto-1080p.png) e [antes das primeiras amostras](f9-inicio.png)
- F9 completo em [1080p](f9-completo-1080p.png), [720p](f9-completo-720p.png), [540p](f9-completo-540p.png) e [450p](f9-completo-450p.png)

## Implementação na branch sant/fase32

Arquivos relativos a S:/Sant-VI-dev/fase3-20261212/p0.

- `crates/larp-gpu/src/overlay.rs` encaminha os dois painéis ao novo desenho e preserva o caminho do banner de pipelines.
- `crates/larp-gpu/src/overlay/perf.rs` compõe os dados do F9.
- `crates/larp-gpu/src/overlay/sant.rs` mede os textos e implementa o encaixe e as primitivas de desenho.
- `crates/larp-gpu/src/overlay/sant/typeface.rs` obtém máscaras da Segoe UI pelo GDI com um contexto de memória. Usa amostragem tripla por eixo na primeira consulta e guarda as máscaras em cache por thread. Libera os objetos GDI ao terminar o desenho. A fonte embutida continua disponível se a consulta ao sistema falhar.
- `crates/larp-gpu/src/overlay/sant/menu.rs`, `coast.rs` e `hud.rs` desenham o menu, a paisagem e o painel de desempenho.
- `crates/larp-hle/src/settings/menu.rs` e `menu/view.rs` preparam as opções e os estados da interface. `menu/pt.rs` contém a ajuda dos vínculos e das 81 opções experimentais. Os textos dinâmicos dos módulos de diagnóstico e algumas mensagens contendo chaves técnicas podem continuar em inglês.

A primeira proposta e suas notas permanecem em ../menu. A alteração prévia de overlay/font.rs pertence à primeira proposta. Esta rodada não editou esse arquivo. Nenhum arquivo foi adicionado ao índice ou incluído em commit.

## Verificação isolada

[Registro de 12 testes](testes.txt). O teste percorreu 28 opções de imagem, 81 experimentais e 45 controles em 1920×1080, 1280×720, 960×540 e 800×450. As 616 combinações passaram por dimensionamento e rasterização. Também foram exercitados rolagem, retorno de foco, edição, cancelamento, aplicação simulada, bloqueio por ambiente, restrição do Series S, liberação, captura, cancelamento e remoção de vínculo, navegação entre abas e modos F9. Os testes de fonte verificam tons intermediários e avanços proporcionais.

O registro mede redesenho em CPU com cache aquecido, usando 16 repetições por prévia de 1080p. Os valores não incluem codificação do buffer, upload, composição no jogo nem custo do primeiro desenho. A entrada, a gravação, o caminho, as métricas e o hardware são simulados. A mensagem de gravação em settings.ini vem da função simulada. Não houve build integrado, Cargo, jogo, janela, GPU nem entrada física.

Para reproduzir no Windows com Python e Pillow disponíveis, execute na pasta desta nota, mantendo TEMP e TMP em S:/Sant-VI-dev/fase32-20261212/menu-v2/tmp. O script chama rustc diretamente e executa os processos de compilação e teste em prioridade abaixo do normal.

```powershell
$env:TEMP = $env:TMP = 'S:/Sant-VI-dev/fase32-20261212/menu-v2/tmp'
python -B ./gerar-previas.py --rustc "$HOME/.rustup/toolchains/1.98.1-x86_64-pc-windows-msvc/bin/rustc.exe"
```
