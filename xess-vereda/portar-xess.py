from pathlib import Path
import subprocess, re
root=Path('S:/Sant-VI-dev/xess-vereda')
vodka='S:/Sant-VI-dev/vodka-20261210/vo052-src'
sr_files=['apps/larp/src/run.rs','crates/larp-gpu/src/dlss.rs','crates/larp-gpu/src/xess.rs']
def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args])
def patch(repo,label,patch):
    r=subprocess.run(['git','-C',str(repo),'apply','--reject','--whitespace=nowarn','-'], input=patch, stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (root/f'{repo.name}-{label}.log').write_bytes(r.stdout)
    print(repo.name,label,r.returncode)
for name in ('clancy-175','clancy-171','ciclo1','fg-nativo','vodka-0415'):
    tree=root/name
    if name=='fg-nativo':
        patch(tree,'fg',Path('C:/ReC-relatorios/_work/anr-tres-20261209/ciclo1-xefg.patch').read_bytes())
    if name=='vodka-0415':
        patch(tree,'fg',git(vodka,'diff','b199bad^','b199bad','--','crates/larp-gpu/src/dlssfg.rs','crates/larp-gpu/src/host.rs','crates/larp-gpu/src/xefg.rs'))
    sr=git(vodka,'diff','b199bad^','b199bad','--',*sr_files)
    clancy=name.startswith('clancy')
    family='clancy' if clancy else 'larp'
    if clancy:
        sr=sr.replace(b'apps/larp/',b'apps/clancy/').replace(b'larp-',b'clancy-').replace(b'larp_',b'clancy_').replace(b'LARP_',b'CLANCY_')
    patch(tree,'sr',sr)
    for rel,body in [(f'crates/{family}-gpu/src/lib.rs','pub mod xess;\n'),(f'crates/{family}-hle/src/lib.rs',f'pub use {family}_gpu::xess;\n')]:
        p=tree/rel
        with p.open('a',encoding='utf-8') as out:
            out.write('\n'+body)
    p=tree/f'crates/{family}-game/src/settings.rs'
    t=p.read_text(encoding='utf-8')
    i=t.index('        key: "upscaler",')
    j=t.index('        when:',i)
    mode=4 if 'c("dittosr"' in t[i:j] else 3
    opt=re.sub(r'(choices:\s*&\[[^\n]*)(\],)',lambda m: f'{m[1]}, c("xess", {mode}.0){m[2]}',t[i:j])
    assert 'c("xess"' in opt
    p.write_text(t[:i]+opt+t[j:],encoding='utf-8',newline='\n')
    if name=='vodka-0415':
        p=tree/'crates/larp-gpu/src/lib.rs'
        with p.open('a',encoding='utf-8') as out: out.write('pub mod xefg;\n')
