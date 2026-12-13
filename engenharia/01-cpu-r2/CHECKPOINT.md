# Frente 01 R2 · aguardando auditoria

**Candidata única de integração em [src](src)** · sant/01-base · ed6e32966383067ad6b8753065082a1a40dc76cf · árvore e4fc81593fdb9236e58c235c6fd9900c891f9195.

- Entrada e referência 0175fa27aa00da84991a54cf769c4db64be707a0, perfil 01 B. UI 2a56c7d5af75536508c9ebf13aba7e31f744e988. Segurança dfc0502 reaplicada como ed6e329. A base não contém as marcas, sonda ou alternativas experimentais. Nenhum ganho de FPS declarado.
- Original 16f90766cf7bcb0492933dba9bd39cab42c19b26 com os 330 hashes intactos. [Laboratório](lab) isolado em sant/01-lab-r2, c50efc6 e e45eed76d986e9ba9c02b23d265d07e1f5ff79c6. Não integrar essa linha. Reflex separado em a1f94ef.
- [Relatório](RELATORIO.md) · [Reprodução](SUITE.md) · [Runner](run.ps1) · [Verificações](evidence/verified.json) · [Reversão](evidence/rollback.json) · [Hashes](SHA256SUMS.txt) · [Tempos](evidence/pairs.csv) · [Sensibilidade](evidence/stride-summary.csv) · [Análise de rua](evidence/s3-rua-competition.json).
- [Executável](bin/ed6e329/vodka.exe) SHA-256 f84af7dedbedc2309faa9e6c571bc8530a873b6dce70dc7ce91b52a15999d90e. Só o segundo build foi preservado. Hashes de PE diferiram, shaders e plano idênticos ao controle. [Plano](bin/ed6e329/resident.s3) e [shaders](src/target/shader-replace). Artefatos privados de engenharia.
- A coordenação deve revisar a identidade dos patches, as classes de ID, as premissas de vínculo e a sensibilidade ao padrão de acesso antes de decidir sobre a base. Sem jogo, instalação, publicação ou início da frente seguinte.

## Histórico de execução no S
21h59 · Base ed6e329, bancada isolada c50efc6. 330 hashes da entrega auditada conferidos. Rollback duplo em evidence/rollback.json. Build em curso.
22h05 · Shaders recompilados, análise de waits em evidence/blocking.json. Vinculação extra em producer.py e competition.py. Logs em logs/.
2026-12-12T22:08:38.5102819-03:00 · Release compilado. Retomada pelo runner de caminhos absolutos após erro de resolução relativa de ui.ps1. Rechecagem incremental e suíte.
22h10 · Os dois cortes históricos foram recalculados. Review dos 5.825 segmentos passou. Aguardar suite em série.
22h15 · 12 combinações com 102 testes CPU, pins, catálogo, mesh e runtime UI aprovados. Executando a bancada isolada.
22h18 · Teste de log revelou perda de prefixo anterior à origem do relógio em c50efc6. Correção e45eed7 somente na bancada. Repetição integral da suíte sem recompilar a base.
22h21 · Encerrada a execução offline. Correção do relógio confirmada. Build, testes, rollback, 3.072 pares e segunda leitura concluídos. Manifesto funcional reproduzido.
