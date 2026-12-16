from pathlib import Path
import ast, json
bench=Path("S:/Sant-VI-dev/video-comparativo")
def function(file,name):
    src=ast.parse((bench/file).read_text(encoding="utf-8-sig"))
    return next(x for x in src.body if isinstance(x,ast.FunctionDef) and x.name==name)
scope={}
detect=function("gravar_facil.py","detect_running_build")
exec(compile(ast.Module(body=[detect],type_ignores=[]),"detect","exec"),scope)
builds=json.loads((bench/'builds.json').read_text(encoding='utf-8-sig'))['builds']
for name in ('SantVi.exe','santvi.EXE','vodka.exe'):
    scope['list_processes']=lambda:[(name,12345)]
    matches,_=scope['detect_running_build'](builds)
    assert len(matches)==1 and matches[0][0]['id']=='sant' and matches[0][0]['exe']==name
scope['list_processes']=lambda:[('other.exe',12345)]
assert not scope['detect_running_build'](builds)[0]
print('SantVi.exe and vodka.exe detected exclusively on the Sant path. No capture started.')
