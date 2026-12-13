from final import *
from urllib.parse import unquote
d=read(work/'evidence/final.json')
r=read(work/'evidence/verified.json')
rev=d['revision'][:7]
text=ident(work/'relatorio-base.md')
for token,value in [('REV',d['revision']),('SHADERS',d['common']['shader']),('BLOBS',d['common']['blob']),('ROWS',d['controls']['01']['journal'])]:
 text=text.replace('@'+token+'@',str(value))
text+=f"""
## Verificação offline

- Release x64 compilada em modo release com dependências locais e Cargo bloqueado. SHA-256 do executável **{d['exe']}**. O marcador de build corresponde à revisão. O arquivo de dependências contém o backend e a interface. O teste de GPU foi excluído da release e o executável de teste retirado do diretório de uso.
- Componente local da NVIDIA 310.7.0.0, 931.952 bytes. Caminho efetivamente carregado no segundo ensaio **{d['local']['module']}**. SHA-256 **{d['local']['sha256']}**. Assinatura Authenticode conferida na origem e no destino. A cópia de origem foi preservada. Não redistribuir a DLL.
- [25 testes selecionados](logs/cpu-{rev}.log) aprovados, incluindo ausência e incompatibilidade de componente simuladas, suspensão, calibração, inversão, cortes, retenção de recursos e painel F9. O ensaio de GPU é manual, separado desses 25. Não se executou a suíte completa. O [teste F10](logs/reflex-panel-20261212-185712.log) desenhou 20 estados com imagens distintas por resolução em 1920 × 1080, 1280 × 720 e 800 × 450. Ele usa as funções reais de composição do painel e entradas sintéticas. Não testa a navegação por teclado ou controle dentro do jogo.
- [Ensaio D3D12 inicial](logs/gpu-{rev}.out) e [ensaio com a instalação no C:](logs/gpu-local-{rev}.out) na RTX 5060 Ti. O NGX respondeu disponível 1, driver antigo 0, inicialização 1, mínimo reportado 512.15. A matriz de parâmetros respondeu ao teste de escrita e leitura. Cada passagem criou a função NGX 15, avaliou uma imagem sintética, compôs um marcador após o giro e leu os pixels depois da fence. O módulo efetivo foi verificado em cada passagem. Ambos os ensaios produziram as mesmas cinco leituras.

| Saída | Giro solicitado | X inicial | X longe | X perto | Marcador |
|---|---:|---:|---:|---:|---|
"""
for row in d['local']['rows']:
 text+=f"| {row['size']} | {row['yaw']}° | {row['x']} | {row['far']} | {row['near']} | {row['hud']} |\n"
text+=f"""
Os testes usam duas profundidades e um marcador em (68,24). A saída de 1080p usa profundidade em 1280 × 720. Esta é uma prova de avaliação e leitura de pixels. Não passa pela câmera do título, fila real de frames, HUD do jogo ou monitor. As passagens recriam a função, sem reproduzir alternância de tamanho com vários frames concorrentes. A retenção de referências em voo teve cobertura de teste unitário. Não houve medição de ganho de latência, FPS ou custo isolado de GPU.

### Pacote e coleta

- [Manifesto](C:/Sant-VI-dev/reflex-32/Jogar/manifesto.json), [inventário](evidence/verified.json) e [conferência final](evidence/final.json). Foram verificados {d['package']} arquivos do pacote, {d['private']} arquivos privados contando os diários, {d['original']} arquivos da instalação pessoal e os {d['variants_verified']} arquivos fixos das variantes 01–05. A conferência de identidade de arquivo não encontrou compartilhamento físico entre os dois perfis e a origem. Ficaram {d['free']/2**30:.2f} GiB livres no C: no fechamento.
- Os dois CMD foram executados exclusivamente com --dry-run. Cada um coletou amostras reais de NVML/GPM em janelas de 250 ms e cruzou 48 intervalos sintéticos com os dados da placa. [01](evidence/dry-01.json) registrou {d['controls']['01']['samples']} amostras e [02](evidence/dry-02.json) registrou {d['controls']['02']['samples']}. Em jogo, conferir gpu-blocos.csv e gpu-fim.json da própria sessão. Não comparar essas amostras sintéticas com FPS de partida.
- Jogo, Vereda e automações de entrada não foram iniciados. Os hashes dos dois bancos DRS ficaram inalterados. Sem alterações de TDR, perfil NVIDIA, antivírus ou overclock. O hardware pode aceitar o recurso e, ainda assim, a câmera real não fornecer entradas válidas. Falhas em cenas específicas, custo adicional das cópias de profundidade e vetores, artefatos nas bordas e estabilidade prolongada permanecem pendentes.
"""
for link in re.findall(r'\]\(([^)]+)\)',text):
 if link.startswith('https:'):continue
 check((work/unquote(link)).exists(),link)
(work/'ENTREGA.md').write_text(text,encoding='utf8')
names=['ENTREGA.md','reflex.patch','session.json','evidence/final.json','evidence/verified.json','evidence/dry-01.json','evidence/dry-02.json','evidence/clancy-remote.txt','evidence/private-01.json','evidence/private-02.json','test.ps1','panels.py','test-local.ps1','check.ps1','release.ps1','signature.ps1','package.ps1','install.py','seal.py','final.py','report.py','snapshot.py','private.py']
names+=['logs/'+p.name for p in (work/'logs').iterdir() if p.is_file()]
(work/'ENTREGA.sha256').write_text(''.join(sha(work/n)+'  '+n+'\n' for n in sorted(names)),encoding='utf8',newline='\n')
print('Report',len(names),sha(work/'ENTREGA.md'))
