class Animal
  attr_reader :name

  def initialize(name)
    @name = name
  end

  def speak
    puts "#{@name} makes a sound"
  end
end

class Dog < Animal
  def speak
    puts "#{name} says woof"
  end
end

Dog.new("Rex").speak
