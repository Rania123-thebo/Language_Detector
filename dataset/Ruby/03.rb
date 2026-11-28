def fib(n)
  return n if n < 2
  fib(n - 1) + fib(n - 2)
end

10.times do |i|
  puts fib(i)
end
