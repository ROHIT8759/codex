from nytro import MutSlice, i64, requires, u8, verified


@verified(backend="c")
def clear(a: MutSlice[u8], n: i64, lo: i64, hi: i64) -> i64:
    requires(0 <= n <= 100000000)
    requires(len(a) == 4 * n)
    requires(0 <= lo <= 255)
    requires(0 <= hi <= 255)
    total: i64 = 0
    for i in range(n):
        j: i64 = 4 * i
        if j < len(a) and j + 1 < len(a) and j + 2 < len(a) and j + 3 < len(a):
            if a[j + 3] <= 8 or (a[j] <= lo and a[j + 1] >= hi and a[j + 2] <= lo):
                a[j] = 0
                a[j + 1] = 0
                a[j + 2] = 0
                a[j + 3] = 0
                total += 1
    return total
