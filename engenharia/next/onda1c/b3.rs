fn main() {
    for name in std::env::args().skip(1) {
        let mut h=blake3::Hasher::new();
        h.update_reader(std::fs::File::open(&name).unwrap()).unwrap();
        println!("{} {}",h.finalize().to_hex(),name);
    }
}
