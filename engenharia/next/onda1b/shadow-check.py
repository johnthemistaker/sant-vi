from pathlib import Path
import subprocess,re
b=Path(__file__).parent
count='shaders/replace/eae3498e6553afa8.compute.hlsl'
write='shaders/replace/b8f3f7979d6bbc50.compute.hlsl'
def classify(src):
 start=src.index('bool b10')
 tail='mask |= 1u << c1;'
 end=src.index(tail,start)+len(tail)
 return re.sub(r'\s+','',re.sub(r'//[^\n]*','',src[start:end]))
for h in [count,write]:
 s=subprocess.check_output(['git','-C',str(b.parent/'onda1/clancy'),'show','v1.9.0:'+h]).decode()
 assert classify(s)==classify(Path(write).read_text('utf8'))
 assert 'RWBuffer<uint>' in s
 assert 'RWBuffer<float4>' in Path(h).read_text('utf8')
print('Identical classification expressions in Next writer and Clancy count/write. Different typed buffer.')
def next_count(v,flag):
 if not v&1:return 0
 x=(v&16 or flag) and not v&512
 a=9 if v&2048 else 0
 if not v&2:a+=6 if v&1024 else (3 if x else 1)
 else:a+= (5 if x else 4) if v&1024 else (2 if x else 0)
 return 1<<a | ((1<<((20 if v&8192 else 18)+((v>>6)&1))) if v&8196 else 0)
def writer(w,flag):
 if not w&1:return 0
 a=not w&0x200 and (w&16 or flag)
 if not w&2:
  if w&2048:c=15 if w&1024 else (12 if a else 10)
  else:c=6 if w&1024 else (3 if a else 1)
 else:
  if w&2048:c=((14 if w&1024 else 11) if a else (13 if w&1024 else 9))
  else:c=((5 if w&1024 else 2) if a else (4 if w&1024 else 0))
 mask=1<<c
 if w&0x2004:mask |= 1<<((((w>>6)&1)|18)+(2 if w&8192 else 0))
 return mask
for flag in [0,1]:
 for word in range(16384):assert next_count(word,flag)==writer(word,flag)
print('32768 CPU model cases passed. Excludes typed reads, edges, order, writes and GPU execution.')
