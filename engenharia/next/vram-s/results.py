from pathlib import Path
import statistics as st, json
v=Path(__file__).parent
summ=[]
for seed in [1234,1827,9543,6091,99565]:
 runs=[]
 for b in [64,32]:
  data=(v/f'multi-{seed}-{b}.log').read_text(encoding='utf-8-sig').splitlines()
  assert 'liveEnd=0' in data[-1] and 'reserved=3 ' in data[-1]
  a=[tuple(map(int,l.split()[1:])) for l in data if l.startswith('sample ')]
  assert len(a)==120
  if b==64:base=a
  else:assert [(i,x)for i,_,x in base]==[(i,x)for i,_,x in a]
  runs.append([round(t/2**20,2)for t in (st.mean(x[1]for x in a),st.median(x[2] for x in a),sorted(x[1]-x[2] for x in a)[113],max(x[1]for x in a))])
 summ.append(runs)
print(summ)
print('medians')
print([[st.median(s[b][j] for s in summ) for j in range(4)]for b in range(2)])
print('median paired gains')
print([st.median(s[0][j]-s[1][j] for s in summ) for j in range(4)])
(v/'bench.json').write_text(json.dumps(summ))