# Sant-VI 3 | Protocolo local

Abra um único atalho de C:\Sant-VI-dev\fase3-20261212\Jogar em uma conta Windows comum e mantenha a janela da fila aberta. O runtime usa Series X em 1080p, DLSS Quality K a 1280 × 720, Full, iluminação alta, reflexos médios e RT. FG, RR e XeFG ficam desligados.

* 01 limita a 30 FPS e é a referência de uso.
* 02 limita a 40 FPS. O período de 25 ms não garante a entrega nesse ritmo.
* 03 repete 30 FPS com Timeline V2. Use para investigar uma pausa. A gravação é volumosa e pode interferir na fluidez. Prefira uma sessão curta e feche depois de reproduzir o problema.

## Onde os dados ficam

Os três atalhos compartilham somente o perfil privado da Fase 3 em C:\Sant-VI-dev\fase3-20261212\partida. O save inicial é uma cópia verificada, independente do Vereda. O progresso privado e o cache persistem entre partidas. Cada abertura cria uma pasta datada em partida\sessoes com temp e logs próprios. O executável, as DLLs, os leitores de shader e o plano ficam em Jogar. Mantenha essa pasta intacta para passar na conferência do manifesto.

O lançador confere o executável do título, a configuração e os hashes DRS. Aguarda a fila de uso da máquina, recusa outra instância detectada e não requer elevação. Os mínimos iniciais são 3 GiB em C para 01 e 02 e 5 GiB para 03. O supervisor solicita fechamento ao atingir 4 h, 240 s sem crescimento de log ou menos de 2 GiB livres. Após 18 s sem resposta ou abaixo de 1 GiB, encerra o grupo. Salve e saia pelo jogo antes do limite. Em caso de falha da conferência DRS, preserve os logs e investigue a mudança antes de reutilizar o pacote. Não restaure nem edite os bancos do driver como atalho.

## Como comparar

1. Registre o horário de abertura, o início efetivo do controle e qualquer mudança de foco. O carregamento inicial e a compilação de pipelines devem ficar fora da média em movimento.
2. Saia do deque, cruze o estacionamento e dobre na esquina da oficina. Registre a aproximação até a caixa elétrica separadamente, inclusive a passagem pela oficina. O trecho comparável começa na caixa elétrica junto ao prédio residencial. Confirme, em ordem, a caixa, as palmeiras, a NW 3rd Ave, os pilares e a curva de saída do viaduto. Termine na primeira confirmação da curva. Mantenha o deslocamento a pé. O cais serve somente de teste leve.
3. Use capturas sequenciais, mudanças de marcos e as amostras de geometria e texturas para verificar movimento e streaming. Uma imagem congelada com espera de pipeline conta integralmente. Se houver desvio ou obstáculo, documente e separe os intervalos antes de comparar. A aproximação e a continuação em outra rua são recortes próprios.
4. A rotina manual não injeta comandos nem tira capturas. Para reproduzir as análises automáticas já realizadas, consulte as imagens numeradas das sessões de bancada e os CSV em S:\Sant-VI-dev\fase3-20261212\evidence. Para comparar caches, use cópias independentes da mesma imagem antes de cada execução. Jogar várias vezes no perfil persistente também aquece a rota.
5. Registre média efetiva por intervalos de Present, p95, p99, máximo e contagem estrita acima de 100, 500 e 1.000 ms. Acompanhe o DXGI local, o orçamento simultâneo e as amostras acima da meta interna. Confira play.err, play.log, config.json, events.log, exit.json e, no 03, timeline.tsv. Não some spans sobrepostos de workers ou filas.

O limite de tempo dos atalhos manuais é diferente do usado na bancada automática, que foi mais curto. A fila e o supervisor ficam ativos durante a sessão.

## Próximo ensaio de engenharia

A campanha anterior está encerrada. Não há repetição automática agendada. Os atalhos do usuário continuam apontando para ee54fe9 e o plano de 3.925 pares. O material em S: é privado e não tem atalho de jogo.

Para uma futura bateria autorizada, criar uma imagem independente da mesma semente s3-rua2 por processo, sem compartilhar gravação de blobs, diário, temporários ou save com Jogar. Conferir o mesmo driver, o mesmo save, a mesma fita, visão e controlador. Usar o supervisor e o limite de espaço originais. Interromper em perda de foco, bloqueio ou falha de integridade. Exigir fim da amostra, log drenado, cinco marcos, referências iguais, confirmação da soltura das teclas, ausência de erro de dispositivo e hashes DRS iguais. Sem intervenção do modelo no trajeto.

1. Repetir A/A do perfil jogável para observar a dispersão atual. Manter as interrupções de frame no recorte.
2. Isolar o efeito do plano de 3.926 pares com todas as flags P0 desligadas e sem histórico importado. Separar a aproximação pelo estacionamento do trecho dos cinco marcos. Procurar b281512e e 10199eec por chave completa entre as criações, as esperas e a entrada no menu. Uma chave no plano não prova materialização.
3. Em cópias próprias da imagem, comparar AB/BA com a mesma seleção congelada. Medir uma alteração por vez. Começar pelo índice de conflitos e pelo caminho de cópias disjuntas. Registrar frequência de ativação e custo sob cauda. No teste da varredura, usar watch_singletons para contar peças, tentativas, consultas bem-sucedidas, modo efetivo e tamanho da união. O watch_batch inclui o tempo do lote inteiro.
4. Reservar sessões separadas para o aprendizado. Regenerar o identificador de campanha se mudarem driver, GPU, título, tradutor ou perfil. Nunca copiar um diário aprendido para o controle. Fixar a fotografia do aprendizado antes de uma comparação pareada. Rejeitar uma expansão que desloque criações confirmadas ou cause pressão de RAM, demora de abertura ou mais travadas.
5. Exigir uma rua ainda não usada na seleção e uma sessão longa antes de promoção. Comparar geometria, reflexos, RT, iluminação, materiais e transparências nos mesmos marcos. Falhas visuais, remoção de dispositivo, perda de eventos sem explicação ou salto de orçamento cancelam a promoção. Só considerar FG depois de validar base, margem e estabilidade.
