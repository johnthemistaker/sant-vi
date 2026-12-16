fn main(){for path in std::env::args().skip(1){println!("{}",blake3::hash(&std::fs::read(path).unwrap()));}}
