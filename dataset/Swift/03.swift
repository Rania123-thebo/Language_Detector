func divide(_ a: Int, by b: Int) throws -> Int {
    guard b != 0 else {
        throw MathError.divideByZero
    }
    return a / b
}

if let result = try? divide(10, by: 2) {
    print(result)
}
