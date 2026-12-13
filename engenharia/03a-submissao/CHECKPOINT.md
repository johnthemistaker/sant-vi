# Sant-VI · 03A · Candidata para auditoria

Raiz S:/Sant-VI-dev/engenharia/03a-submissao. Ramo local sant/03a-submissao no clone src, sem remoto. Não há instalação, aprovação ou abertura de outra frente. Trabalho offline. GPU/DXIL continua pendente e a lista resident-34.s3 não faz parte da candidata.

| Referência | Commit | Árvore |
|---|---|---|
| Controle técnico | 0175fa27aa00da84991a54cf769c4db64be707a0 | db53b8fe28f923718b2b059567ffb86a0123dddf |
| Entrada 02 R2 | 56af84187a818d7c148da0d73bf6ad839ad669a9 | b54a4eaa94cf799139cfedc96d911a052ee872e0 |
| Saída 03A | f8ebe4b10568ef4ad8cfb099609ac57785c6717d | ae59bc10e7d1d1b88fd0c23a5e9fb59e40bd221e |

## Histórico incremental

1. 8037484 separa a etapa de retenção e reproduz a falha após Wait na fila vazia. Quatro falhas esperadas com assinatura específica.
2. 29dcb9e atualiza o espelho sob a guarda de WAITING em todas as inserções. Quatro regressões verdes com duas políticas e duas rotas.
3. 3580a1f mantém posse de fence até a publicação tardia. Prova em logs/late.log.
4. 5086eb3 acrescenta a feature de diagnóstico s03a na biblioteca e na aplicação.
5. f8ebe4b restringe as marcas de serviço à entrega final e preserva o formato esperado pelos testes legados de flush.

A entrada contém o catálogo f7ef65a, a contenção de panic e proteção de prioridade 5d95721 e a opção de aquecimento 56af841. F7, leitura de INI antigo e ocultação de First Person de 2a56c7d preservados. As flags de experimento seguem desligadas. Perfil e exceções em RELATORIO.md. Binário comum sem a feature s03a.

## Identidade de saída

* bin/f8ebe4b/vodka.exe com VODKA_BUILD_ID=sant-03a-f8ebe4b10568ef4ad8cfb099609ac57785c6717d. SHA-256 858cce016696a8b0ab38e274909b5f23a8ce276a2c6724ca0a5ce8696b36c5ae.
* Plano original resident.s3 com SHA-256 453470afe322002ccd965cedf6b7790facfa58688ada591c1076ec6814b78e42. Manter os 177 shaders originais. Não copiar caches de outra identidade.
* evidence/verified.json, evidence/rollback.json, evidence/snapshot.json e SHA256SUMS.txt identificam os artefatos. O clone usa limite raso anterior ao controle por ausência de um pai antigo na origem. O trecho auditado é íntegro.
* Reversão sem checkout em verify.py --quick. Remover os cinco patches 03A em ordem inversa no índice privado deve resultar em b54a4eaa94cf799139cfedc96d911a052ee872e0. A prova completa vai até 0175fa2 e retorna. Para continuidade partir do commit de saída somente após a decisão da coordenação. Como não houve promoção, o recuo operacional é conservar 56af841 intacto.

## Ponto de decisão

A candidata resolve progresso e propriedade. Nenhum ganho de FPS é atribuído. A meta de 30 FPS permanece aberta. Não alterar política de submissão pela forma de quatro operações da última tradução, presente também nos controles. Medir quando a gravação foi entregue e o item efetivamente retirado. Investigar consumidor da fence somente se houver dependência observada. Uma rajada sintética extrema perdeu 61.807 linhas. A ocorrência está preservada e excluída da análise causal. Não houve repetição nas 36 execuções medidas de pressão com as três builds. A passagem forçada de Present é ressalva herdada. Sem execução do título, ainda faltam incidência real, custo integrado, escalonamento e paridade visual.

Ler RELATORIO.md para a interpretação, SUITE.md para reprodução e COLETA.md para a campanha futura. Os arquivos de origem e evidência são locais e privados.
