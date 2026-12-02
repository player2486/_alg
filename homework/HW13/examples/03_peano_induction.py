"""
HW13 範例 3：Peano 歸納法

Lean:
    theorem peano_induction {P : Nat → Prop}
        (h0 : P 0) (hs : ∀ n, P n → P (n + 1)) :
        ∀ n, P n := Nat.rec h0 hs

Python 的 nat_rec 對應 Lean 的 Nat.rec：
給定基底 h0 與遞推 hs，回傳 n ↦ P(n) 的證明。
"""
from typing import Callable, TypeVar

P = TypeVar("P")


def nat_rec(h0: P, hs: Callable[[int, P], P]) -> Callable[[int], P]:
    def proof(n: int) -> P:
        if n == 0:
            return h0
        return hs(n - 1, proof(n - 1))
    return proof


def demo() -> None:
    # P(n) := 「0 + n = n」的證明足跡
    h0 = "0 + 0 = 0"
    hs = lambda n, ih: f"0 + {n + 1} = {n + 1}（由 {ih} 推得）"
    proof = nat_rec(h0, hs)
    for n in range(6):
        print(f"P({n}): {proof(n)}")

    # 另外用實際數值檢查
    for n in range(6):
        assert 0 + n == n
    print("數值檢查：0 + n == n 對 n = 0..5 成立")


if __name__ == "__main__":
    demo()