# CNF v1.2.3: procedência (base da investigação da borda da água)

Conferido em 07/12/2026, às 05:10, pelo coordenador.

## Release oficial

- **Página:** https://github.com/larpcity/larp/releases/tag/v1.2.3, baixada anonimamente às 05:0x; cópia em `origem\release-v1.2.3.html`.
- **Tag:** `v1.2.3`, leve (aponta direto para o commit, sem assinatura).
- **Commit:** `eb85fe362f24b4c7379e20e68ad657e33910d0b6` (2026-12-07 09:55:58 +0530), "fix(gpu): accept 0x-prefixed leave-out hashes (#1522)". São 58 commits depois da v1.2.2 (3a4c0c7).
- **Notas da release:** a atualização a partir da v1.2.2 mantém o cache de shaders e pipelines, sem recompilação. Elas não citam correção de água ou de contorno.

| Arquivo em `origem\` | Bytes | SHA-256 | Conferência |
|---|---|---|---|
| `larp-v1.2.3-windows-FULL.zip` | 133.626.261 | `fe327978f17801c4fb8e0afb344db21d95fe9382c462578db70c8adf6fd37449` | igual ao hash publicado na página da release |
| `larp-v1.2.3-windows-UPDATE.zip` | 17.741.647 | `ff6b23208ea651117d78908fa6c2b6804b7bf2022fe4de68cdccba21e6179aca` | igual ao hash publicado na página da release |
| `larp-v1.2.3-source.zip` | 9.305.435 | `4da389e5…8865d5` | arquivo da tag gerado pelo GitHub; a referência é o commit no clone `fonte\larp` |

## Pacote extraído

**Origem:** `pacote-oficial\Larp`, extraído do FULL com checagem de caminho de cada entrada, sem nenhuma entrada fora do destino.
- 265 arquivos, 245.584.455 bytes.
- Manifesto: [MANIFESTO-FULL.tsv](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/MANIFESTO-FULL.tsv).

**`BUILD.txt`:**
- `LARP v1.2.3 (FULL - Windows NVIDIA (main))`
- commit `eb85fe3…`
- `Shader Cache Impact vs v1.2.2: NONE (translations and pipelines kept)`
- `larp.exe SHA-256: 7F8B3A5D…1607`. O manifesto confere, e o mesmo hash está na página da release.
- Compilado em 2026-12-07T04:14:06Z.

**Diferença para o pacote v1.2.2:** 261 arquivos iguais e 4 alterados:

| Arquivo | v1.2.2 | v1.2.3 |
|---|---|---|
| `bin\larp.exe` | 17.328.640 bytes | 17.439.232 bytes |
| `bin\configure.ps1` | 807 bytes | 813 bytes |
| `BUILD.txt` | 338 bytes | 290 bytes |
| `controls.example.ini` | 4.088 bytes | 4.171 bytes |

Os 157 arquivos de `bin\shader-replace` são idênticos aos da v1.2.2.

## Fonte

**Clone:** `fonte\larp`.
- Remoto `origin` = larpcity/larp. Inclui as tags v1.2.0–v1.2.3, v1.2.3-amd e linux-*, além de `origin/main` (018661f, 28 commits depois da v1.2.3) e `pr/637`.
- Remoto `v122local` = fonte da v1.2.2.
- Branch `local/agua-margem-base` = v1.2.3. É só leitura; as frentes usam refs, sem checkout.

## Isolamento

Esta pasta não altera a CNF v1.2.2 (`C:\Users\joaop\Projetos\CNF-v1.2.2`), o cache dela, as partidas do João, o Sant-VI NG, os saves originais, os arquivos do jogo nem o perfil NVIDIA.
