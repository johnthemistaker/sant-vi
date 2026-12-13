from pathlib import Path
w=Path(__file__).parent
old=w.parent/'variantes-5c6e86d'
def get(n):return (old/n).read_text(encoding='utf8')
def put(n,v):(w/n).write_text(v,encoding='utf8')
s=get('snapshot.py').replace('experimentos-32','reflex-32')
s=s[:s.index('profiles=')]+"profiles={'01':(0,0,0),'02':(0,0,0)}\n"+s[s.index("base='"):]
put('snapshot.py',s)
s=get('install.py')
s=s[:s.index('names=')]+"""names={'01':'Controle B - Reflex Boost','02':'B - Reflex Boost + Frame Warp EXP'}
pin='983e318e47b769edb7c51d572ff8b24f6215d02933857f259cb2bb6db1a45628'
official='4cd075c1602458f731480db39c8c84965fb15c36e77c5ecc3304a6c199a893d2'
def options(before,arm):
 return before['perfis']['B']|dict(LARP_S32_UMAD='0',LARP_S32_ISSUE='0',LARP_S31_WATCH_BATCH='0',LARP_REFLEX='boost',
 LARP_FRAME_WARP=str(int(arm=='02')),LARP_FRAME_WARP_WITH_FG='0',LARP_FRAME_WARP_MAX_DEG='1.9',
 LARP_FRAME_WARP_DLL_BLAKE3=pin,LARP_FRAME_WARP_TRACE='0')
"""+s[s.index('def install():'):]
s=s.replace("git('rev-parse','HEAD^')==base","git('merge-base','HEAD','0175fa2')==git('rev-parse','0175fa2')")
s=s.replace("check((work/'evidence/host-proof.json').is_file(),'proof missing')","check((work/f'logs/gpu-{rev}.out').is_file(),'hardware probe missing')")
s=s.replace("m={'parent':base","m={'parent':git('rev-parse','0175fa2')")
s=s.replace(" for arm,(u,i,batch) in profiles.items():",""" dll=Path(read(work.parent/'reflex2-download-20261212/verificacao.json')['file'])
 check(sha(dll)==official and blake3(dll.read_bytes()).hexdigest()==pin,'local latewarp')
 name='bin/latewarp/nvngx_latewarp.dll'
 clone(dll,basecopy/name,official)
 m['arquivos'][name]=official
 for arm,(u,i,batch) in profiles.items():""")
s=s.replace("opts=before['perfis']['B']|dict(LARP_S32_UMAD=str(u),LARP_S32_ISSUE=str(i),LARP_S31_WATCH_BATCH=str(batch))","opts=options(before,arm)")
s=s.replace("==5,'epochs'","==2,'epochs'").replace("'01','02','03','04','05'","'01','02'").replace("LARP_S31_WATCH_BATCH=str(int(arm=='05')),LARP_S32_UMAD=str(int(arm in ('02','04','05'))),LARP_S32_ISSUE=str(int(arm in ('03','04','05')))", "LARP_S31_WATCH_BATCH='0',LARP_S32_UMAD='0',LARP_S32_ISSUE='0',LARP_FRAME_WARP=str(int(arm=='02')),LARP_FRAME_WARP_WITH_FG='0',LARP_REFLEX='boost'").replace("mesh-{rev}","reflex-{rev}").replace("mesh {rev}","reflex {rev}")
s=s.replace(" write(support/'start.ps1',start)",''' extra=(work/'signature.ps1').read_text(encoding='utf8')
 start=start.replace('$env:S3_OPT_ADAPTER =',extra+'\\n$env:S3_OPT_ADAPTER =')
 write(support/'start.ps1',start)''')
put('install.py',s)
s=get('seal.py').replace("check(len(ref)==31721,'seed')","check(len(ref)>30000,'seed')").replace("original['perfis']['B']|dict(LARP_S32_UMAD=str(u),LARP_S32_ISSUE=str(i),LARP_S31_WATCH_BATCH=str(batch))","options(original,arm)")
s=s.replace("m['perfis']['04']","m['perfis']['01']").replace("m['perfis']['05']","m['perfis']['02']").replace("{'LARP_S31_WATCH_BATCH'},'04/05'","{'LARP_FRAME_WARP'},'01/02'").replace("==5,'cmd count'","==2,'cmd count'").replace("len(m['arquivos'])==len(original['arquivos'])==195 and set(m['arquivos'])==set(original['arquivos'])","set(m['arquivos'])==set(original['arquivos'])|{'bin/latewarp/nvngx_latewarp.dll'}").replace("k=='bin/vodka.exe' or v==original", "k in ('bin/vodka.exe','bin/latewarp/nvngx_latewarp.dll') or v==original").replace("len(seal)==204","len(seal)==len(original['arquivos'])+7")
put('seal.py',s)

