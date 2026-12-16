from common import *
f=g/'resource.rs'
s=lines(m/f,3700,3715)+lines(m/f,3729,3733)
save(f,read(f).rstrip()+'\n\n'+s)
f=g/'descriptor/host.rs'
s=lines(m/f,6865,7013)
s=s.replace('HeapDesc::views(8)','HeapDesc { kind: 0, count: 8, flags: 1, nodes: 0 }').replace('host_heap.made[','host_heap.made_ready[').replace('        let title = crate::resource::addressed_for_paging_test(address, &key);\n','').replace('        crate::resource::release_paging_test_texture(title);\n','').replace('View::placed(false, key, words)','View::Placed(false, key, words)').replace('host_heap.kept_by(0)','*host_heap.kept[0].lock().unwrap()').replace('            .env("LARP_V2_DESC_FAST", "0")\n','')
s=s.replace('assert!(!host_heap.keeps(0));','assert_ne!(*host_heap.kept[0].lock().unwrap(), Some(copy.texture.clone()));')
s=s.replace('assert!(!host_heap.keeps(1));','assert_ne!(*host_heap.kept[1].lock().unwrap(), Some(delayed_copy.texture.clone()));')
s=s.replace('        assert!(output.status.success(),','        assert!(String::from_utf8_lossy(&output.stdout).contains("1 passed") && output.status.success(),')
save(f,read(f).rstrip()+'\n\n'+s+'}\n')

