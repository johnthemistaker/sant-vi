from pathlib import Path
p=Path('seal.py')
s=p.read_text(encoding='utf8')
s=s.replace("check(len(m['arquivos'])==192,'package count')","""check(len(m['arquivos'])==len(original['arquivos'])==195 and set(m['arquivos'])==set(original['arquivos']),'manual package inventory')
check(all(seal['Jogar/'+k]==v and (k=='bin/vodka.exe' or v==original['arquivos'][k]) for k,v in m['arquivos'].items()),'manifest integrity')
check(len(seal)==204,'full package')""")
p.write_text(s,encoding='utf8')
