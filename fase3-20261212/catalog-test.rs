
#[cfg(test)]
#[test]
#[ignore="metadata-only real index and journal, isolated directory"]
fn s3_private_catalog() {
    use super::super::{blobs,created};
    let dir=std::path::PathBuf::from(std::env::var_os("SANT_S3_FIXTURE").unwrap());
    assert!(dir.is_absolute() && dir.ends_with("offline-plan"));
    blobs::use_pipeline_cache(dir.clone());
    let list=created::list();
    let loaded=created::containers();
    let keys:Vec<_>=list.iter().map(|row|row.key()).collect();
    let plan=super::resident::plan().expect("verified catalog");
    let mut found=std::collections::BTreeSet::new();
    for (k,row) in keys.iter().zip(&list) {
        let Some(c)=plan.get(k) else {continue};
        assert!(row.shaders.iter().all(|(_,key)|loaded.contains_key(key)));
        if c.base.is_some(){found.insert((k.clone(),false));}
        if c.quad.is_some(){
            assert!(!matches!(&row.shaders[..],[("compute",_)]));
            found.insert((k.clone(),true));
        }
    }
    let count:usize=plan.values().map(|c|usize::from(c.base.is_some())+usize::from(c.quad.is_some())).sum();
    assert_eq!(list.len(),83560);
    assert_eq!(count,3926);
    assert_eq!(found.len(),count);
    let approach="b281512e131e4f4fba657bf70ab0bc49".to_owned();
    let bridge="10199eec0965590cb71d34fc058c4b13".to_owned();
    assert!(found.contains(&(approach.clone(),false)) && found.contains(&(bridge.clone(),false)));
    let j=JOURNAL.get().unwrap().as_ref().unwrap();
    assert_eq!(j.prior.len(),2);
    assert_eq!(plan[&approach].base, Some(1));
    assert_eq!(plan[&bridge].base, Some(0));
    let mut omitted=plan.clone();
    let sibling="a7267e5b7a32d851029bd4fbc52ef523";
    omitted.remove(sibling);
    let family=relatives(&list,&keys,&omitted,&std::collections::HashSet::new());
    assert!(family.keys().any(|i|keys[*i]==sibling));
    assert!(family.len()<=32);
    let mut rows=j.seen.lock().unwrap();
    rows.insert((bridge.clone(),false),Cost{wait:100000, ..Cost::default()});
    drop(rows);
    for _ in 0..2 {
        j.dirty.store(true,Release);
        checkpoint();
        assert!(!dirty());
        let read=decode(&std::fs::read_to_string(&j.path).unwrap(),&j.epoch).unwrap();
        assert_eq!(read[&(bridge.clone(),false)].sessions,2);
    }
    println!("S3_CATALOG rows={} keys={} containers={} family={} restored_priority=ok disk_roundtrip=ok",list.len(),count,loaded.len(),family.len());
}

