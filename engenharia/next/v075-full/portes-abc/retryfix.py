from common import *
f=g/'resource.rs'
s=lines(m/f,3716,3727).replace('    let desc = ResourceDesc1::from_desc(desc);\n','')
save(f,read(f)+'\n'+s)
f=g/'descriptor/host.rs'
sub(f,'        let backing = crate::resource::texture_at(address, &key).unwrap();','''        // A placed SRV outside texevents requires a real title object
        // registered at the same address, distinct from its host backing.
        let title = crate::resource::addressed_for_paging_test(address, &key);
        let backing = crate::resource::texture_at(address, &key).unwrap();''')
sub(f,'        assert_eq!(*host_heap.kept[0].lock().unwrap(), Some(copy.texture.clone()));\n    }','''        assert_eq!(*host_heap.kept[0].lock().unwrap(), Some(copy.texture.clone()));
        crate::resource::release_paging_test_texture(title);
    }''')
f=g/'descriptor/stage.rs'
sub(f,'    for _ in 0..2 {\n        let stamp = seq();','''    let key = 0x2f11_0000_1234_5000;
    let mut generation = named(key, address).unwrap();
    for _ in 0..2 {
        let stamp = seq();''')
sub(f,'        assert!(met_since(stamp, (address, address + 1)));\n    }','''        assert!(met_since(stamp, (address, address + 1)));
        let next = named(key, address).unwrap();
        assert_ne!(generation, next);
        generation = next;
    }
    left(address, address + 1);''')

