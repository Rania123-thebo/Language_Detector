module Greeting
  def hello(name)
    "Hello, #{name}"
  end
end

class Person
  include Greeting
  attr_accessor :age

  def adult?
    @age >= 18
  end
end
