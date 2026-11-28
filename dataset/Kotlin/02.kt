class Counter {
    private var count = 0

    fun increment(): Int {
        count++
        return count
    }
}

fun main() {
    val c = Counter()
    repeat(3) { c.increment() }
    println("Count: ${c.increment()}")
}
