exec(open('repair1.py',encoding='utf8').read().split("load('shadow')")[0])
import subprocess
for n in subprocess.check_output(['git','-C','src','diff','--name-only']).decode().splitlines():
 p=Path('src')/n
 p.write_bytes(p.read_text().encode('cp1252').replace(b'\n',b'\r\n'))
load('timeline')
x('    let end = micros();\n    let msg = Message::Row(','''    emit_interval(tx, kind, x, at, micros(), args)
}
pub(crate) fn phase(kind: &'static str, at: u64, end: u64, q: usize, len: usize) {
    let Some(Some(tx)) = WRITER.get() else { return };
    emit_interval(tx, kind, context(), at, end, [q as u64, len as u64, 0, 0, 0, 0])
}
fn emit_interval(tx: &mpsc::SyncSender<Message>, kind: &'static str, x: Context, at: u64, end: u64, args: Fields) {
    let msg = Message::Row(''')
save()
load('host')
phases=['plan','dependencies','sweep','slots','order']
for i,name in enumerate(phases):
 old=f'let phase=crate::timeline::span("submit_{name}",queue as u64,runs.len() as u64);'
 if i:old='drop(phase);\n        '+old
 x(old,f'let step{i} = crate::timeline::now();')
before='        if crate::timeline::on(){\n            for (i,l) in runs.iter().enumerate()'
x(before,'''        let phase=crate::timeline::span("submit_order",queue as u64,runs.len() as u64);
        if crate::timeline::on(){
'''+''.join(f'            crate::timeline::phase("submit_{name}",step{i},step{i+1},queue,runs.len());\n' for i,name in enumerate(phases[:-1]))+'''            for (i,l) in runs.iter().enumerate()''')
x('        for (i, group) in groups.iter().enumerate() {\n            let _zone = larp_tracy::zone!("synchronous', '''        drop(phase);
        for (i, group) in groups.iter().enumerate() {
            let send = crate::timeline::span("sync_issue",queue as u64,group.len() as u64);
            let _zone = larp_tracy::zone!("synchronous''')
x('                match waited {\n                    Ok(()) => {\n                        working(false);','''                drop(send);
                match waited {
                    Ok(()) => {
                        let _sync = crate::timeline::span("sync_wait",queue as u64,group.len() as u64);
                        working(false);''')
x('        cut_executed.fire();\n        crate::cardzones::layers_unread();','        let _sync_tail = crate::timeline::span("sync_tail",queue as u64,runs.len() as u64);\n        cut_executed.fire();\n        crate::cardzones::layers_unread();')
save()
load('queue')
x('Vec<usize>, [u64; 2]),','Vec<usize>, [u64; 2], crate::timeline::Context),')
x('Held::Run(taken, order, [0; 2])','Held::Run(taken, order, [0; 2], crate::timeline::context())',20)
x('Held::Run(_, _, behind)','Held::Run(_, _, behind, _)')
x('Held::Run(_, order, _)','Held::Run(_, order, _, _)')
x('Held::Run(lists, order, after) => {','Held::Run(lists, order, after, context) => {\n                        let _origin = crate::timeline::install(context);')
x('struct Ahead {','struct Ahead {\n    origin: crate::timeline::Context,')
x('        Ahead {\n            queue:', '        Ahead {\n            origin: crate::timeline::context(),\n            queue:')
x('        let this = self.queue as This;', '        let _origin = crate::timeline::install(self.origin);\n        let this = self.queue as This;')
save()
