# Fechamento do ciclo 1 (pedido do João, 08/12)

## O que o João pediu

- Terminar a passada de testes já planejada: 1440 → mapa → r2d → v126 → tr. **Nenhuma frente nova** (o PIX foi interrompido).
- Consolidar as melhores melhorias e **preservar todo o trabalho**, inclusive experimentos e descobertas que não entram agora.
- A **melhor versão para jogar em 1440p, com FG 3×, RT por hardware, texturas nítidas e a qualidade gráfica dele**, aquecida, validada e pronta para abrir.
- Salvar o estado completo, liberar o PC e entregar o lançador.
- Ele vai jogar livremente pelo mapa. A experiência dele define o próximo ciclo.

## Regras de decisão do candidato (fixadas antes dos resultados)

Uma melhoria entra no candidato só se cumprir **as três** condições:
1. Ganho medido **em 1440p** acima do ruído das repetições, em FPS release ou em ms de GPU no diagnóstico CARD_TIMES, sem piorar p99 nem travadas.
2. Nenhuma regressão visual nas prints (folha de contato lado a lado) e nenhum erro novo no log.
3. Nenhum risco de estabilidade apontado e não resolvido no RELATORIO do autor.

Se uma chave for neutra (dentro do ruído) e não tiver risco, pode entrar quando já fazia parte da pilha medida, por exemplo as chaves de CPU que ganharam em 1080p. Chaves sem medição ficam de fora.

Casos específicos:
- **Tradutor (tr):** só entra com ganho claro **e** paridade visual confirmada. Nesse caso, o candidato usa o cache `cache-tr`.
- **Orçamento de texturas:** o maior valor que, com FG 3× em 1440p, deixe a VRAM própria em uso **pelo menos ~300 MB abaixo do orçamento** do log e sem aumentar travadas. O ponto de partida é medir 3000–3600.
- **Qualidade gráfica:** a do `settings.ini` do João, sem baixar nada. DLSS Qualidade, FG 3×, RT ligado.

## Entregáveis

1. Branch `local/ciclo1-candidato` (base `local/runtime-v126` + vencedores), build `bin-ciclo1`.
2. Lançador `C:\Users\joaop\Projetos\CNF-v1.2.4\JOGAR-CICLO1-1440-FG3.cmd`:
   - novo, sem modificar os antigos;
   - baseado em `JOGAR-CNF-v1.2.4.cmd` / `ferramentas\jogar-cnf.ps1`, com a mesma pausa das filas e o mesmo save real do João;
   - **backup do save antes de abrir**;
   - ambiente fixo igual ao aquecido;
   - manifesto do candidato posto e retirado sem estragar o do `JOGAR-CNF-v1.2.4`.
3. Aquecimento completo da identidade exata do lançador, mais uma rodada de validação parado e uma andando em 1440p FG 3× com prints. Critérios: VRAM, travadas e ausência de erros.
4. Preservação:
   - tags `ciclo1/*` em todas as branches `local/*` do trabalho;
   - um `git bundle` com todas elas;
   - cópia dos relatórios (`_work\runtime-30fps-20261207`, `_work\otimizacao-20261207`, `RESULTADOS`) em D:, sem que o D: seja a única cópia;
   - `ESTADO.md` final e o índice `CICLO1-INDICE.md` (o que entrou, o que ficou de fora e por quê, onde está cada coisa).
5. PC livre ao final:
   - nenhuma fila, larp, build ou delegado rodando;
   - trava solta;
   - o manifesto do João no lugar.
