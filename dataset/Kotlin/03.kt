sealed class Result {
    data class Success(val value: Int) : Result()
    data class Failure(val error: String) : Result()
}

fun describe(r: Result): String = when (r) {
    is Result.Success -> "ok ${r.value}"
    is Result.Failure -> "fail ${r.error}"
}
