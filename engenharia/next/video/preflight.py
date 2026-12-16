from pathlib import Path
s=Path('deploy.py').read_text('utf8')
s=s.replace("exe=stage.parent/'target/release/vodka.exe'","exe=bk/'bin/vodka.exe'").replace("assert ('sant-next-'+new).encode() in exe.read_bytes()","assert ('sant-next-'+old).encode() in exe.read_bytes()")
exec(compile(s.split("(root/'bin/xess').mkdir()")[0],'preflight','exec'))
print('pending',len(pending), 'flag count',len(item['ambiente']))
