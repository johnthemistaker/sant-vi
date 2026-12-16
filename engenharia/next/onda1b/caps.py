import runpy,pathlib,json
P=pathlib.Path
e=runpy.run_path('gerar-capacidades.py')
e['inspect'].__globals__['LOCAL_SOURCES']=(P('C:/Users/joaop/Projetos/Sant-VI/codigo/larp'),P('S:/Sant-VI-dev/engenharia/next/src'))
commit,cap=e['inspect']((None,'04982b546388b15bc5ca16c11e41bfb490541210'))
print(cap['fg_limits'],cap['backends'])
print({k:cap['fields'].get(k) for k in ['resolution','frame_rate','frame_warp','ray_reconstruction','frame_generator','frame_generation','upscaler','upscaler_mode','reflex']})
assert 'frame_warp_xefg' in cap['backends'];assert cap['fg_limits']=={'dlss':4,'xess':2}
assert all(k in cap['backends'] for k in ['streamline','xefg','frame_warp','ray_reconstruction','xess'])
P(__file__).with_name('caps.json').write_text(json.dumps(cap,indent=2),'utf8')



