# F9 e F10 do Sant-VI

A primeira proposta visual foi rejeitada por João. Os arquivos são material de trabalho para refazer o desenho. Não houve commit nem staging.

A branch `sant/fase32` estava em `97d2813` quando o trabalho começou, em `S:/Sant-VI-dev/fase3-20261212/p0`. Alterações desta iteração:

- `crates/larp-gpu/src/overlay/perf.rs` compõe os modos compacto e completo do F9 a partir da telemetria existente.
- `crates/larp-hle/src/settings/menu.rs` compõe o F10 a partir dos estados e ações existentes e publica a mudança de estado ao soltar o botão que inicia a captura.
- `crates/larp-hle/src/settings/menu/view.rs` contém o desenho da lista, abas, ajuda, foco, edição e captura do F10.
- `crates/larp-gpu/src/overlay.rs` contém o renderizador CPU, o encaixe fracionário dos dois painéis e a ordem de desenho que dá prioridade visual ao F10 sobre o F9. O banner de pipelines usa a paleta Ember original por padrão.
- `crates/larp-gpu/src/overlay/font.rs` acrescenta acentos e símbolos de navegação à fonte.

As sete imagens PNG são recortes do rasterizador de produção. Os dados de hardware, o caminho exibido, a persistência e a entrada foram simulados. `testes.txt` registra 10 testes aprovados, incluindo navegação pelas abas, rolagem, retorno ao foco, edição, cancelamento, aplicação simulada, bloqueio por ambiente, restrição do Series S, captura e limpeza de teclas e verificação de encaixe de 1920×1080 a 800×450. Não houve build integrado, jogo, janela ou execução na GPU. A ajuda técnica da aba Em teste e de alguns vínculos ainda usa o texto original em inglês.

Para reproduzir, use `python S:/Sant-VI-dev/fase32-20261212/menu/gerar-previas.py --rustc <caminho-do-rustc>`. O script usa Pillow para salvar os PNGs e escreve os arquivos intermediários em `menu/tmp`. Ele extrai a composição e o rasterizador dos arquivos atuais da branch.
