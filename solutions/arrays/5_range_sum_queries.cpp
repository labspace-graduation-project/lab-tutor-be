#include <iostream>
#include <vector>

int main() {
    int n;
    std::cin >> n;
    std::vector<long long> prefix(n + 1, 0);
    for (int i = 0; i < n; i++) {
        long long value;
        std::cin >> value;
        prefix[i + 1] = prefix[i] + value;
    }
    int q, l, r;
    std::cin >> q;
    while (q-- > 0 && std::cin >> l >> r) std::cout << prefix[r + 1] - prefix[l] << "\n";
}
