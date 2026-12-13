fn main(){let mut h=blake3::Hasher::new();std::io::copy(&mut std::io::stdin().lock(),&mut h).unwrap();println!("{}",h.finalize());}
