#include <map>
#include <string>
#include <iostream>

int main() {
    std::map<std::string, int> ages;
    ages["Sara"] = 21;
    ages["Omar"] = 25;
    for (const auto& kv : ages) {
        std::cout << kv.first << ": " << kv.second << '\n';
    }
    return 0;
}
