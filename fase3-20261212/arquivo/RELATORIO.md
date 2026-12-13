# Arquivo e limpeza da fase 3

A cópia global das 11 sessões foi concluída antes de qualquer remoção. Foram copiados e verificados por SHA-256 15.564 arquivos, totalizando 4.453.232.236 bytes: logs, inicio.json, fim.json e data de todas as sessões, além de cache/pipelines das quatro sessões da fase 2.5. O manifesto contém os caminhos relativos, tamanhos e hashes.

A inspeção verificou encerramento pelas evidências fim.json e logs/exit.json, jogo e processos relacionados fechados, caminhos, pontos de reanálise, hardlinks e acesso sem escritores aos arquivos candidatos. Foram removidas as 33 subárvores cache, data e temp autorizadas, contendo 327.717 arquivos e 25.449.312.405 bytes lógicos. Nenhuma pasta foi pulada e nenhum erro foi registrado.

Conferência posterior: as 11 raízes mantêm logs, logs/exit.json, inicio.json e fim.json; nenhuma das 33 subárvores removidas permanece.

Espaço livre em C: antes da limpeza: 3.827.847.168 bytes; depois: 29.922.463.744 bytes; aumento medido: 26.094.616.576 bytes (24,30 GiB). As variações de espaço livre podem incluir atividade simultânea do sistema. Espaço livre em S: ao término: 267.287.810.048 bytes.

Evidências detalhadas: manifesto-sha256.json, relatorio-limpeza.json e logs arquivo-f3-20261212-031609.log e limpeza-f3-20261212-031943.log nesta pasta. Os scripts executados estão em fase2/20261211-234652-c8ad9f56014c/.
