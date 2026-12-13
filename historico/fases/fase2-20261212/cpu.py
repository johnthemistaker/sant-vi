from resume import *
def cpu(tag):
 sweep=lines(tag,"SWEEP")
 batch=lines(tag,"BATCH")
 assert len(sweep)==len(batch)==120
 return dict(upload=group(sweep,['n','q','span','fast'],['ns']),roots=group(batch,['limit','fast'],['locks','us']))
if __name__=='__main__':
 d=cpu('cpu1')
 for table in d.values():
  for k,v in table.items(): print(k,v)
 (root/'evidence/cpu.json').write_text(json.dumps(d,indent=2))
