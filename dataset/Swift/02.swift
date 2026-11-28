struct Person {
    var name: String
    var age: Int

    func greet() -> String {
        return "Hi, I am \(name)"
    }
}

let p = Person(name: "Sara", age: 20)
print(p.greet())
