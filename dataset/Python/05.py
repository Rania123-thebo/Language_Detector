try:
    value = int(input("Number: "))
except ValueError:
    print("not a number")
else:
    print(value * 2)
