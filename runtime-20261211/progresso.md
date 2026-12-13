# Sant-VI | Desenvolvimento offline

PSOs fechados em S:/Sant-VI-dev/pso-20261211/FECHAMENTO.md. Controle intacto 9ce1d887, PSOs 8edf6cd. Clone físico em src, branch sant/runtime. Compilações em S: sob fila pesada, testes sem janela em C:/Sant-VI-dev/runtime-20261211. O jogo, Vereda, o preload e perfis estão fora do escopo. Não promover.

Hipótese atual. As posições auxiliares de RT aparecem em cerca de 4,25 ms por quadro em parte da confirmação. A cópia de 36 bytes por triângulo pode ser substituída por vértices float3 na mesma precisão e índices compactos onde há reutilização. Medir separadamente gravação, leitura, submissão e memória em cargas sintéticas. Manter o leitor e o escritor compatíveis. Sem dados para projetar o ganho do save.

**Fechamento** em 3ebf188. Consulte [CONTINUIDADE.md](CONTINUIDADE.md), [RELATORIO.md](RELATORIO.md) e [evidence/audit.json](evidence/audit.json). Compilação concluída, sem sessão de jogo.
