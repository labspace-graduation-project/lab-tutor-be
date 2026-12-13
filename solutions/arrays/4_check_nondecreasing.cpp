#include <iostream>

int main() {
    int n;
    long long previous, x;
    std::cin >> n >> previous;
    bool sorted = true;
    while (--n > 0 && std::cin >> x) {
        if (x < previous) sorted = false;
        previous = x;
    }
    std::cout << (sorted ? "YES" : "NO") << "\n";
}
