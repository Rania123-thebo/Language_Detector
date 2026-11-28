package com.example

data class User(val id: Int, val name: String)

fun main() {
    val users = listOf(User(1, "Ali"), User(2, "Sara"))
    users.forEach { println(it.name) }
    val first = users.firstOrNull()?.name ?: "nobody"
    println(first)
}
