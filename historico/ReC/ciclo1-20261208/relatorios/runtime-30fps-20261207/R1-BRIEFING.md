# R1: arquitetura radical do caminho de CPU do quadro (continuação da P5)

## Contexto novo
O João mudou a meta: **≥ 30 FPS reais na cidade densa em 1080p (DLSS Q, render 1280×720), com DXR, sem stutter perceptível**. A instrução é ser ambicioso, sem se limitar à arquitetura atual (`PLANO.md` nesta pasta).

Em 1080p FG off o jogo está limitado pela **CPU**: 22–23 FPS (~45 ms), GPU em ~74%. Isso quer dizer **cortar ≥ 12 ms do caminho crítico de CPU** sem passar o trabalho de volta para a GPU, que já fica em ~33 ms.

## Missão
Com o código da `local/otim-p5` (o que você já leu na P5), **desenhe e prototipe a mudança de arquitetura de CPU de maior ganho**.

**Hipóteses a avaliar (confirme ou descarte com o código):**
- **Tradução e submissão desacopladas do título** (pipelining). Hoje, o que da tradução de cada draw (`draw::State::bind`, descritores, consultas de memória, cópias) roda **síncrono** nas recording threads ou na thread que submete, dentro do quadro do título?
  - Dá para gravar um "registro bruto" barato no caminho do título e traduzir em threads do larp, um quadro atrás, como o console faz com a GPU consumindo os command buffers depois?
  - Quais dependências impedem: leituras de memória coerente, fences, readbacks, queries, tempo de vida dos dados do título?
- **Cache de estado entre quadros:** quantos dos ~8,4 mil draws repetem a mesma combinação de pipeline, tabelas e root data de um quadro para o outro, e quanto do custo de bind se pula reusando o resultado traduzido?
- **Coerência de memória:** a P2 mediu 39–45 ms de "asks" de memória (write-watch, `regions`, `shadow::find`) **somados nos workers** por quadro.
  - Quanto disso está no caminho crítico?
  - Existe um modelo mais barato? Por exemplo, mapear a memória que a CPU escreve direto em GPU_UPLOAD/ReBAR, ou fazer rastreamento por página com granularidade maior.
- **Escalonamento em 6 núcleos/12 threads:** quantas threads ativas por quadro (título + 8 recording + workers de pipeline + DirectStorage + reaper etc.) disputam os núcleos? Há esperas por spin ou por lock?

## Entregas (em `C:\ReC-relatorios\_work\runtime-30fps-20261207\R1\`)
1. **`DESENHO.md`:**
   - o fluxo exato de um quadro, da gravação do título até o present, com arquivo:linha, thread e se é síncrono;
   - onde cada ms provavelmente vai (marque como estimativa);
   - a arquitetura proposta, com riscos (corretude, sincronização, paridade);
   - o plano de prova.
2. **Protótipo** da mudança de maior ganho num worktree seu:
   - `git -C C:\Users\joaop\Projetos\CNF-v1.2.3-agua\fonte\larp worktree add C:\ReC-relatorios\_work\runtime-30fps-20261207\R1\wt -b local/runtime-r1 local/otim-p5`
   - atrás de uma `LARP_*` desligada por padrão;
   - commits pequenos, autor `john <local@localhost>`;
   - `.patch` na pasta.
3. **`PEDIDOS-DE-MEDICAO.md`:** os braços para eu rodar. Há uma cena parada (`r3`) e outra **andando por script** (`r6-andar-cidade.txt`), as duas em 1080p FG off.
4. **`RESUMO.txt`**, até 25 linhas.

## Dados que chegam depois
Estou capturando o **Tracy 0.14.1** do build d0f53c3 (`--profile tracy --features tracy`) na cidade, em 1080p FG off, parado e andando. As capturas e os CSVs de zonas ficam em `C:\Users\joaop\Projetos\CNF-v1.2.3-agua\medicoes\*-tracy-*\` (`zonas.csv`, `zonas-self.csv`). Os A/B da P5 (`WORKERS=5`, `KEEP_DRAWN=0`, flags v1.2.4, 0002–0005) ficam em `...\medicoes\*-p5-*\`.
- Se ainda não existirem quando você precisar, avance pelo código. Diga no `DESENHO.md` quais conclusões dependem do perfil.
- Se faltar instrumentação Tracy nos pontos que importam, escreva um commit **só de zonas** primeiro, para eu compilar e capturar de novo.

## Regras (as mesmas da P5)
- Não compile, não rode `cargo` e não abra o jogo.
- Escreva só em `R1\` e no seu worktree.
- Paridade de imagem.
- Fatos com arquivo:linha; hipóteses marcadas como hipóteses.
- Nada de prometer FPS sem medição.
- Rede só anônima e de leitura.
- Nada de push ou PR.
