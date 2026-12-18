# PresentMon CLI 2.6.1

- [M] Asset x64 de 980.320 bytes da [release oficial](https://github.com/GameTechDev/PresentMon/releases/tag/v2.6.1), tag v2.6.1, commit 95d0312. [Download oficial](https://github.com/GameTechDev/PresentMon/releases/download/v2.6.1/PresentMon-2.6.1-x64.exe).
- [M] SHA-256 local igual ao digest do asset 833612850 na [API oficial](https://api.github.com/repos/GameTechDev/PresentMon/releases/tags/v2.6.1): `809c339627136cb618b1c702a330045614d90bed42a9a4c74f0d817d8142845a`.
- [M] Authenticode `Valid`, Intel Corporation, thumbprint `BF07AF4995EFFDB3CAA3466D6AB616136A1762CC`. PE Subsystem 3 (Console CUI).
- [M] `--help` retorna 1, escreve em stderr e identifica `PresentMon 2.6.1`. A saída integral está em [help.stderr.txt](help.stderr.txt).
- [E] Licença MIT do [tag oficial](https://github.com/GameTechDev/PresentMon/blob/v2.6.1/LICENSE.txt), preservada em [LICENSE.txt](LICENSE.txt).
- [E] A captura fixa `--v2_metrics --qpc_time --no_track_input`, mantém display/GPU e conserva linhas descartadas. O [writer do tag](https://github.com/GameTechDev/PresentMon/blob/v2.6.1/PresentMon/CsvOutput.cpp) indica `CPUStartQPC` (ticks), `FrameTime`, `CPUBusy`, `GPUBusy`, `PresentMode`, `DisplayLatency` e `DisplayedTime` (milissegundos ou NA nas métricas exibidas), entre outras colunas. O T0 exige campos e dados reais e grava a primeira linha completa em `presentmon.schema.txt`.
- [E] O binário instalado fica ao lado deste manifesto em `NG\ferramentas-c2\presentmon`. O wrapper valida o SHA-256 em cada uso e dá um nome ETW exclusivo a cada captura.
