#include <iostream>
#include <string>

class Animal {
public:
    Animal(const std::string& name) : name_(name) {}
    virtual void speak() const {
        std::cout << name_ << " makes a sound" << std::endl;
    }
    virtual ~Animal() = default;
private:
    std::string name_;
};

int main() {
    Animal a("Cat");
    a.speak();
}
