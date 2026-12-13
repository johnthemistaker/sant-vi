from measure import *
def fmt(v,k=2):
 if v is None:return '—'
 return f'{v:.{k}f}'.replace('.',',')
def t(headers,rows):
 return '| '+' | '.join(headers.split('|'))+' |\n|'+'---|'*len(headers.split('|'))+'\n'+'\n'.join('| '+' | '.join(map(str,line))+' |' for line in rows)
def write(name,s):
 (root/name).write_text(s,encoding='utf8')
def md(n,k):return metrics(n,k)
def join(a,n=2):return ' / '.join(fmt(x,n)for x in a)
A={n:md(n,'nofocus')for n in group}
C={n:md(n,'clean')for n in group}
H=csvrows_for_ram=list(csv.DictReader(open('ram.csv',encoding='utf-8-sig')))
M={x['n']:x for x in H}
labels={'R1':'Reflex 01 · Boost','R2x':'Reflex 02 · falha','R2':'Reflex 02 · nova tentativa','B':'01 · controle B','UI1':'04 · 1ª com batida','UI2':'04 · 2ª sem batida','UIW':'05 · combinação + WATCH_BATCH','U':'02 · UMAD','I':'03 · ISSUE'}
raw=t('ID|Perfil real|Início|Processo (s)|Até DLSS (s)|Blocos|GPU|Diário inicial|Saída',[[n,labels[n],D[n]['info']['session'][9:15],fmt(D[n]['info']['wall'],1),fmt(D[n]['info']['dlss_at'],1),len(D[n]['blocks']),len(D[n]['gpu']),D[n]['info']['rows'],D[n]['info']['returns']]for n in names])
runs=t('ID|Segundos|Quadros|FPS|p50 / p95 / p99 (ms)|Máx. (ms)|>100|>500|>1.000|PSO (s)|Teto¹|Limpo²',[[n,fmt(v['seconds'],1),v['frames'],fmt(v['fps']),join([v[x]for x in ['p50','p95','p99']],1),fmt(v['maxms'],1),*[str(v['p'+k])+'/'+str(v['x'+k]) for k in ('100','500','1000')],fmt(v['pso_s']),fmt(v['ceiling']),fmt(C[n]['fps'])]for n,v in A.items()])
modes=['full','world','nofocus','main','strict','4k','equal','clean']
sen=t('ID|Log inteiro|Pós-DLSS|Principal|Foco ≥50%|Foco 100%|≥4 mil|Janela inicial|Limpo|Limpo 8–10 mil',[[n,*[fmt(md(n,z)['fps']) for z in modes],fmt(metrics(n,'dense',[x for x in selected(n,'clean') if 8000<=x['draw']<10000])['fps'])] for n in group])
gpu=t('ID|Fila|Lacuna|Sem envio|Atrás COPY|Execute|Uso GPU|SM ativos / ocupação|Banda DRAM|W¹|CPU eq.|Draws',[[n,*[fmt(v[k])for k in ('gfx','gap','ns','copy','exe')],fmt(v['gpu_pct'],1),join([v['sm_busy_pct'],v['sm_occupancy_pct']],1),fmt(v['dram_bw_pct'],1),fmt(v['power_avg_w'],1),fmt(v['cpu_cores']),int(v['draw'])]for n,v in A.items()])
vram=t('ID|GPU máx. MiB|DXGI no pior ponto|Folga mín.|Acima / amostras|Compartilhada|Livre / texFree|Fora dos pools',[[n,fmt(A[n]['peak'],0),x['used']+' / '+x['budget'],x['worst'],x['over']+' / '+x['samples'],x['shared'],join([float(x['free']),float(x['texfree'])],0),fmt(float(x['low_nopool']),0)] for n,x in M.items()])
progs=t('ID|Blocos limpos|df4b · ms e ocorrências|a6a6 · ms e ocorrências|adc5 · ms e ocorrências|Draws|Fila GPU|Sem envio|Execute',[[n,v['blocks'],*[fmt(v[k],3)+' ('+str(v[k+'_cov'])+')' for k in ['df4b','a6a6','adc5']],fmt(v['draw'],0),fmt(v['gfx']),fmt(v['ns']),fmt(v['exe'])]for n,v in C.items()])
def slow(n):
 d=D[n];rows=selected(n,'nofocus')
 return [x for x in d['cre'] if any(r['start']<=x['z']<=r['end']for r in rows) and x['ahead']=='false' and int(x['us'])>100000]
cache=t('ID|Cortes FRONTIER ≥|Ahead >100 ms¹|Demanda >100 ms|Pior intervalo|Sem PSO >100 máx. (ms)',[[n,D[n]['info']['skips_ge'] or 's/ registro',D[n]['info']['warm_slow'],len(slow(n)),max([x for x in D[n]['hits']if cut(D[n]['blocks'][x['i']],'nofocus')],key=lambda r:r['ms'])['local'],fmt(A[n]['worst_nonpso'],1) if A[n]['worst_nonpso'] else '—']for n in group])
write('ANALISE-32.md',f"""# Sant-VI 3.2 · auditoria das partidas de 12/12/2026

## Decisão

Usar a revisão 0175fa2, perfil experimental 01 B, como controle técnico para evolução do código. Manter o perfil pessoal 5c6e86d independente. Nenhuma variante nova demonstrou vantagem causal que justifique mudar o padrão. O 04 é o único candidato gráfico a manter como desafiante. A prioridade para FPS contínuo é reduzir esperas antes do envio. A prioridade para congelamentos é limitar criação de PSOs no caminho crítico.

**Atualização do jogador.** A batida ocorreu em UI1, a primeira 04 (19h39). UI1 fica no inventário e nas estatísticas gerais, fora do julgamento de qual versão adotar. UI2 é a passagem 04 sem batida, porém repetida no cache aquecido. Sem a UI1 restam 46.414 intervalos em 1.801,55 s, 25,76 FPS, 26,37 no cenário sem esperas e 27,26 no recorte limpo. Das 94 pausas acima de 100 ms, 50 têm PSO e 44 não. Todas as 19 acima de meio segundo têm PSO. A conclusão independe da passagem com interferência.

**Recorte de decisão entre variantes.** Só os cinco perfis de 0175fa2, uma passagem por configuração, excluindo UI1 e toda a linha de Reflex. 32.649 intervalos em 1.256,69 s dão 25,98 FPS, ou 26,47 retirando matematicamente 23,50 s de espera. São 64 intervalos >100 ms, 31 com PSO e 33 sem. Todas as dez pausas >500 ms têm PSO. Nos 138 blocos limpos, 19.200 intervalos em 702,81 s dão 27,32 FPS. 114 blocos ficaram abaixo de 30 e 118 tiveram fila gráfica acima de 25 ms. Um passou de 33,33 ms de fila. Na média ponderada, 36,60 ms por quadro, 27,67 ms na fila, 6,81 ms sem envio e 18,30 ms de CPU em ExecuteCommandLists, com sobreposição. Ver [agregados por população](populacoes.csv).

A análise foi refeita sobre as sessões encerradas. Nenhum processo do título foi iniciado. Nenhum save, cache, perfil ou fonte operacional foi alterado. Os horários são locais de Brasília. Artefatos e dados são privados.

## 1. Identificação e integridade

{raw}

Os nomes dos dois últimos testes descritos na conversa não coincidem com os registros. Às 20h01 foi UMAD. Às 20h18 foi ISSUE sozinho, confirmado por perfil 03, flags e três chaves carregadas. Só existe uma execução isolada de cada transformação. O 04 foi repetido. O jogador confirmou a interferência na primeira dessas duas execuções.

Ambiente comum confirmado pelos arquivos de configuração e pelos logs de partida. Xbox Series X, saída 1920×1080, criação DLSS em 1280×720, Qualidade K, 40 FPS configurados, FG e RR off, RT indexado, FRONTIER 640, PIN_CACHE, REFILL, COPY_ORDER e WATCH_SWEEP. A camada de perfil prevalece sobre preferências salvas. A criação da feature não certifica cada dispatch. Os dois retornos do perfil Reflex 02 pertencem a a1f94ef, assim como R1. Os demais são 0175fa2. Hash do executável conferido por sessão. RTX 5060 Ti, driver 621.40. 16.493 leituras de GPU, zero parciais declaradas e gpu-errors.log vazio. Os hashes DRS antes/depois coincidiram por sessão. Os blocos exportados concordam com os tempos brutos e a contagem de draws. Não houve registro de marcas perdidas nas zonas nem descarte médio reportado por falta de pipeline. Há perda natural de cobertura no início e fim de processo e agregação dos contadores.

O início do processo até a criação do DLSS inclui permanência em menu e perda de foco. Os 784 s em U explicam a média bruta enganosa. Não interpretar esse tempo como custo do carregador. A primeira tentativa R2x não chegou ao 3D mensurável. Não entra nos FPS.

## 2. Como comparar

O percurso foi o mesmo segundo o jogador. Não há telemetria de posição, gravação de vídeo ou marcos sincronizados para confirmar velocidade, trânsito, câmera, duração e instante da batida. Nenhuma inferência de posição por contagem de draws. As duas passagens 04 permanecem separadas. Não removi seletivamente nenhuma colisão ou trecho lento.

Reconstruí os 130.132 intervalos brutos do título em 784 blocos completos, com 4.011,61 s de apresentações, a partir de end_unix_us e samples_us. Para reduzir contaminação, o **principal** exige blocos iniciados pelo menos 10 s depois da primeira criação do DLSS e média de pelo menos 2.000 draws por quadro. Inclui perda de foco para não apagar congelamentos que a antecederam. Mede carga 3D provável, sem garantia de movimento ininterrupto. O recorte de sensibilidade por foco aparece abaixo. Não confundir o código interno nofocus com ausência de foco exigida. Ele desativa o filtro de foco.

Somar intervalos em microssegundos e dividir a contagem pelo tempo produz o FPS efetivo. p50 é a mediana e p95/p99 usam posto superior. Interseção com PSO usa a união de esperas S3 wait de pelo menos 2 ms e stall on draw/dispatch de pelo menos 50 ms, deduplicadas no relógio de parede da chamada. Só S3 wait altera o total em menos de 2 ms. O indicador pso_wait_ms dos hitches concordou nas 97 classificações. As somas concorrentes dessa coluna não são subtraídas. O limiar é estrito e as colunas de travadas são cumulativas, com PSO / sem PSO.

{runs}

¹ Mesmo número de quadros dividido pelo tempo após retirar apenas a união de esperas PSO visíveis. É um cenário aritmético otimista localizado, não o limite absoluto da máquina. ² Blocos do recorte com pelo menos metade das amostras em foco, sem intervalo >100 ms e sem interseção de espera registrada no bloco inteiro. Essa seleção é favorável e não substitui o principal.

**Resultado combinado descritivo.** 52.015 intervalos em 2.000,91 s, 26,00 FPS. Houve 97 travadas >100 ms, 53 com PSO e 44 sem. As 20 acima de 500 ms e as 11 acima de 1 s coincidiram com PSO. Houve 39,98 s de sobreposição nos 41,33 s dos 53 intervalos longos com PSO. Os outros 44 somaram 5,26 s. Tirando 42,88 s de esperas observadas em todo o recorte, a média iria a 26,56 FPS. Logo, eliminar essas esperas seria muito perceptível, mas insuficiente para sustentar 30. Não se trata de oito réplicas equivalentes. Agregar não permite testar significância.

## 3. Sensibilidade à seleção

{sen}

Log inteiro inclui somente a cobertura dos intervalos exportados, com menus. Pós-DLSS começa no primeiro bloco completo iniciado após a criação, sem filtro de draws. Foco usa a proporção das amostras NVML com a janela em primeiro plano. As colunas ≥4 mil e janela inicial são variantes do corte com foco ≥50%. A janela inicial restringe os inícios de blocos a 10–160 s após a criação. O último recorte seleciona 8.000 a 9.999 draws por quadro em blocos limpos. Não é pareamento exato. As tabelas por bloco permitem mudar os cortes sem reabrir o jogo.

No controle B, a pausa de 9,28 s começou às 19h34min09,745s. A primeira leitura fora de foco durante a pausa veio aproximadamente 3,17 s depois. Excluir o bloco por foco esconderia o maior congelamento. Em R1 a pausa de 7,21 s precedeu a perda de foco em cerca de 5,69 s. Em I cerca de 41 s saem com o filtro de foco. Não tratar o resultado bruto como comparação justa.

O cap de 40 foi configurado em todos. Só um dos 389 blocos do recorte principal atingiu 39 FPS de média. Apenas 1.054 intervalos ficaram entre 24,5 e 25,5 ms, uma aproximação de cadência que não prova ação do limitador. A carga sustentada da cidade está longe do teto. Não misturar a média de telas leves presas em 40 com desempenho de rua.
""")
with (root/'ANALISE-32.md').open('a',encoding='utf8') as f:f.write(f"""
## 4. Reflex, falha e validade do contraste

**O Frame Warp não entrou em operação nas duas tentativas.** O segundo atalho solicitou a função e o Reflex Boost continuou disponível, mas ambas registraram available=Some(0), needs_driver=Some(0) e init_result=Some(-1160773628). Em 32 bits isso corresponde a 0xBAD00004, FeatureNotFound no [cabeçalho da NVIDIA](https://github.com/NVIDIA/DLSS/blob/main/include/nvsdk_ngx_defs.h#L94-L115). O controle R1 também fez a consulta com o mesmo resultado. Na segunda tentativa o estado alterna entre Menu e Init, sem registro de Applied, verificação de módulo aplicado, criação bem-sucedida da feature 15 ou composição. failures=0 não conta reprojeções. A barreira de inicialização já impede o uso. Ver [capacidade](R2/play.err:46) e [entrada em Init](R2/play.err:1118). Todos os processos com gameplay usaram Boost via Streamline.

- R2x durou 9,25 s e não produziu intervalos de gameplay. A fila mostrou −1, mas o processo retornou 2147483651, ou 0x80000003. Há uma exceção não tratada na imagem do título em +0x31f50, [linha 167](R2x/play.err:167). O [relatório de crash](R2x/crash.log) diz Game Init, quadro 0, 836 pedidos de streaming. A pilha não estabelece causa. Não apareceu evento correspondente nos canais Application/System no intervalo consultado de 19h18min55s a 19h20min10s. A segunda execução percorreu o mesmo obstáculo NGX sem cair. Não atribuir o encerramento à DLL nem ao streaming sem reprodução.
- O [teste sintético](S:/Sant-VI-dev/reflex-0175fa2/logs/gpu-local-a1f94ef.out) encontrou a função. Prioridade posterior para comparar qual inicialização NGX ocorreu primeiro, módulos e diretórios realmente usados, Streamline, contexto do dispositivo e parâmetros do teste versus o jogo. O código em framewarp/gate.rs guarda a primeira leitura de capacidades. Confirmar uma hipótese de ordem de inicialização antes de alterar qualquer coisa. Exigir criação, avaliação, composição e apresentações com câmera em movimento para declarar funcionamento real.
- R1 e R2 não constituem medição de benefício do Frame Warp. A repetição após falha também não é uma repetição fria garantida. Os tempos de clique e resposta visual não foram medidos.

## 5. Cache e PSOs

{cache}

¹ Apenas linhas S3 create observáveis com ahead=true e tempo >100 ms durante todo o processo. O logger em pipeline/make/resident.rs emite criações lentas (≥20 ms) ou recusas fora de Trace. Não representa o total criado. Custos paralelos não devem ser somados como tempo de boot. O último contador skips é um limite inferior, porque só é impresso em potências de dois. O prazo e a folga de memória são condições de admissão do FRONTIER. Oferecer 640 não significa começar ou concluir 640.

- As [variantes](S:/Sant-VI-dev/variantes-5c6e86d/ENTREGA.md) tinham cópias privadas do mesmo estado inicial, com 26.050 traduções e 5.627 blobs, além do [controle Reflex](S:/Sant-VI-dev/reflex-0175fa2/ENTREGA.md). O catálogo registra 88.588 receitas nas passagens iniciais e 88.589 no segundo 04. A origem tinha 1.999 linhas de diário. UI2 iniciou com 2.010, já aquecido por UI1. Preservar o cache compartilhado do driver é correto para uso normal, mas produz ordem e efeito residual não controlados. Os novos hashes DXIL também mudam a reutilização de blobs.
- As 57 criações sob demanda acima de 100 ms do principal, relativas a 34 chaves, foram gráficas, com cold_us positivo, cached_us e rejected zerados. São 28 bases e 29 variantes quad contando repetições. Nenhum par exato estava no plano estático nem no diário de origem das primeiras passagens. Isto não exclui histórico nativo, especulação tardia nem o diário ampliado de UI2. Uma chamada sem blob do aplicativo não prova cache interno do driver frio.
- O mesmo grupo 6d148da2, 008852d0, b07acae5 e 81f046d3 bloqueou R1 e B. A mesma chave 6d148da2 levou cerca de 2.046 ms na criação em B e 76 ms em UI1, ambas sob demanda e sem blob informado. Em UI2 as quatro foram criadas antes do uso, com blob, em aproximadamente 25–37 ms por objeto. Os quatro custos podem se sobrepor. Esse é um forte motivo para não creditar o desaparecimento da pausa ao shader otimizado. Testar elegibilidade da receita, prazo, primeiro uso, cache e prioridade por chave. Não codificar uma lista fixa de exceções.
- Em 52 das 53 travadas com interseção de PSO, thin_wait foi a maior dentre as parcelas de hitch comparadas. Nas outras 44 sem interseção, preparação foi a maior em 30, thin_wait em 10, present em 3 e gpu_wait em uma. O pior caso sem PSO durou 237,12 ms em UI2 às 19h51min23,5s e incluiu 137,8 ms de preparação. Nenhum desses 44 casos coincidiu com linha de drivercache dentro do evento ou até 50 ms nas bordas. Isso não exclui trabalho interno do driver.

## 6. Caminho crítico e GPU

{gpu}

Medianas dos blocos em ms por quadro, salvo uso e sinais dos sensores em porcentagem. W¹ é a mediana das amostras de média móvel de potência. CPU eq. é o uso do processo em processadores lógicos equivalentes. A fila gráfica já contém trabalho compute executado nela. Sem envio é parte da lacuna. ExecuteCommandLists é custo na CPU que pode coincidir com execução na GPU. Não somar as colunas. Os sensores abrangem toda a placa, com janelas próprias, e não cada shader.

- Em 228 blocos limpos, 31.834 quadros e 1.161,74 s, 27,40 FPS. 185 blocos ficaram abaixo de 30. A fila excedeu 25 ms em 194 blocos, porém só um excedeu 33,33 ms. É forte sinal de oportunidade para 30 via alimentação da fila e necessidade de atacar a GPU para 40.
- Nos 175 blocos limpos com notSent ≥5 ms houve 26,34 FPS, fila mediana 28,07 ms, 7,98 ms sem envio, 19,58 ms em Execute, 81% de GPU e 8.687 draws. Nos outros 53 foram 30,90 FPS, 27,82 ms, 2,59 ms, 16,74 ms, 92% de GPU e 7.032 draws. As cargas diferem. A diferença de FPS não estima o retorno de um patch.
- Na média ponderada dos blocos limpos, o quadro tem 36,49 ms. Para 30 faltam 3,16 ms. Há 6,88 ms sem envio e 27,56 ms de fila, mas parte da tradução é de trabalho futuro e nem toda lacuna é removível. A [análise vinculada anterior](S:/Sant-VI-dev/fase3-20261212/evidence/p0-link-summary.json) mediu cerca de 2,8–2,94 ms da tradução pertencentes à mesma chamada de envio em outra coleta. O primeiro passo precisa reproduzir a dependência por lista.
- Não há sinal de cap de potência nas amostras. Pico de 97,84 W e 65 °C no recorte, clock mediano 3.007 MHz em todas as runs, máscara 0x400 constante. Baixa ocupação média e banda não provam desperdício recuperável. Para reduzir a fila, medir por passe, área, geometria e trabalho efetivo. Aumentar o consumo não é objetivo.

### Trabalho dos três shaders em blocos limpos

{progs}

Cada célula de shader contém a mediana em ms por quadro nos blocos onde o par mesh/pixel aparece entre os mais caros. O número entre parênteses é o de blocos com observação. A ausência não equivale a zero. O [detalhamento](variantes.csv) inclui custo por trecho e contagem de trechos. Esses dados não são um perfil de ocupação por instrução e não permitem normalizar por pixels ou triângulos.

As identidades aceitas e os registros de draws indicam exercício real dos caminhos alvo. Nenhuma recusa explícita das variantes. O UMAD mudou apenas adc5c689b0552cc2. Para df4b2c7798c14c90 e a6a6702e5c2a8ba9 o combinado carrega apenas ISSUE. O perfil U cai no código original nesses dois casos. O 03 carregou ISSUE nos três. WATCH_BATCH foi solicitado só em UIW. O contador de ativação por lote não consta destes logs, portanto não há medida do uso efetivo por lote.

## 7. VRAM

{vram}

Pico de memória dedicada do dispositivo por NVML no recorte principal. Orçamento local DXGI e demais colunas em MB conforme o runtime. Para não perder amostras entre blocos, usei todos os relatórios de memória a partir de 10 segundos depois da criação do DLSS até o encerramento, inclusive pausas. Cada linha de memória descreve o instante de menor folga daquela execução. Livre inclui texFree. Livre interno não equivale a bytes liberáveis integralmente ao sistema.

Há quatro amostras acima do orçamento em 209, em B, UI2 e I. No caso mais apertado, 569 dos 684 MB livres estavam nos heaps de texturas. Merece estudar blocos inteiros ociosos, fragmentação por idade, alias, cópias e geometrias. A medição do DXGI é esparsa, sem prova de paginação responsável por uma pausa. Separar uso do processo de VRAM global e memória compartilhada. Não reduzir mips ou texturas por causa deste dado.

## 8. Decisões e limites

- **Controle B 0175fa2** como ponto de partida de engenharia. Conservar o caminho de controle e instrumentação. FRONTIER, REFILL, PIN_CACHE, COPY_ORDER e WATCH_SWEEP ficam provisórios por continuidade, sem alegar benefício isolado. Incluir ablação automática futura de FRONTIER e do custo de PIN_CACHE.
- **04** é a combinação a preservar como candidata desligada. Nos recortes limpos deu 28,40 e 28,42 contra 27,29 do controle. Entretanto o tempo gráfico mediano foi 27,47 e 27,73 versus 27,82. NotSent e Execute caíram mais e a vantagem desaparece no estrato de 8–10 mil draws. UI1 foi a passagem com batida confirmada e durou cerca de 50 s menos no recorte. Não a usei para escolher o padrão. UI2 ficou 2,03 FPS acima de B no principal, mas a diferença cai a 0,61 FPS no teto aritmético sem PSOs e se inverte para −0,56 FPS no estrato limpo de 8–10 mil draws. O intervalo interquartil dos FPS dos blocos limpos ficou em 25,43–28,11 no controle e 25,95–29,44 em UI2. É dispersão dentro da run, não intervalo de confiança do efeito. Não há repetição independente em condição idêntica para estimar variabilidade entre runs. A descrição dos logs e a escolha dos filtros são retrospectivas.
- **02 UMAD e 03 ISSUE individuais** ficam fora do padrão. Em carga limpa marcaram 26,67 e 26,41. Não há evidência suficiente para anunciar regressão causal nem ganho. Reavaliar só com profiling por passe que justifique o investimento.
- **05 WATCH_BATCH sobre o combinado** fica fora. Apenas 27,43 FPS limpos e p95 de 51,66 ms. A ausência de pausa >500 ms no principal merece registro, não atribuição ao filtro de memória. Não abrir outra rodada manual só para isso.
- **Reflex 2 e FG** ficam fora do desenvolvimento de desempenho principal. Preservar a branch para diagnóstico futuro. O controle mantém Reflex Boost.
- Nenhum destes testes demonstra paridade visual por comparação de imagem e não há A/A intercalado nem ordem randomizada. As versões com o mesmo executável compartilham possível aquecimento global. Não confundir dezenas de milhares de frames correlacionados com dezenas de milhares de experimentos independentes.

## Evidências para reprodução

As pastas R1, R2x, R2, B, UI1, UI2, UIW, U e I contêm as cópias dos logs e da fila quando encontrada. [Inventário de origens](origens.json). Para recalcular nesta pasta use Python 3.12 com -B, primeiro parse.py, depois measure.py e extra.py. Não executar snap novamente. Os scripts só leem as cópias, origens auxiliares e hashes dos binários, produzindo arquivos de análise aqui. O módulo base.py enumera os IDs esperados. Se os originais forem arquivados depois, use as cópias congeladas e o inventário em vez da checagem de presença no C.

- [Sessões](runs.csv), [métricas por recorte](metrics.csv), [sensibilidade](sensibilidade.csv) e [blocos classificados](blocos.csv). Em metrics.csv, nofocus indica o principal, main usa foco ≥50% e clean é o recorte limpo. Use [principal.csv](principal.csv) como referência.
- [97 travadas](pausas.csv), [57 criações lentas](slow-psos.csv), [todas as esperas registradas](ps.csv), [todas as criações registradas](cre.csv) e [carregamento das variantes](mesh.csv).
- [Memória](ram.csv), [relatórios individuais DXGI](mem.csv) e [zonas por estrato](zonas.csv). Cruzamento por tempo aproximado, sem timeline V2. Para comparação de orçamento depois da entrada use ram.csv, não o subconjunto que cai estritamente dentro dos blocos.
""")

