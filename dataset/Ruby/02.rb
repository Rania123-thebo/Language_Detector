require 'json'

numbers = [1, 2, 3, 4, 5]
evens = numbers.select { |n| n.even? }
puts evens.inspect

numbers.each do |n|
  puts n * 2 unless n == 3
end
