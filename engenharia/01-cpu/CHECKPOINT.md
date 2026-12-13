# Frente 01 · pronta para auditoria independente

- Entrada e baseline 0175fa27aa00da84991a54cf769c4db64be707a0, árvore db53b8fe28f923718b2b059567ffb86a0123dddf, controle 01 B.
- [Fonte](src) no S, branch sant/engenharia-01-cpu, **HEAD 16f90766cf7bcb0492933dba9bd39cab42c19b26**, árvore a2005e5cf482d0f8d721c2a05af2008326820814. Sem alterações pendentes no Git. p0 permaneceu em a1f94ef.
- 2a56c7d separa F10 e launcher do estado de F7. ce8df38 e bee89e8 devem ser lidos juntos e introduzem LARP_S01_FEED. dfc0502 usa a referência host válida para a limpeza. 8e0abe0 adiciona LARP_VIEW_STRIPES=fold64. 16f9076 adiciona LARP_S01_SLOT_BITS=1 e os contadores de publicação. Sonda e experimentos desligados. O perfil de referência continua 01 B.
- [Relatório](RELATORIO.md), [suíte](SUITE.md), [comando](run.ps1), [resultados](evidence/verified.json), [tempos](evidence/pairs.csv), [reversão](evidence/rollback.json), [hashes dos arquivos entregues](SHA256SUMS.txt).
- [Binário para a coordenação](bin/16f9076/vodka.exe) SHA-256 4e0ee1050626f58bdc8079ed3bc8acb938793ea42de916cdd5c7ce8ebd28e0e1, [plano](bin/16f9076/resident.s3) e [shaders](src/target/shader-replace). Não é instalação jogável. Nada publicado. Seed e perfis identificados pelo inventário congelado.
- Compilação, 12 × 106 testes selecionados, interface, quatro casos de identidade mesh, catálogo, pins, pares de CPU e rollback passaram. Repetição da suíte funcional com manifesto idêntico. Controles de gameplay e visuais ausentes por desenho. Sem ganho em jogo declarado.
- Recomendação provisória de revisão sem habilitar experimentos. O índice e fold64 juntos perderam cerca de 84 µs no caso sintético de 2 KiB, mesmo com resultado positivo nos casos dispersos. O padrão tem possível custo residual. Auditar especialmente a projeção de slots visíveis, os auxiliares com ID zero, a ordem de limpeza e o custo de medir antes de decidir qualquer avanço.
- Próxima prova de alto valor na campanha conjunta é medir antes e depois do último fechamento, bloqueio de Made e densidade de marcas por passagem. O procedimento está na suíte. Não abrir jogo, lançar Vereda, promover ou iniciar a frente seguinte a partir deste arquivo. A coordenação decide.

## Registro de execução

Entrada 0175fa27aa00da84991a54cf769c4db64be707a0, sant/engenharia-01-cpu. Reflex em p0 preservado.
Preparando dependências release, fila apenas consultada. Saídas em target e logs.
UI 2a56c7d, dependências ok. Recuperação seletiva e testes HLE/launcher em curso.
HLE 7 e launcher 9 ok. Sonda ce8df38. Recalculando janelas anteriores e bancada.
2026-12-12T21:11:57.9716195-03:00 test iniciado 8e0abe0cdc148e049d0406b8edfc68b34f6e2e85
2026-12-12T21:14:59.5723484-03:00 test compilado 8e0abe0cdc148e049d0406b8edfc68b34f6e2e85
2026-12-12T21:14:59.5813927-03:00 release iniciado 8e0abe0cdc148e049d0406b8edfc68b34f6e2e85
2026-12-12T21:21:12.9626828-03:00 release compilado 8e0abe0cdc148e049d0406b8edfc68b34f6e2e85
Índice opt-in integrado em 16f9076. Rodando build final, interface e matriz completa.
2026-12-12T21:23:30.6135695-03:00 test iniciado 16f90766cf7bcb0492933dba9bd39cab42c19b26
2026-12-12T21:26:31.3064965-03:00 test compilado 16f90766cf7bcb0492933dba9bd39cab42c19b26
2026-12-12T21:26:31.3185636-03:00 release iniciado 16f90766cf7bcb0492933dba9bd39cab42c19b26
2026-12-12T21:30:20.1930321-03:00 release compilado 16f90766cf7bcb0492933dba9bd39cab42c19b26
Matriz CPU em 16f9076 passou 106 testes por combinação (12). SHA-256 do release 4e0ee1050626f58bdc8079ed3bc8acb938793ea42de916cdd5c7ce8ebd28e0e1. Interface final e medições combinadas em fila. Retomar por run.ps1 se interrompido.

2026-12-12 21h36 BRT — build e análises concluídos. Segundo passe funcional e prova de idempotência aprovados. Manifesto de verificação e recomendação entregues para auditoria.
