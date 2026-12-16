# PIX Timing — teste interrompido pelo UAC

13/12/2026, horário de Brasília. **O jogo permaneceu fechado.** Zero aberturas da única sessão prevista. Nenhuma repetição.

Na sessão sem elevação, o PIX 2612.02 tentou anexar a um PowerShell privado em espera (PID 11380) para gravar um segundo em C:\Sant-VI-dev\PIX-03A\gate\dry.wpix. Às 17h58min13s surgiu consent.exe (PID 73784). O monitor encerrou o pixtool (PID 29760) e o alvo em seguida. A última linha do PIX foi “Attaching to PID: 11380”. Nenhum arquivo .wpix ou timing-03a.tsv foi produzido. Não há cadeias a comparar.

Às 17:58:38, o processo do UAC já havia encerrado.

O registro confirma o UAC durante o teste. Não identifica o executável que solicitou elevação. O processo NvidiaPluginTester apareceu, mas não foi observado pedido de aceite de termos. Nenhum consentimento foi automatizado. Não houve alteração do perfil B, do heapfeed, da instalação ou dos caches do jogo. Nenhuma atividade no D:.

## Para retomar

Combinar com João uma nova validação fora do jogo, com ele presente para conferir o nome, o caminho e o editor do componente solicitado pelo UAC. Só ele deve decidir sobre a elevação do componente esperado do PIX. Se aparecerem termos da NVIDIA, interromper de novo para revisão dele. Antes de abrir o jogo, exigir que o teste termine e salve um .wpix válido no C:. Aguardar nova liberação.

[Monitor](C:/Sant-VI-dev/PIX-03A/gate/gate.log) · [Log do PIX](C:/Sant-VI-dev/PIX-03A/gate/pix.log) · [Pré-verificação offline](PREFLIGHT.md)