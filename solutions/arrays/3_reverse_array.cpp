#include <iostream>
#include <vector>

int main() {
    int n;
    std::cin >> n;
    std::vector<long long> values(n);
    for (auto& value : values) std::cin >> value;
    for (int i = n - 1; i >= 0; i--) std::cout << values[i] << (i > 0 ? " " : "\n");
}
