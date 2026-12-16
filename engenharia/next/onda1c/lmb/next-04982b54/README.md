# Sant-VI

Runtime de compatibilidade que roda no PC, em Direct3D 12, a versão de Xbox Series de um título, a partir de uma cópia fornecida pelo próprio usuário. É um projeto próprio e privado. O objetivo é extrair o máximo de desempenho de um PC específico sem reduzir a qualidade da imagem.

O Sant-VI começou em 10/12/2026 a partir da Vodka 0.6.1 e hoje segue um caminho próprio de engenharia. A origem e os créditos estão em [NOTICE](NOTICE).

**Este repositório não contém arquivos do jogo, código do jogo, saves, caches de shader ou de pipeline, capturas, nem material de SDK proprietário.** Nada disso deve entrar aqui.

## Estado atual

| | |
|---|---|
| Versão em desenvolvimento | **3.3.0-dev** (branch `main`) |
| Perfil de referência | Series X, saída 1920×1080, DLSS Qualidade (preset K), ray tracing ligado |
| Hardware alvo | RTX 5060 Ti 8 GB, Ryzen 5 8400F (6C/12T), 32 GB |
| Última medição no jogo | 13/12/2026, trecho urbano denso (~12 mil desenhos por quadro): ~21,5 FPS, p95 ~56 ms |
| Primeiro marco | 30 FPS estáveis (p95 perto de 33,3 ms), sem congelamentos |

Regras do projeto:

- Nunca reduzir qualidade gráfica ou resolução, nem para diagnóstico.
- Geração de quadros (FG) fica fora das métricas de desempenho base.
- Progresso se mede no jogo, pela distribuição dos tempos de quadro, não pela média nem por bancada isolada.

## Versões

| Versão | Commit | Branch | Observação |
|---|---|---|---|
| 3.0 | `ee54fe9` | `sant/fase3` | Primeira versão sobre a base Vodka 0.6.1 |
| 3.1 | `97d2813` | `sant/fase31` | |
| 3.2 | `5c6e86d` | `sant/fase32` | Instalação pessoal de referência |
| 3.2 controle | `0175fa2` | `sant/32-mesh-experimental` | Controle técnico das frentes de engenharia |
| 3.3.0-dev | `main` | `sant/01-base`, `sant/02-base-r2`, `sant/03a-submissao` | Frentes 01 (CPU), 02 (PSOs) e 03A (envio) |

As tags `v3.0`, `v3.1` e `v3.2` marcam as versões publicadas. As tags `vodka-v0.6.0` e `vodka-v0.6.1` marcam a base herdada. O histórico está em [CHANGELOG.md](CHANGELOG.md).

## Como o repositório está organizado

- `main`: a linha atual do Sant-VI.
- `sant/*`: versões, controles e frentes de engenharia, com os mesmos commits usados nos relatórios.
- `engenharia`: planos, relatórios, análises, evidências e scripts da engenharia (cópia de `S:\Sant-VI-dev`, sem dados do jogo nem do SDK privado).

## Compilar

Requer o Rust fixado em [rust-toolchain.toml](rust-toolchain.toml), as ferramentas de build do MSVC e o Windows SDK.

```powershell
cargo build --release --locked
```

O executável sai em `target\release\vodka.exe`. Por compatibilidade com scripts, caches e configurações já existentes, alguns identificadores internos herdados continuam iguais: o executável `vodka.exe`, as crates `larp-*` e as variáveis de ambiente `LARP_*`.

## Licença

GPL-3.0-or-later. Veja [LICENSE](LICENSE) e [NOTICE](NOTICE). O código de terceiros mantém os avisos originais.
