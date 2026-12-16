import subprocess as sp, pathlib as p
for n in (1614,2460,3051,3186,2438,3009):
 f=p.Path(__file__).parent/f'{n}.diff'
 f.write_bytes(sp.check_output(['gh','pr','diff',str(n),'-R','skuza-oss/vodka']))
 print(n, f.stat().st_size, flush=True)
 sp.run(['git','apply','--stat',str(f)],check=True)
 sp.run(['git','apply','--check',str(f)])
