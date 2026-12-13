import os,sys,csv,stat,json,shutil
from pathlib import Path
out=Path(sys.argv[1])
projects=Path(r'C:\Users\joaop\Projetos')
sant=projects/'Sant-VI'
roots=[projects,Path(r'C:\ReC-relatorios'),Path(r'C:\Games\VIctory-NVIDIA\src-2026.11.27.5-custom')]
links=[]; errors=[]
def scan(root,top=False):
    try:
        info=root.lstat()
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            links.append([str(root),os.readlink(root),os.path.exists(root),info.st_reparse_tag]);return [0,0,1]
        if not root.is_dir(): return [info.st_size,1,0]
        with os.scandir(root) as entries:
            n=c=j=0
            for e in entries:
                if e.is_dir(follow_symlinks=False) or e.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    sn,sc,sj=scan(Path(e.path));n+=sn;c+=sc;j+=sj
                else:
                    n+=e.stat(follow_symlinks=False).st_size;c+=1
            return [n,c,j]
    except OSError as ex: errors.append([str(root),str(ex)]);return [0,0,0]
cold=[]
targets=[*(sant/'forks'/v for v in ['clancy-1.6.2','larpcity-1.3.0','vodka-0.4.8','vodka-0.4.15']),
*(projects/'CNF-v1.2.4'/v for v in ['cache-sombra','origem','medicoes','Larp-teste/bin-fgnativo','Larp-teste/bin-fg-streamline','Larp-teste/data-b1']),
*(sant/'laboratorio'/v for v in ['build','origem','pacote-oficial','fonte','Larp-agua']),
sant/'ReC-relatorios'/'_work']
sizes={}
for p in targets:
    if p.exists():
        sizes[str(p)]=scan(p)
for p in roots: scan(p)
with (out/'juncoes.tsv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f,delimiter='\t');w.writerow(['link','target','accessible','tag']);w.writerows(sorted(set(map(tuple,links))))
report={'c_free':shutil.disk_usage('C:/').free,'s_free':shutil.disk_usage('S:/').free,'sizes':sizes,'links':len(set(map(tuple,links))),'errors':errors}
(out/'inventario.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))

