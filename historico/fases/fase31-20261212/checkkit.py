from pathlib import Path
p=Path('Validar/suporte/verify.py')
s=p.read_text().replace(' chain(base)\n',' chain(base)\n guard()\n',1).replace('  from route import Route\n  import percurso','  from route import Route\n  from sensors import Monitor\n  import percurso')
s=s.replace(" check(not mon.failed", """ check(read(logs/'gpu.json')['period_ms']==250 and read(logs/'gpu.json')['driver']=='621.40','GPU or driver changed')
 check(not mon.failed""")
s=s.replace(" check(not report['discontinuities']", """ check(report['frames']==report['route_metrics']['frames'] and not any('device removed' in line.lower() or 'panicked at' in line for line in game),'host fault')
 check(not report['discontinuities']""")
p.write_text(s)
