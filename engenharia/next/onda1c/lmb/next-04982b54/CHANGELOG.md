# Changelog do Sant-VI

O histórico da Vodka até a 0.6.1, base deste projeto, está em [docs/upstream/VODKA-CHANGELOG.md](docs/upstream/VODKA-CHANGELOG.md).

## 3.3.0-dev (em desenvolvimento, `main`)

Frentes de engenharia sobre o controle 3.2. Na bateria de jogo de 13/12/2026, no trecho urbano denso, a soma das três frentes ainda não mostrou ganho de FPS (21,39 contra 21,50 do controle).

- **Frente 03A, envio** (`sant/03a-submissao`, `f8ebe4b`): a fila volta a progredir depois do primeiro Wait não satisfeito (`WAITING_LEN`); a fence adiada continua viva até a publicação tardia; sonda opcional de gravação, fila do motor, publicação de fences e tempo de GPU (desligada por padrão).
- **Frente 02, PSOs** (`sant/02-base-r2`, `56af841`): leitura do catálogo em fluxo, com streams gráficos e shaders compartilhados; falhas de workers contidas; fila opcional de aquecimento de blobs antes do mundo (`LARP_S02_PREWARM`, desligada por padrão).
- **Frente 01, CPU** (`sant/01-base`, `ed6e329`): descritores SRV e UAV retirados passam a ser classificados pelo recurso vivo no host; câmera legada e F7 preservados entre F10 e launcher, sem First Person nas configurações visíveis.

## 3.2 controle (`0175fa2`, `sant/32-mesh-experimental`)

- Seleção de programas mesh S32 validados no limite nativo de PSO, com identidade exata e recurso ao driver quando necessário. É o controle técnico das frentes de engenharia.

## 3.2 (`5c6e86d`, `sant/fase32`), instalação pessoal de referência

- Exploração de famílias de estado gráfico ainda não vistas, com orçamento separado de tempo, RAM e quantidade.
- Prioridade a coortes de estado sem representação e cache de pins COM repetidos por gravação.
- Blocos de streaming completos e sem uso preferidos só dentro de um déficit de corte já existente.
- F9 e F10 redesenhados.

## 3.1 (`97d2813`, `sant/fase31`)

- Ligações de raiz adiadas e contíguas agrupadas; conflitos de upload transitivos indexados, cada um atrás da sua chave.
- Custo de criação de PSO confirmado no uso real; preenchimento das vagas restantes de PSO a partir de receitas verificáveis.
- Varredura única da cobertura de write-watch, preservando resets, falhas e ordem.
- Amostragem das etapas de envio e ligação das zonas de mesh e pixel aos timestamps da GPU.

## 3.0 (`ee54fe9`, `sant/fase3`)

Primeira versão sobre a base Vodka 0.6.1.

- Escritas do driver e detalhe adaptativo desligados.
- RT indexado em FP32, tabelas staged, exportação de Present e limitador de taxa preservados.
- Demanda persistente transformada em base residente e pipelines quad antes da entrada no mundo.
- Timeline V2 alinhada aos novos caminhos de envio, recursos e quadro.
- Falhas de inicialização recuperáveis e progresso garantido mesmo com criação parcial de workers.
