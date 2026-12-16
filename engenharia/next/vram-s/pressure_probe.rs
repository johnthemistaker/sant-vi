  if block==32 && bytes().0-bytes().1>=96*MB {
   let(mut sparse,mut count,mut free)=([0u64;64],0,0);
   larp_d3d12ma_sparse(heaps,500,sparse.as_mut_ptr(),64,&mut count,&mut free);
   if count>0 && free>0 {
    let source=sparse[step as usize%count as usize];
    let mut ids=Vec::new();let mut total=0;let mut occupied=0;
    for (i,(x,b,_)) in live.iter().enumerate(){
     let(mut h,mut taken,mut size)=(0,0,0);
     larp_d3d12ma_where(heaps,x.as_raw(),&mut h,&mut taken,&mut size);
     if h==source {ids.push(i);total+=*b;occupied=taken;}
    }
    if occupied>0 && occupied==total && total<=8*MB && ids.len()<=24 {
     ids.sort_by_key(|i|std::cmp::Reverse(live[*i].1));
     let mut replacements=Vec::new();
     let before=bytes();
     for &i in &ids {
      let(mut ptr,mut size)=(std::ptr::null_mut(),0);
      if larp_d3d12ma_relocate(heaps,dev.as_raw(),live[i].0.as_raw(),D3D12_RESOURCE_STATE_COPY_DEST.0,&mut ptr,&mut size).is_err(){break;}
      assert_eq!(size,live[i].1);
      replacements.push((i,ID3D12Resource::from_raw(ptr)));
     }
     if replacements.len()==ids.len(){
      for (i,y) in replacements {live[i].0=y;}
      println!("evacuated {step} {} {total} {}",ids.len(),before.0-bytes().0);
     }else{drop(replacements);}
     assert_eq!(bytes().1,before.1);assert!(bytes().0<=before.0);
    }
   }
  }