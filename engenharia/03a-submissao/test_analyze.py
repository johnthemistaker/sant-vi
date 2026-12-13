import tempfile,unittest,json
from pathlib import Path
from analyze import E,run
from history import root
def fixture():
    a=[]
    def emit(k,t,*args,end=None,c=0,s=0,tid=3):
        a.append(E(k,1,c,s,t,end or t,tid,*args,*([0]*(6-len(args)))))
    emit('s_session',1,1,96)
    for i in range(3):
        base=1000+10000*i;cid=10*i+1;gen=101+i;item=41+i;f=20+i
        def add(k,t,*args,**kw):
            if 'end' in kw:kw['end']+=base
            emit(k,base+t,*args,**kw)
        add('s_clock',10,0,base+10,base+10,1000000,base+10,1000000)
        add('s_phase',12,300+i,0,70+i,0,end=94,tid=2)
        add('s_begin',16,gen,777,0,300+i,tid=2)
        add('execute',20,8,1,end=25,c=cid)
        add('s_exec',21,8,88,0,0,0,0,c=cid)
        add('title_signal',27,9,40+i,end=30,c=cid+1)
        add('s_signal',28,8,88,f,99,c=cid+1)
        add(['s_immediate','s_held','s_ahead'][i],29,c=cid+1)
        if i:add('s_late',32,c=cid+1)
        add('s_publish',50 if i else 29,9,f,40+i,39+i,9080,c=cid+1,tid=5)
        if i:add('s_park',39,600+i,0,9080,40+i,end=54)
        add('s_block',35,500+i,0,999,40+i,end=59,tid=7)
        add('s_close',60,400+i,300+i,222,gen,end=63,tid=2)
        add('s_front',61,gen,400+i,1,0,1,777,tid=2)
        add('s_ready',62,gen,end=65,tid=2)
        add('s_service',64,gen,0,tid=4)
        add('thin_chunk',66,333,20,5,1,gen,1,end=76,tid=4)
        add('s_done',77,gen,333,tid=4)
        add('s_enqueue',64,200+i,300+i,70,end=95,tid=2)
        add('s_pages',65,100+i,200+i,70,end=79,tid=2)
        add('s_bytes',67,800+i,100+i,4096,end=75,tid=2)
        add('s_post',82,item,0,1,8,200+i,1,tid=2)
        add('s_range',83,item,10,256,9,48,999,tid=2)
        add('s_take',88,item,0,0,8,0,1)
        add('s_read',89,item,10,256,9,48,999)
        add('execute',100,8,1,end=130,c=cid+2)
        add('s_exec',101,8,88,item,1,77,3,c=cid+2)
        add('s_member',104,gen,0,222,777,1,1,c=cid+2)
        add('prepared',111,0,1,0,c=cid+2,s=i+1)
        add('s_native',112,808,1,109,end=115,c=cid+2,s=i+1)
        add('gpu_list',5000000,0,0,base+160,base+188,base+110,i+1,c=cid+2,s=i+1)
        add('gap',5000001,0,0,60 if i else 2,50,0,1000000,c=cid+2,s=i+1)
    emit('s_end',6000000,0)
    return sorted(a,key=lambda x:x.end)
def test_run(rows,loss=0):
    with tempfile.TemporaryDirectory(dir=root/'temp') as tmp:
        path=Path(tmp)/'input.tsv'
        with path.open('w',newline='') as f:
            print('event frame call submission start_us end_us tid a b c d e f dropped'.replace(' ','\t'),file=f)
            for x in rows:print(*x,loss,sep='\t',file=f)
        return run(path,Path(tmp)/'report.json')
class Tests(unittest.TestCase):
    def test_generation_reuse_mixed_delays_and_late_reporting(self):
        result=test_run(fixture())
        r=result['rows'][1::2]
        self.assertEqual([x['status'] for x in r],[[],[],[]])
        self.assertEqual([x['pre_us'] for x in r],[0,50,50])
        self.assertEqual([x['same_thread_park'] for x in r],[False,True,True])
        self.assertEqual([x['members'] for x in r],[[101],[102],[103]])
        self.assertEqual([x['phase_ids'] for x in r],[[70],[71],[72]])
        self.assertEqual([x['signal_route'] for x in r],[['s_immediate'],['s_held','s_late'],['s_ahead','s_late']])
        for x in r:
            self.assertEqual(x['last_front_shape'],(0,1,20,5))
            self.assertEqual(x['ready_delay_bounds'],[0,2])
            self.assertEqual((x['post_to_take'],x['take_to_exec'],x['pages_us'],x['page_bytes']),(6,12,14,4096))
            self.assertFalse(any(w[1]==7 for w in x['consumers']))
    def test_post_after_enqueue(self):
        rows=[]
        for x in fixture():
            if x.kind=='s_post':x=x._replace(e=x.e+100)
            if x.kind=='s_phase':x=x._replace(kind='s_kick')
            if x.kind=='s_enqueue':x=x._replace(end=x.start+16)
            rows.append(x)
        out=test_run(sorted(rows,key=lambda r:r.end))
        self.assertEqual(out['rows'][1]['page_link'],'same_kick')
    def test_loss(self):
        with self.assertRaises(ValueError):test_run(fixture(),1)
    def test_truncation(self):
        with self.assertRaises(ValueError):test_run(fixture()[:-1])
    def test_wrong_slot(self):
        with self.assertRaises(ValueError):test_run([x._replace(b=5) if x.kind=='s_take' else x for x in fixture()])
    def test_stale_item(self):
        with self.assertRaises(ValueError):test_run([x._replace(d=13) if x.kind=='s_read' else x for x in fixture()])
    def test_missing_gpu_anchor_is_unknown(self):
        r=test_run([x for x in fixture() if x.kind!='s_clock'])
        self.assertTrue(all(x['pre_us'] is None for x in r['rows']))
    def test_missing_member_is_unknown(self):
        r=test_run([x for x in fixture() if x.kind!='s_member'])
        self.assertIn('partial_members',r['rows'][1]['status'])
    def test_rewind_does_not_satisfy(self):
        r=test_run([x._replace(d=42) if x.kind=='s_publish' else x for x in fixture()])
        self.assertEqual(r['rows'][3]['consumers'],[])
    def test_flush(self):
        from analyze import flush_proof
        with tempfile.TemporaryDirectory(dir=root/'temp') as tmp:
            path=Path(tmp)/'runtime.log'
            path.write_text('Sant-VI timeline end lost=0 flushed=true')
            flush_proof(path)
            for value in ('','lost=1 flushed=true','lost=0 flushed=false'):
                path.write_text('Sant-VI timeline end '+value)
                with self.assertRaises(ValueError):flush_proof(path)
    def test_scheduler_unknown_and_nonoverlap(self):
        from scheduler import apply
        r=test_run(fixture())
        a=[(100,1000000,100,100),(90000,1000000,90000,90000)]
        ev=[dict(tid=3,start_qpc=1080,end_qpc=1084,state="running"),dict(tid=3,start_qpc=1084,end_qpc=1086,state="ready")]
        x=apply(r,a,ev)
        self.assertEqual(x["rows"][0]["observed_to_take"],dict(ready=2,running=2,blocked=0,unknown=2))
        with self.assertRaises(ValueError):apply(r,a,ev+ev)
        with self.assertRaises(ValueError):apply(r,a+[(700,1000000,1000,1000)],ev)
if __name__=='__main__':unittest.main(verbosity=2)
