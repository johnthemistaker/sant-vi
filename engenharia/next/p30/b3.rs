fn main() {
    let exe = std::fs::read(std::env::args().nth(1).unwrap()).unwrap();
    println!("{}", blake3::hash(&exe));
}
