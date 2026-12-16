from pathlib import Path
import subprocess as sp
v=Path(__file__).resolve().parent
for name,rev in [('vodka','8ae22b02'),('clancy','12728795'),('shadder','e138276c')]:
 d=v/name;dst=v/('ref-'+name)
 def git(*a):return sp.check_output(['git','-C',str(d),*a])
 files=git('ls-tree','-r',rev,'crates/larp-gpu/src','crates/larp-hle/src/modules/dstorage','crates/larp-shader/src').decode().splitlines()
 pairs=[(row.split()[2],row.split('\t')[1])for row in files if row.endswith('.rs') and ' blob ' in row]
 print(name,len(pairs))
 data=git('rev-parse',rev)
 proc=sp.Popen(['git','-C',str(d),'cat-file','--batch'],stdout=sp.PIPE,stdin=sp.PIPE)
 for blob,rel in pairs:
  assert '..' not in rel and rel.startswith('crates/')
  proc.stdin.write((blob+'\n').encode());proc.stdin.flush()
  h=proc.stdout.readline().split();n=int(h[2]);b=proc.stdout.read(n);assert proc.stdout.read(1)==b'\n'
  path=dst/rel;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b)
 proc.stdin.close();proc.wait()