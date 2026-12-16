# VISF v0.1.11-wip | Recibo de instalação isolada

Concluído em 2026-12-15T23:33:39-03:00 (São Paulo). A biblioteca foi instalada e verificada em disco. Nenhum perfil foi selecionado, nenhum módulo foi carregado e o jogo permaneceu fechado durante o procedimento. A validação é estática.

**Destino** — [biblioteca VISF](C:/Sant-VI-dev/Sant-VI-Next/biblioteca-mods/visf/) · [manifesto](C:/Sant-VI-dev/Sant-VI-Next/biblioteca-mods/visf/manifest.json) · [parecer de referência](S:/Sant-VI-dev/engenharia/next/v075-full/VISF-RESEARCH.md)

## Procedência

- [Release oficial](https://github.com/fxceless/VISF/releases/tag/v0.1.11-wip) e [ZIP original](https://github.com/fxceless/VISF/releases/download/v0.1.11-wip/VISF-v0.1.11-wip.zip). A [API da release](https://api.github.com/repos/fxceless/VISF/releases/tags/v0.1.11-wip) confirmou tamanho e digest.
- A tag anotada `da71ffb0231e200c94f3d0177de0be026f53ff83` foi resolvida pela API do GitHub para o [commit 272fed7b5512cee3d87296a97277dd7fcf7c0e71](https://github.com/fxceless/VISF/tree/272fed7b5512cee3d87296a97277dd7fcf7c0e71). [Licença GPL-3.0-or-later](https://github.com/fxceless/VISF/blob/272fed7b5512cee3d87296a97277dd7fcf7c0e71/LICENSE). A licença não acompanha o ZIP. O manifesto guarda os links para a licença e o código-fonte.
- O ZIP de 24.322.802 bytes teve SHA-256 `87cd2859131ea134b83b0d95aabc44955c53babb7fcf9e7993207909b2ee40f9`, idêntico ao solicitado e ao publicado. O total das 153 entradas é de 90.983.667 bytes descompactados. A lista permitida aceitou 152 arquivos, com 90.837.747 bytes e CRC verificado na leitura. A entrada `bin/xinput1_4.dll` de 145.920 bytes foi excluída pelo nome antes da descompactação. Nenhum patcher foi baixado ou executado.
- Verificação estática de `bbc_mods.dll` em PE32+ AMD64, com exports `DllMain` e `bbc_mod_init`. O SHA-256 corresponde ao valor fixado. Importações inspecionadas sem carregar a DLL — `kernel32.dll`, `user32.dll`, `ntdll.dll`, `vcruntime140.dll`, `api-ms-win-core-synch-l1-2-0.dll`, `api-ms-win-crt-heap-l1-1-0.dll`, `api-ms-win-crt-math-l1-1-0.dll`, `api-ms-win-crt-runtime-l1-1-0.dll`, `api-ms-win-crt-string-l1-1-0.dll`. A resolução do runtime e o comportamento do binário em jogo permanecem sem teste.

## Publicação e integridade

Destino inicialmente ausente. Foram conferidos caminhos, limites de tamanho, atributos de arquivo regular, ausência de links, colisões sem distinção de caixa e IDs permitidos. A instalação usou trava própria e pasta provisória no mesmo volume. Após a primeira leitura integral em disco, a pasta foi renomeada para `visf` sem sobrescrever arquivos. A segunda leitura confirmou inventário, conteúdo, JSON, PE e clipes. Uma conferência adicional após a limpeza recalculou os 154 hashes do manifesto e o hash do próprio manifesto.

**Total instalado** — 155 arquivos, 90.872.742 bytes. O manifesto relaciona cada arquivo com tamanho e SHA-256 inicial, incluindo os dois INIs mutáveis. Seu SHA-256 é `d29db76a1e5e0906652e16bed5ba3c28ed6955757b50842a615c336a3f5a30fd`.

| Arquivo | Bytes | SHA-256 inicial |
|---|---:|---|
| `config/intimacy-keys.ini` | 192 | `80f20bb930b90a68533290a921edfe210d161dd200f12d0cf80561587bd15eb8` |
| `config/mods.ini` | 284 | `7cba905fac0e6a3df512ba23e86f52a329f6bc320fdeb03ff910b3433c6bebec` |
| `docs/CHANGELOG.md` | 23174 | `223a6d0545ca1f0ba1f8672787712d3904fad6e014c1601909aecb98b28a0a84` |
| `docs/README.txt` | 23576 | `118d21dc069ae8a3182dce7814069f7631c88ba5a67bcc9a2ebc937e07095605` |
| `native/bbc_mods.dll` | 1476608 | `d146b37a32076634a6310d085c4251137da9607698f02e9ac8aa94c939573db9` |

## Packs

O ZIP contém 135 arquivos de extensão **.panim**. A assinatura interna é **PANM** v1. O pedido usa a grafia `.panm`. Foram preservados os nomes originais, conforme os 135 campos `stages[].file` e o [leitor da versão](https://github.com/fxceless/VISF/blob/272fed7b5512cee3d87296a97277dd7fcf7c0e71/mods/intimacy/src/pack.rs#L166-L235).

Os 14 JSONs em UTF-8 foram lidos com rejeição de chaves duplicadas e valores não finitos. Os IDs são únicos e coincidem com as pastas. Todos os estágios apontam para arquivos regulares internos ao respectivo pack, sem repetições, ausências ou órfãos. Nos 135 clipes foram validados assinatura, versão, quadros, atores, duração, FPS, contagem de trilhas, canais e limites de leitura até o último byte.

| ID | Âncora | Estágios e clipes válidos |
|---|---|---:|
| `billyy_extended` | `bed` | 8 |
| `car_front` | `car_front` | 8 |
| `car_rear` | `car_rear` | 8 |
| `crib_bed_extra` | `bed` | 10 |
| `crib_chair` | `chair` | 10 |
| `crib_couch` | `couch` | 10 |
| `crib_table` | `table` | 12 |
| `lucia_femdom_riding` | `bed` | 12 |
| `lucia_furniture_pleasure` | `couch` | 8 |
| `lucia_pleasure_bed` | `bed` | 14 |
| `lucia_table_pleasure` | `table` | 6 |
| `lucia_wall_pleasure` | `wall` | 6 |
| `mandy_bedroom_core` | `bed` | 11 |
| `public_wall` | `wall` | 12 |
| **Total** | **14 packs** | **135** |

## Configuração privada

Ambos os arquivos foram gravados em UTF-8 sem BOM, com quebras LF, e relidos byte a byte. O mestre interno está em 1 apenas na configuração privada. Nenhuma variável global, preferência de lançamento ou seleção de mods foi alterada.

### config/mods.ini

```ini
intimacy.enabled = 1
intimacy.escort_dance = 1
intimacy.escort_solicit = 1
intimacy.mandy_sink = 1
intimacy.mandy_bootycall = 1
intimacy.auto_undress = 1
intimacy.erect_pose = 1
intimacy.breast_physics = 1
intimacy.butt_physics = 1
intimacy.scene_camera = 1
intimacy.scene_toasts = 1
```

### config/intimacy-keys.ini

```ini
preset = vodka_safe
open_modal = Home
quick_start = End
cycle_camera = Delete
cycle_outfit = None
next_stage = PageUp
prev_stage = PageDown
end_scene = Backspace
controller_swap_modifiers = 0
```

As atribuições explícitas evitam F5 a F10. Backspace também pode atuar como B segundo o parecer. A combinação com Kerosene permanece sem validação e há conflito conhecido com Body Shape. O funcionamento dos atalhos depende do contexto em jogo.

## Isolamento e limpeza

- Nenhuma abertura direta de `bin`. O inventário do parecer de 15/12 às 23h28 registrava apenas SantVi.exe e bindings.ini. A entrada de diretório lida no pai manteve o identificador NTFS `0x90000000566fe` e a mesma data de modificação, `2026-12-15T22:39:56.271799-03:00`. A enumeração da raiz da Next antes e depois da instalação confirmou a ausência de `mods`.
- O diário USN de C, ID `0x01dd3c308ffdb64b`, foi consultado em leitura sem privilégios, filtrando pelo identificador de `bin` como objeto ou pai. A janela lida foi de 2026-12-15T19:59:59.384235-03:00 a 2026-12-15T23:33:39.767052-03:00 (cursor final `0x5accec498`). O último evento correspondente ocorreu em 2026-12-15T22:39:56.272299-03:00, antes do parecer. Nenhum evento de inclusão de arquivo, proxy XInput ou subpasta `bin/mods` desde o inventário. Essa verificação é indireta e preserva a restrição de acesso à pasta.
- A operação não acessou os arquivos do título original, o trainer, o launcher, os saves, o cache de partida ou o INI de configurações do jogo. Não houve execução do GTA VI nem instalação de patches de textura. Não foi medido desempenho ou efeito sobre saves.
- O ZIP foi reconferido por hash e removido. A pasta `S:\Sant-VI-dev\engenharia\next\temp\visf-download` foi excluída vazia, com ausência confirmada. A trava local foi removida e a publicação consumiu a pasta provisória.
