# Medição Sant-VI NG Candidata 2

O coordenador instala a partir do checkout C2 com `ng/ferramentas-c2/instalar.ps1 -Destino <NG>\ferramentas-c2`. O executável PresentMon 2.6.1 é instalado nessa pasta em `presentmon\`, conforme [procedência](presentmon/ORIGEM.md).

O atalho do pacote deve chamar `jogar-c2.ps1` no PowerShell 7.4 ou superior com `-Pacote`, `-Titulo` e `-DadosC2`. Use um namespace C2 exclusivo, uma identidade de cache própria da variante e um seed C2 já preparado, se a comparação depender do mesmo save. Em uma máquina que necessita de autorização ETW, passe `-ElevarPresentMon`. Abra a partida pela sua sessão normal, com a fila pausada e uma saída de áudio ativa. Quando quiser medir um trecho, pressione Ctrl+Shift+F7, aguarde a confirmação e dirija pela rota planejada. Ctrl+Shift+F8 encerra o trecho. A série e os logs são fechados quando você encerra o runtime.

Cada corrida guarda `config.json`, hash do exe, `frames.txt`, `marcos.csv`, telemetria NVML e PDH e logs separados. O PresentMon registra o modo de apresentação e a sessão ETW com nome único. Somente seu wrapper pode pedir UAC. Use sempre mesma rota, save, condições do jogo, configuração gráfica e estado inicial do cache ao comparar os braços.

## Leitura do resumo

- A cadência é N intervalos dividido pela soma de suas durações. Os percentis são de frametime. Os lows são o inverso da média da cauda mais lenta, com tamanho mínimo suficiente para cada percentil.
- Os dados de título, retornos S_OK, cadência ETW de aplicação, exibição observada pelo ETW, frames gerados e lotes periódicos têm denominadores próprios. A série do título requer um log de submissões disponível. Os lotes periódicos não permitem percentis por quadro.
- O trecho usa apenas intervalos inteiros dentro de pares F7→F8. As travadas e congelamentos daquele intervalo contam para o resultado. Os cortes de 100 e 200 ms são contrafactuais. A classificação de draws é uma associação com o lote periódico seguinte e reporta a amostra agrupada, inclusive o estrato de cidade densa a partir de 8 mil draws.
- O CSV do PresentMon usa o timestamp de início de CPU do CLI v2.6.1. A exibição observada usa início de CPU mais latência até exibição, quando a linha tem duração exibida. Guarde os modos de apresentação. Use a série DXGI interna como aproximação da entrega renderizada com FG desligado.
- O processo e os marcos de log disponíveis delimitam startup. Fases sem um evento observável ficam vazias. A espera humana pelo Start precisa de um marco observado antes de ser descontada. Os contadores de PSO do runtime são mantidos com horário e campos. Tempos agregados de workers não são tempo de parede.

## Gate T0

Use `ng/ferramentas-c2/executar-t0.ps1` via fila C2 no worktree M, com `-Saida` inédita e `-PresentMonDir <NG>\ferramentas-c2\presentmon`. Para uma sessão que exija UAC, o coordenador deve iniciar com `-ElevarPresentMon` e combinar a confirmação do Windows com João.

A sonda D3D11 apresenta por 12 segundos. Ela simula bordas de teclas após o roteamento do teclado e usa o mesmo writer do runtime. O gate confronta retorno DXGI, amostras ETW, PID e swapchain, exibição, UTC/QPC e os quatro resultados de marcação. Também exige saída limpa, cauda NVML íntegra e amostras PDH úteis. A experiência física de som, popup e foco precisa de observação humana.
