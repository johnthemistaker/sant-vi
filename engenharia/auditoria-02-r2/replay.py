from pathlib import Path
import json
a=Path(__file__).resolve().parent
s=a.parent/'02-pso-r2/scripts/replay_r2.py'
exec(s.read_text(encoding='utf8').replace('EVID = W / "evidence"','EVID = a / "evidence"'))
