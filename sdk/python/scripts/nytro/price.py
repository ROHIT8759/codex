from nytro import Slice, all_in, i64, requires, verified


@verified(backend="c")
def price(x: Slice[i64], y: Slice[i64], z: Slice[i64], a: i64, b: i64, c: i64) -> i64:
    requires(len(x) <= 1000000)
    requires(len(x) == len(y))
    requires(len(x) == len(z))
    requires(all_in(x, 0, 10000000))
    requires(all_in(y, 0, 10000000))
    requires(all_in(z, 0, 10000000))
    requires(0 <= a <= 1000)
    requires(0 <= b <= 1000)
    requires(0 <= c <= 1000)
    total: i64 = 0
    for i in range(len(x)):
        total += x[i] * a + y[i] * b + z[i] * c
    return total
