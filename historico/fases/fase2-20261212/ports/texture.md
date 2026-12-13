# Fase 2 · P0-C(c) · compactação física de texturas

Implementação no checkout isolado em S:. Li o guia das três partidas e o adendo completos antes de planejar o port. A referência estrutural foi a Vodka 0.6.0 local em v60, incluindo cab1ce0. Comparei a seleção, as recusas e a alocação com o PR LarpCity #5691 em f2fe922d3, inclusive a revisão a61d09ce1 do shim.

## Runtime

- Ative com LARP_TEX_COMPACT=1. O padrão conserva a colocação original, inclusive a subida de heap para uma textura necessária. O bloco superior continua 32 MiB no perfil observado da RTX 5060 Ti de 8 GB. O filtro lê o alvo existente e exige uso a menos de 256 MiB dele, além de pelo menos três blocos superiores de folga nos blocos de streaming ativos. Até atingir o alvo, exige também pelo menos 25% de folga. Verifica no máximo uma vez por frame e cede se MIPS estiver ocupado.
- O shim consulta até 64 blocos com ocupação de até 50%. Cada destino precisa estar em outro bloco do mesmo pool, com mais de 50% ocupado. NEVER_ALLOCATE impede novo bloco ou heap dedicado. Os identificadores de bloco têm geração monotônica e o shim revalida origem e destino após reservar a posição. Se a contabilidade auxiliar ficar sem memória, a realocação é desativada nesse alocador e a colocação normal continua pelo caminho original.
- Somente recursos completos e legíveis por SRV, com upload inicial concluído, participam. Uma alteração de mip aberta, referência de cache de uma alteração ainda não publicada, divergência de descrição, formato sem plano único confirmado ou handle carregado como objeto/CPU exclui o recurso inteiro. Cada movimento copia o recurso completo com CopyResource, incluindo mips, slices e volumes. Alvos, heaps dedicados e entradas somente retidas ficam fora da seleção. Store::trim, pager, margem e níveis de qualidade continuam com a política da base.
- Uma lista direct separada ativa o destino com barreira de alias, transiciona a origem, copia e restaura o estado de leitura dos dois recursos. A fila direct ordena leituras gráficas anteriores, graphics_send cobre voos compute anteriores e o sinal normal de envios cobre voos compute posteriores. A lista e as duas referências físicas permanecem vivas até a fence da submissão. Descritores antigos seguem os holds e a regra de última leitura já usados pelo registro de texturas. O resultado entra no registro e no cache sob MIPS depois do envio. Os descritores são refeitos depois de sair de MIPS. Se a lista não abrir ou fechar, ou se a reserva falhar, os handles continuam com o recurso original. Limites por rodada de 48 texturas, 32 MiB e quatro recusas.
- LARP_F2_TRACE=1 acrescenta texture_move com submissão, volume planejado, recusas e envio efetivo. O evento representa um lote de cópias. texpool e sant_pool_stats continuam indicando os blocos físicos que permanecem no alocador após a conclusão. D3D12MA pode manter um bloco vazio como reserva.

## Encaixe pela integração

O checkout já contém as ligações abaixo, aplicadas pela integração durante o port. Os arquivos de origem deste port ficaram no escopo de edição solicitado.

Em crates/larp-gpu/src/texevents.rs, registre o módulo junto a qualquer declaração de módulo no escopo de arquivo. A declaração dá ao módulo acesso aos campos privados de Hosted e à contabilidade já usada no Drop.

```rust
#[path = "texheap/hosted.rs"]
mod compact_hosted;
```

Em crates/larp-gpu/src/host.rs, registre o módulo no escopo de arquivo.

```rust
mod compact;
```

Em Host::submit, imediatamente antes de self.texture_send(this_submission, prelude_sends.as_mut()), com o lock da submissão adquirido e número já publicado em STARTED, acrescente a chamada abaixo. Preserve o caminho normal que envia os uploads e sinaliza a fila após os envios. A cópia isolada só consome recursos de submissões anteriores e não depende dos uploads do prelude desta submissão.

```rust
if !own && queue == crate::queues::GRAPHICS && crate::texheap::compaction::enabled() {
    self.compact_streamed_textures(this_submission);
}
```

O replay pode ser compilado antes desse encaixe. O caminho de runtime exige as duas declarações e a chamada.

## Replay isolado

Na raiz de fase2-20261212/src, com o toolchain MSVC do checkout.

```powershell
cargo test -p larp-gpu --lib texheap::replay::texture_compaction_d3d12_replay -- --ignored --exact --nocapture
```

O teste abre o adaptador D3D12 padrão, uma fila direct e um alocador nativo local de 32 MiB no topo. Monta dois destinos densos e dois blocos esparsos de 16 MiB no mesmo pool. A primeira tentativa, sem destino denso livre, deve ser recusada. Depois testa o limite de bytes, a colocação em blocos distintos sem crescimento, a cópia e a devolução de pelo menos um bloco inteiro após a fence e a liberação das origens. Confere cada byte útil de duas texturas BC7 com cinco mips e dois slices e repete com duas texturas 3D RGBA8 de cinco mips. Os padrões variam por textura, subrecurso, profundidade, linha e byte. O teste usa o shim e as mesmas barreiras e CopyResource do runtime. O replay não instancia Host nem executa a publicação concorrente de descritores do título.

## Evidência e limites

A R3 da candidata anterior registrou 1.592 MiB de blocos de streaming e 305 MiB de folga no instante de 8.121 MiB locais para 7.042 MiB de orçamento. A folga agrega classes e pode estar espalhada em posições incompatíveis. Mesmo recuperando toda a folga reportada de buffers e texturas nesse instante, restariam 595 MiB acima do orçamento. A simulação de 38/40 amostras com blocos de 32 MiB no adendo usou o alvo da Vodka e os totais antigos. Este port usa o alvo e a margem do Sant, conta apenas blocos ativos de streaming e tem seleção mais restrita. Os números do PR em RTX 3060 Laptop, Series S e com pager elástico também medem outra configuração.

O alocador procura uma posição pelo encaixe normal. Se devolver a própria origem, um bloco esparso ou um bloco vazio, o movimento é recusado mesmo se existir outra posição compatível. Texturas retidas podem impedir a devolução de um bloco. O custo de cópia na fila gráfica, as recusas, o retorno em DXGI e a paridade visual dependem da validação da candidata integrada. Contabilize bytes físicos devolvidos por pool após a fence, uso DXGI em marcos iguais, frequência e volume das cópias, p95/p99 e recriações. Compare com o mesmo perfil Full e com o mesmo pager e margem dos dois lados. Valide também slots antigos com leitura em voo, troca ou liberação de handle, mudança de mip concorrente e encerramento.

Nesta entrega fiz inspeção estática, checagem do diff, sintaxe Rust e CRLF. Compilação, replay D3D12, validação em jogo e medições ficam pendentes.
