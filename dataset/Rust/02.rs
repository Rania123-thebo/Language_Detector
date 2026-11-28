use std::collections::HashMap;

fn main() {
    let mut scores: HashMap<String, i32> = HashMap::new();
    scores.insert(String::from("a"), 10);
    for (k, v) in &scores {
        println!("{}: {}", k, v);
    }
}
