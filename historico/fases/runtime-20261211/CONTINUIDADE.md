# Sant-VI | Estado para retomada

A etapa offline terminou no commit local `3ebf188afbcecbce7f0cce92e796d2a3874000ef` em [src](src). A base de PSOs permanece independente em [8edf6cd](../pso-20261211/FECHAMENTO.md). Não executar o jogo, abrir Vereda, aquecer ou fazer preload sem a autorização expressa do João. A instalação de uso não foi alterada. Não há publicação ou promoção.

- [Relatório final](RELATORIO.md) e [manifesto da candidata](C:/Sant-VI-dev/runtime-20261211/candidata/manifest.json).
- [Auditoria da release](evidence/audit.json), [resultados isolados](evidence/results.csv), [pares finais](evidence/run-Pairs-20261211-185226-701/paired.json) e [comparação](comparativo.html).
- A fonte final e o pacote usam o mesmo commit. O script de auditoria também confere as revisões, os patches, os binários de ensaio e os resultados brutos. Os diretórios compare-*.git são snapshots sem checkout. Consultar os SHAs em [upstreams.txt](evidence/upstreams.txt).
- Comando seguro de conferência em PowerShell `pwsh -NoProfile -File S:/Sant-VI-dev/runtime-20261211/reproduce.ps1 -Mode Audit`.
- A última leitura deixou cerca de 5,35 GiB livres no SSD. Não iniciar cópia grande sem estimar o tamanho físico e revalidar espaço. Os caches, saves, perfis e junções usados pelo João não são área de trabalho.

O principal próximo dado é a exposição do custo na partida real. Verificar a associação NVIDIA do caminho privado por consulta somente leitura antes de considerar qualquer abertura. A matriz proposta fica no fim do relatório. A economia de VRAM e o ganho de tempo foram medidos em D3D12 sintético. A meta de 30 FPS, a qualidade visual e a sessão longa com XeSS-FG continuam sem confirmação.
