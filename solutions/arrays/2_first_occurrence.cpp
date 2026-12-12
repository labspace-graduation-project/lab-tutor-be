#include <iostream>
#include <vector>

int main() {
    int n;
    std::cin >> n;
    std::vector<long long> values(n);
    for (auto& value : values) std::cin >> value;
    long long target;
    std::cin >> target;
    int found = -1;
    for (int i = 0; i < n && found == -1; i++) {
        if (values[i] == target) found = i;
    }
    std::cout << found << "\n";
}
