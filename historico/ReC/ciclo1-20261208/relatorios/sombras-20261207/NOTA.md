# Sombras que piscam ou somem por alguns segundos (relato do João, 07/12 ~18:58)

"Às vezes as sombras 'piscam', 'somem por alguns segundos'; não são todas as sombras." Visto na v1.2.4, 1440p Q FG 3x.

## Fatos dos logs desta tarde (v1.2.4, cidade)
- Nenhum draw foi descartado por falta de pipeline: "dropped per frame: 0 without a host pipeline", "0 indirect executions".
- O pool de streaming do título fica sempre cheio (42–72 M recusas/min em 2374 MB). O log avisa que modelos podem faltar ou aparecer em menos detalhe, então uma sombra de modelo recusado também pode sumir. Isto é hipótese.

## Upstream (consulta anônima em 07/12)
- **#2806** (F15 do backlog #2714), causa medida num comentário: o passe de contagem de tiles `eae3498e6553afa8` publica, em hosts de 32 lanes (NVIDIA), só a contagem de uma wave do console, não a do grupo inteiro. Resultado: só ~74 de ~1000 tiles vivos são re-sombreados por quadro, o padrão de tiles de sol "mortos" ou quadrados. Outro achado no mesmo issue: os blocos 16x16 perto de luzes locais à noite vêm de um descompasso de formato no caminho "constant cost" de sombras RT locais; `rt_local_shadows = low` contorna.
- **#2592** (fechado em favor de #2710/F19): sombras RT tremendo mais um rastro preto no personagem, na v1.2.x. Envolve a substituição `191ecaed66eea3b1` (CS_ShadowRenderTiledCascades) e `LARP_NVIDIA_SHADOW_REPLACE`.
- **#2303** (fechado em favor de #2806): sombras e luzes "popando" de dia.
- **PR #2586** (aberto): "move remaining 10 tiled shadow shaders to wave32 LanePairs". Mexe só no tradutor (`crates/larp-shader/src/emit/by_hash/{stripped_gone,whole}.rs` + teste), então refaz as traduções.
- Notas da v1.2.4, Known issues: "Blocky sun shadow artefacts (NVIDIA) are not fixed in this release. The pull requests that target them (#2586, #2206, #521) need in-game testing first."

## Plano
1. Perguntar ao João em que situação acontece: dia ou noite, perto ou longe, que objetos, parado ou em movimento.
2. Testar o PR #2586 sobre a v1.2.4 como braço A/B. Ele precisa de retradução: ~1 GB a mais no cache de shaders e alguns minutos. Comparar prints na mesma cena e pedir avaliação visual ao João.
3. Ver se o pool de streaming maior (3200) reduz as sombras que somem; os testes de VRAM já em curso ajudam a responder isso.

## 19:38–19:54: medição automática (v1.2.4, 1440p Q FG 3x, save 70%, câmera parada, série de 45 s a ~20 prints/s)
- Braços: `oficial`, `pr2586` (correção, cache de shaders à parte), `replace0` (`LARP_NVIDIA_SHADOW_REPLACE=0`) e `sb3200`.
  - Pastas: `C:\Users\joaop\Projetos\CNF-v1.2.3-agua\medicoes\agua-20261207-19*-sombra-*`.
- **Detector por bloco (32×18):** nos blocos da casa à esquerda, 0–2 eventos em 45 s em todos os braços. Nenhuma piscada periódica de 4–6 s apareceu nessa região e nesse enquadramento.
- **Mapa por pixel** (`comparacao-piscadas-oficial-pr2586.png`): os picos curtos ficam só no Jason (camisa e braços, animação da ligação do Pete, que dura de ~155 a 215 s nesse save).
  - oficial: 9 eventos; pr2586: 28.
  - A animação contamina a medida. **Não dá para concluir** se a correção melhora ou piora a sombra no personagem.
- **Leitura:** a piscada que o João vê não foi capturada automaticamente nesse enquadramento. Hipóteses:
  - outra janela de tempo;
  - outra casa;
  - variação abaixo do limiar.
- **Próximo:** teste humano. Deixar ao João um lançador da v1.2.4 com o PR #2586, cache de shaders separado, para ele comparar no mesmo lugar.
