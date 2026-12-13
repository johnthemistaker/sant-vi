from percurso import *
x=Atlas()
out={}
for name,first,last,base in [('s3-confirm40',47,102,46),('s3-rua2',177,226,52),('sant-control-rua',60,109,52),('s3-rua',88,132,52)]:
 r=[]
 for i in range(first,last+1):
  j=round(base+(i-first)*(95-base)/(last-first))
  m=x.locate(gray(path(name,i)),j-6,j+6)
  r.append([i,*m])
 out[name]=r
 print(name,[(i,k,round(z)) for i,k,z,*rest in r if i%5==0 or i>=last-5],flush=True)
(home/'evidence/landmarks.json').write_text(json.dumps(out))
