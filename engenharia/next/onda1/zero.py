from pathlib import Path
exec((Path(__file__).parent/'ports.py').read_text('utf8').split("read('bvh.rs')")[0])
read('shadow.rs')
a=section(s,'/// A buffer of zeros of 64 KiB, made once','/// Diagnostics: asks in the first 64 KiB')
p=(v/'05231d08.patch').read_text('utf8')
new='\n'.join(l[1:]for l in p.splitlines()if l.startswith('+'))
body=section(new,'struct ZeroBuffer {','/// A buffer of zeros of 64 KiB')
test=new[new.index('    fn a_buffer_of_zeros_that_failed'):].replace('        assert_eq!(HEAP_TABLE_BYTES, 8 << 20);','')
replace(a,'''// Retry an allocation failure on a later frame (Clancy 05231d08).
'''+body+'''/// A committed 64 KiB fallback for the pre-existing null-page reads.
pub(crate) fn zeros() -> Option<u64> {
    static ZEROS: ZeroBuffer = ZeroBuffer::new();
    ZEROS.address(crate::frame::current(), || {
        zeroed_buffer(NULL_PAGE, crate::hostmem::Pool::Copies, "zeros for views at a null address")
    })
}

''')
s+='\n#[cfg(test)]\nmod next_zero_tests {\n    use super::*;\n    #[test]\n'+test.rstrip()+'\n}\n'
save()