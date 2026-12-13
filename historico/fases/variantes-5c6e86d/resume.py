from pathlib import Path
p=Path('seed.py')
s=p.read_text()
s=s.replace("put(work/'snapshot.json',files)","check(read(work/'snapshot.json')=={k:list(v) for k,v in files.items()},'source changed since partial seed')").replace("put(work/'session.json',dict(","check(read(work/'session.json')['save']==save,'save changed')\n# dict(")
s=s.replace("   else:\n    check(b[:8]", """   elif k=='partida/cache/pipelines/blobs/warm-manifest-v1.bin':
    check(b[:8]==b'VICMAN01' and len(b)>=40 and (len(b)-40)%32==0,k)
    check(b[8:40].hex()=='ed9651893d0fb164372232a70f9808270dc9ca415a9220eceb0c1c154b223965','prior manifest changed')
    rows=[b[i:i+16] for i in range(40,len(b),32)]
    check(rows==sorted(set(rows)) and len(rows)==6432,'manifest records')
    print('VICMAN01',len(rows),b[8:40].hex(),'archived, rebuild private index per build and mode',flush=True)
   else:
    check(b[:8]""")
s=s.replace("if k.startswith('partida/data/')","if k.endswith('/warm-manifest-v1.bin') or k.startswith('partida/data/')").replace("check(copy(p,work/'backup'/k)==h,k)","dst=work/'backup'/k\n  check((sha(dst) if dst.exists() else copy(p,dst))==h,k)")
s=s.replace("if 's3-cost-' not in k]","if 's3-cost-' not in k and not k.endswith('/warm-manifest-v1.bin')]")
p.write_text(s)
