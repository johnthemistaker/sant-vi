<h1 align="center">Sant-VI</h1>

<p align="center">
  Camada de compatibilidade para Xbox Series X|S no Windows x64, com renderização em Direct3D 12.
</p>

<p align="center">
  <a href="#primeiros-passos">Primeiros passos</a> ·
  <a href="#atalhos">Atalhos</a> ·
  <a href="https://github.com/johnthemistaker/sant-vi/tree/sant/next-wave1">Sant-VI Next</a> ·
  <a href="CHANGELOG.md">Histórico</a> ·
  <a href="LICENSE">Licença</a>
</p>

O Sant-VI traduz as chamadas do jogo para as APIs do Windows. Você pode escolher entre os perfis **Series X** e **Series S**, ajustar os gráficos durante a partida e acompanhar o tempo de renderização de cada quadro.

> **Compatibilidade**
>
> O Sant-VI foi desenvolvido para a versão **1.0.2.1** do jogo no Xbox Series. Você precisa da sua própria cópia. Mantenha os arquivos do jogo, os saves e o cache fora da pasta do repositório.

## Recursos

- **Gráficos** — Renderização em Direct3D 12, ray tracing via DXR e reconstrução de imagem com DLSS, XeSS ou FSR.
- **Desempenho** — Compilação paralela e reaproveitamento de shaders e pipelines entre sessões.
- **Memória** — Gerenciamento de texturas e geometria conforme o orçamento de VRAM disponível.

A [Sant-VI Next](https://github.com/johnthemistaker/sant-vi/tree/sant/next-wave1) reúne as otimizações mais recentes de CPU, GPU e memória. Também inclui suporte experimental ao uso de Intel XeFG com NVIDIA Reflex 2 Frame Warp e DLSS Ray Reconstruction. Esses recursos dependem da GPU, do driver e das bibliotecas instaladas.

## Primeiros passos

### Requisitos

- Windows x64 e GPU compatível com Direct3D 12 e Shader Model 6.6.
- Rust via rustup, na versão definida em [rust-toolchain.toml](rust-toolchain.toml).
- Visual Studio Build Tools com C++ para x64, Windows SDK e DirectX Shader Compiler (`dxc`).

### Compilar e executar

Na raiz do repositório, abra o PowerShell e compile o Sant-VI. O segundo comando usa o [script de dependências](scripts/get-runtimes.ps1) para baixar e verificar o Direct3D 12 Agility SDK.

```powershell
cargo build --release --locked -p larp
.\scripts\get-runtimes.ps1 -Destination .\target\release -Components D3D12
```

Na mesma janela, execute o bloco abaixo e informe o caminho completo do executável do jogo quando solicitado.

```powershell
$sant = ".\target\release\vodka.exe"
$jogo = Read-Host "Caminho completo de game_scarlett_master.exe"
& $sant run $jogo --execute --console series-x
```

Para usar o perfil Series S, troque `series-x` por `series-s`. O comando `& $sant config` mostra onde o Sant-VI armazena o cache e os dados persistentes.

## Atalhos

| Tecla | Função |
| --- | --- |
| **F9** | Alterna entre os modos compacto, detalhado e oculto do painel de desempenho. |
| **F10** | Abre ou fecha o menu de configurações. |

## Licença e créditos

O Sant-VI é distribuído sob a licença [GPL-3.0-or-later](LICENSE). Consulte [NOTICE](NOTICE) para conhecer a origem do projeto, os colaboradores e os avisos de terceiros.
