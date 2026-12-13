
#[cfg(test)]
mod s3_copy_tests {
    use super::*;
    #[test]
    fn s3_many_buffers_match_serial_uploads(){
        for seed in 0..120usize {
            let n=35+seed*3;
            let mut expect=vec![None;32*2048];
            let mut got=expect.clone();
            let rows:Vec<_>=(0..n).map(|i|{
                let buffer=(i*13+seed)%32;
                let at=if seed%2==0{(i/32)*32}else{(i*17+seed)%48};
                let len=if seed%11==0{0}else{1+(i*11)%31};
                for j in 0..len{expect[buffer*2048+at+j]=Some((i,j));}
                (buffer,at as u64,len as u64)
            }).collect();
            for s in super::copy_spans(rows.iter().copied()){
                let (buf,start,_)=rows[s.copy];
                for j in s.from..s.to {
                    assert!(got[buf*2048+j as usize].replace((s.copy,(j-start)as usize)).is_none());
                }
            }
            assert_eq!(got,expect);
        }
    }
    #[test]
    #[ignore="CPU, recorded size trace only"]
    fn s3_copy_trace(){
        let fixture=std::fs::read_to_string(std::env::var_os("SANT_S3_COPY_SIZES").unwrap()).unwrap();
        let counts:Vec<usize>=fixture.lines().map(|s|s.parse().unwrap()).collect();
        assert!(counts.len()>3000 && counts.iter().all(|&n|n<=5000));
        for pattern in 0..3 {
            let mut digest=blake3::Hasher::new();
            let mut elapsed=0u128;
            let mut per_batch=Vec::new();
            for &n in &counts {
                let lookup=|i:usize|Upload{
                    to:if pattern==0 {0}else{i%16},
                    from:i%5,
                    at:match pattern{0=>(i*32)as u64,1=>((n-i)*32)as u64,_=>((i*13)%347)as u64},
                    offset:i as u64*32,len:24,class:0};
                let t=std::time::Instant::now();
                let plan=prepare(n,lookup);
                let mut sum=0u64;
                plan.emit(lookup,|idx,d,s,l|sum=sum.rotate_left(9)^(idx as u64)^d.rotate_left(7)^s.rotate_left(17)^l);
                let ns=t.elapsed().as_nanos();
                elapsed+=ns;per_batch.push(ns);
                digest.update(&sum.to_le_bytes());
            }
            per_batch.sort_unstable();
            println!("COPY_REPLAY {} {pattern} {} {elapsed} {} {} {}",skip_disjoint(),counts.len(),per_batch[counts.len()*99/100],per_batch.last().unwrap(),digest.finalize());
        }
    }
}
