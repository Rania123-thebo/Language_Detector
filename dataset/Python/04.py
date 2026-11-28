def fib(n):
    a, b = 0, 1
    result = []
    while a < n:
        result.append(a)
        a, b = b, a + b
    return result

squares = {x: x * x for x in range(5)}
print(fib(50), squares)
