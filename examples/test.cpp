// CodeAtlas 예제: 작은 주문 처리 프로그램과 수식 계산기
// 표준 헤더 없이 작성해서 AST가 작고 빠르게 만들어진다.

namespace math {

int abs(int v) { return v < 0 ? -v : v; }

int clamp(int v, int lo, int hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

int gcd(int a, int b) { return b == 0 ? abs(a) : gcd(b, a % b); }

int power(int base, int exp) {
    if (exp == 0) return 1;
    int half = power(base, exp / 2);
    return exp % 2 == 0 ? half * half : half * half * base;
}

int sqrtFloor(int n) {
    int lo = 0, hi = n;
    while (lo < hi) {
        int mid = (lo + hi + 1) / 2;
        if (mid <= n / (mid == 0 ? 1 : mid)) lo = mid;
        else hi = mid - 1;
    }
    return lo;
}

template <typename T>
T maxOf(T a, T b) { return a < b ? b : a; }

}  // namespace math

struct Vec2 {
    int x, y;
    Vec2(int x, int y) : x(x), y(y) {}
    Vec2 operator+(const Vec2& o) const { return Vec2(x + o.x, y + o.y); }
    int dot(const Vec2& o) const { return x * o.x + y * o.y; }
    int length() const { return math::sqrtFloor(dot(*this)); }
};

class Inventory {
public:
    bool add(int id, int price, int stock) {
        if (count == kCapacity || indexOf(id) >= 0) return false;
        ids[count] = id;
        prices[count] = math::clamp(price, 0, 100000);
        stocks[count] = stock;
        ++count;
        return true;
    }

    bool take(int id, int qty) {
        int i = indexOf(id);
        if (i < 0 || stocks[i] < qty) return false;
        stocks[i] -= qty;
        return true;
    }

    int priceOf(int id) const {
        int i = indexOf(id);
        return i < 0 ? 0 : prices[i];
    }

    int stockValue() const {
        int sum = 0;
        for (int i = 0; i < count; ++i) sum += prices[i] * stocks[i];
        return sum;
    }

private:
    int indexOf(int id) const {
        for (int i = 0; i < count; ++i)
            if (ids[i] == id) return i;
        return -1;
    }

    static constexpr int kCapacity = 8;
    int ids[kCapacity] = {};
    int prices[kCapacity] = {};
    int stocks[kCapacity] = {};
    int count = 0;
};

class Order {
public:
    explicit Order(Inventory& inventory) : inventory(inventory) {}

    bool addLine(int id, int qty) {
        if (!inventory.take(id, qty)) return false;
        subtotal += inventory.priceOf(id) * qty;
        return true;
    }

    int total(int discountPercent) const {
        int discounted = applyDiscount(subtotal, discountPercent);
        return discounted + tax(discounted);
    }

private:
    static int applyDiscount(int amount, int percent) {
        return amount - amount * math::clamp(percent, 0, 50) / 100;
    }
    static int tax(int amount) { return amount / 10; }

    Inventory& inventory;
    int subtotal = 0;
};

// 재귀 하강 수식 계산기: parseExpr → parseTerm → parseFactor → parseExpr
struct Parser {
    const char* text;
    int pos = 0;

    char peek() const { return text[pos]; }
    char next() { return text[pos++]; }
    bool isDigit(char c) const { return c >= '0' && c <= '9'; }

    int parseNumber() {
        int value = 0;
        while (isDigit(peek())) value = value * 10 + (next() - '0');
        return value;
    }

    int parseFactor() {
        if (peek() == '(') {
            next();
            int value = parseExpr();
            next();  // ')'
            return value;
        }
        if (peek() == '-') {
            next();
            return -parseFactor();
        }
        return parseNumber();
    }

    int parseTerm() {
        int value = parseFactor();
        while (peek() == '*' || peek() == '^') {
            char op = next();
            int rhs = parseFactor();
            value = op == '*' ? value * rhs : math::power(value, rhs);
        }
        return value;
    }

    int parseExpr() {
        int value = parseTerm();
        while (peek() == '+' || peek() == '-') {
            char op = next();
            int rhs = parseTerm();
            value = op == '+' ? value + rhs : value - rhs;
        }
        return value;
    }
};

int evaluate(const char* text) {
    Parser parser{text};
    return parser.parseExpr();
}

int runMathDemo() {
    Vec2 a(3, 4);
    Vec2 b(1, 2);
    int len = (a + b).length();
    return math::gcd(48, 18) + math::maxOf(len, a.length());
}

int runShopDemo() {
    Inventory inventory;
    inventory.add(1, 1200, 10);
    inventory.add(2, 800, 5);
    inventory.add(3, 15000, 1);

    Order order(inventory);
    order.addLine(1, 3);
    order.addLine(3, 1);

    auto ok = [&](int id, int qty) { return order.addLine(id, qty); };
    ok(2, 2);

    return order.total(10) + inventory.stockValue();
}

int runCalculatorDemo() {
    return evaluate("2*(3+4)-2^3") + evaluate("-(1+2)*3");
}

int main() {
    int score = runMathDemo() + runShopDemo() + runCalculatorDemo();
    return math::abs(score) % 256;
}
