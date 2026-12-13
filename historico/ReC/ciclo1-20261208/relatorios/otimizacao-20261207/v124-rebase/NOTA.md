# P1/P2/P3 sobre a LarpCity v1.2.4 (07/12, 17:45)

Worktree `wt`, branch `local/otim-v124`, base `v1.2.4` (00af3db). Só git, sem compilar.

| Origem | Commit | Na v1.2.4 | Resultado |
|---|---|---|---|
| P1 (4 backports: #1450, #1065, #1161, #1716) | 5bf5974 | todos já estão na v1.2.4 (6308c71, 3bf768c, 0402057, bc0ba8d) | P1 obsoleta |
| P2 0001 log do intervalo inteiro | 824febf | não | aplicado: `d59a31e` |
| P2 0002 root constants | 0738c33 | #1065 | vazio (já está) |
| P2 0003/0004 capacidade | 5307cbb, 96879b1 | #2158, #2159 | vazio |
| P2 0005/0006 copy planner | 8ca988b, 2ea66de | #1066, #1073 | vazio |
| P2 0007 fence COPY | ce09344 | #1161 | vazio |
| P3 0001 categorias keep | 37d95b7 | não | aplicado: `dc4517e` (desligado por padrão) |
| P3 0002 heap de textura 32 MiB | bd1d745 | não | aplicado: `6dd2630` (desligado por padrão) |
| P3 0003 fence de cópia | c3926dc | #1161 | conflito: descartado, já está |
| P3 0004 tiles em pool próprio | 98bc17c | não | aplicado: `3171927` (desligado por padrão) |

**Leitura:**
- O que P1 e P2 propunham como ganho de CPU já chega pela v1.2.4 oficial.
- O que sobra são os experimentos de VRAM e streaming de P3, que ficam atrás de variáveis e desligados por padrão, mais a correção do log.
- O cache de tradução usa a chave `CARGO_PKG_VERSION` mais as fontes do tradutor (`shader_cache.rs:65`), as mesmas do binário oficial. Um build próprio desta branch reaproveita o cache da v1.2.4.
- O manifesto quente inclui o hash do exe. Trocar de exe reescreve o manifesto, mas não refaz pipelines.

**Próximo:**
1. Medir v1.2.3 contra v1.2.4 oficial na cena de 70%, com o João andando (ABBA).
2. Depois, compilar `local/otim-v124` pela fila e medir os experimentos de P3 em braços separados.
