#include <memory>
#include <iostream>

template <typename T>
T add(T a, T b) {
    return a + b;
}

int main() {
    auto p = std::make_unique<int>(5);
    std::cout << add(*p, 10) << "\n";
    return 0;
}
