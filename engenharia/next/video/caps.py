import runpy,pathlib,json
P=pathlib.Path
e=runpy.run_path('gerar-capacidades.py')
e['inspect'].__globals__['LOCAL_SOURCES']=(P('C:/Users/joaop/Projetos/Sant-VI/codigo/larp'),P('S:/Sant-VI-dev/engenharia/next/src'))
commit,cap=e['inspect']((None,'b25b87edaec84346f5cc3566d2e61390d630cae5'))
print(cap['fg_limits'],cap['backends'])
print({k:cap['fields'].get(k) for k in ['resolution','frame_rate','frame_warp','ray_reconstruction','frame_generator','frame_generation','upscaler','upscaler_mode','reflex']})
assert cap['fg_limits']=={'dlss':4,'xess':2}
assert all(k in cap['backends'] for k in ['streamline','xefg','frame_warp','ray_reconstruction','xess'])
P('../caps.json').write_text(json.dumps(cap,indent=2),'utf8')
