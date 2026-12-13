"""Only unique candidate links. Keep overlaps and duplicate waiters out of the attribution."""
from pathlib import Path
import csv, json, collections
root=Path(__file__).resolve().parent
e=root/'evidence'
blobs=collections.defaultdict(list)
for kind in ['compute','graphics']:
    p=e/(kind+'-join.csv')
    if p.is_file():
        for row in csv.DictReader(p.open()):
            blobs[row['blob']].append(dict(row,stage=kind))
votes={tag:(root/'metadata'/(tag+'-seed.txt')).read_text().splitlines()[1:] for tag in ['capture','later']}
summary=[]
for js in sorted(e.glob('2026*.json')):
    trace=json.loads(js.read_text())
    detail=[]
    counts=collections.Counter()
    for r in trace['waits_detail']:
        if not r['here']:continue
        kind='compute' if r['kind']=='compute' else 'graphics'
        counts[kind+'_created']+=1
        candidates=[x for x in blobs.get(r['blob'],[]) if x['stage']==kind]
        row=dict(source_line=r['line'],kind=kind,wait_ms=r['ms'],blob_time_delta_us=r['file_dt_us'],matches=len(candidates),blob=r['blob'])
        if len(candidates)==1:
            key=candidates[0]['key']
            counts[kind+'_unique']+=1
            row.update(key=key,shader=candidates[0]['shader'])
            for tag,ordered in votes.items():
                if key in ordered:
                    counts[kind+'_'+tag]+=1
                    row[tag+'_rank']=ordered.index(key)+1
        detail.append(row)
    summary.append(dict(run=trace['log'],counts=counts,samples=detail,extreme_hitch_coverage=trace['over_100ms_coverage_us']/trace['over_100ms_total_us'],lower_period_ms=(trace['covered_ms']-trace['union_in_presents_ms'])/trace['n']))
    print(trace['log'],dict(counts))
(e/'coverage.json').write_text(json.dumps(summary,indent=2))

