fn parse(s: &str) -> Result<i32, std::num::ParseIntError> {
    let n = s.trim().parse::<i32>()?;
    Ok(n * 2)
}

fn main() {
    match parse("21") {
        Ok(v) => println!("{}", v),
        Err(e) => println!("error: {}", e),
    }
}
