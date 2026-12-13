#include <algorithm>
#include <iostream>

int main() {
    int n;
    long long best, x;
    std::cin >> n >> best;
    while (--n > 0 && std::cin >> x) best = std::max(best, x);
    std::cout << best << "\n";
}
