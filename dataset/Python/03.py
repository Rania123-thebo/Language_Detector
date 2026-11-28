import random

numbers = [random.randint(1, 100) for _ in range(10)]
total = 0
for n in numbers:
    if n % 2 == 0:
        total += n
print("Even total:", total)
