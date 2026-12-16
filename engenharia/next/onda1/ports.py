from pathlib import Path
import subprocess as sp
v=Path(__file__).resolve().parent
repo=v.parent/'src'
root=repo/'crates/larp-gpu/src'
vo=v/'ref-vodka/crates/larp-gpu/src'
sh=v/'ref-shadder/crates/larp-gpu/src'
cl=v/'ref-clancy/crates/clancy-gpu/src'
def read(name):
 global f,s,u,eol
 f=root/name
 eol='\r\n' if b'\r\n' in f.read_bytes() else '\n'
 s=f.read_text('utf8')
 u=(vo/name).read_text('utf8')
def replace(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
def section(t,start,end):
 i=t.index(start)
 return t[i:t.index(end,i+len(start))]
def apply(a,b):replace(section(s,a,b),section(u,a,b))
def save():
 f.write_bytes(s.replace('\n',eol).encode())
 print(f.name)
read('bvh.rs')
apply('pub(crate) fn packed_indices(ib: u64)','/// The address a view of a ray-tracing structure')
assert 'mod tests {' not in s
s+='\n'+u[u.index('#[cfg(test)]\nmod tests {\n    use super::packed_indices_len;'):]
save()
read('host.rs')
new=section(u,'/// Initial slab size for '+chr(96)+'HostList::card_constants','/// A shared 64 KiB zero-filled upload buffer')
replace('const SPARE_MOST: u64 = 128 << 20;', '''const SPARE_MOST: u64 = 64 << 20;

// Adapted from Vodka 60e4ffd2 / 8ae22b02. Only existing card reads
// participate. Promoted bindings and root layouts remain unchanged.
'''+new.rstrip())
replace(section(s,'    /// A device-local buffer constant buffer views of the list','    /// What those copies read:'),'''    /// Active until the recording has retired. An idle, cleared list
    /// never holds on to a private constant slab.
    card_constants: Mutex<CardConstants>,
''')
replace('impl Drop for HostList {\n    fn drop(&mut self) {\n        self.finish_pending_close();','''impl Drop for HostList {
    fn drop(&mut self) {
        self.finish_pending_close();
        return_card_constants(&self.card_constants);''')
replace(section(s,'        if dirty & DIRTY_CARD_CONSTANTS != 0','        if dirty & DIRTY_NOTES'),'''        if dirty & DIRTY_CARD_CONSTANTS != 0 {
            // clear() is reached after the recording's last submission.
            return_card_constants(&self.card_constants);
        }
''')
begin='    pub(crate) fn card_constants_at('
body=section(u,begin,'    /// Copies '+chr(96)+'copy_len')
body=body.replace('        // Only the private Pool::Bind slab is written, never a depth twin.\n        self.note_gpu_commands(|| true);','        self.note_gpu_work();')
# Retain the wider title-order guarantee on the Next path even when the
# producer used an alias. Still batch transition and UAV into a single call.
body=body.replace('|| uav_barrier_for(&shadow.buffer),','''|| D3D12_RESOURCE_BARRIER {
                    Type: D3D12_RESOURCE_BARRIER_TYPE_UAV,
                    ..Default::default()
                },''')
replace(section(s,begin,'    /// ['+chr(96)+'copy_late'),body)
def fn_test(n):
 i=u.index('    fn '+n+'()')
 return '    #[test]\n'+u[i:u.index('\n    }',i)+6]+'\n'
s+='\n#[cfg(test)]\nmod next_bind_tests {\n    use super::*;\n'+fn_test('card_constants_pool_caps_spare_vram_and_releases_on_reset')+fn_test('padded_reread_orders_an_intervening_gpu_write_even_on_the_same_slab')+'}\n'
save()
read('list/thin.rs')
replace('let (chunk, wake_done) = {','let (chunk, wake_done, need_back) = {')
replace('(next_chunk.unwrap(), wake)','(next_chunk.unwrap(), wake, false)')
replace(section(s,'                    if inner.back == 0 {','            // (A global table is read under'),'''                    back = inner.back as This;
                    (chunk, false, inner.back == 0)
                }
            };
            if wake_done {
                self.moved.notify_all();
            }
            // Single runner owns this scheduled recording until the chunk
            // completes. Keep BACKS and driver calls out of the producer lock.
            if need_back {
                let b = back_list(self.kind) as usize;
                held(&self.inner).back = b;
                self.back_ptr.store(b, Release);
                back = b as This;
            }
''')
replace('const BACKS_MOST: usize = 256;','const BACKS_MOST: usize = 48;')
save()
read('pipeline/manifest.rs')
replace('    let parent = if vram {','''    let parent = if vram && option_env!("SANT_WAVE1_BASE") == Some("bff2f56059ff8acf1b2131ad4d9c686aecc11186") {
        // No shader, root, sampler or pipeline descriptor changes. Only
        // accept the exact bff2f560 executable after all checks above.
        prior.exe = *blake3::Hash::from_hex("10405336c61e06578c602040db3b4282d9c10df0d582b622dab8729ef1d08642").ok()?.as_bytes();
        prior.identity()
    } else if vram {''')
save()