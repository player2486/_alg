"""
HW13 範例 1：蘊含的傳遞 = 函數組合

Lean:
    theorem imp_trans {p q r : Prop} (h1 : p → q) (h2 : q → r) : p → r :=
      fun hp => h2 (h1 hp)

Python 不是形式證明系統；這個檔案用函數示意同樣的資料流：
hp : P  ->  h1 hp : Q  ->  h2 (h1 hp) : R
"""
from typing import Callable, TypeVar

P = TypeVar("P")
Q = TypeVar("Q")
R = TypeVar("R")


def imp_trans(h1: Callable[[P], Q], h2: Callable[[Q], R]) -> Callable[[P], R]:
    """(P -> Q) -> (Q -> R) -> (P -> R)"""
    return lambda hp: h2(h1(hp))


def demo() -> None:
    add_one: Callable[[int], int] = lambda x: x + 1
    double: Callable[[int], int] = lambda x: x * 2
    h = imp_trans(add_one, double)
    print("h(3) =", h(3), "（預期 8）")


if __name__ == "__main__":
    demo()