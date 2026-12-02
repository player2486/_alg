"""
HW13 範例 7：用歸納法證明 0 + n = n

Lean:
    theorem zero_add (n : Nat) : 0 + n = n := by
      induction n with
      | zero => rfl
      | succ n ih =>
        simp [Nat.add_succ, ih]

Python 用遞迴函數產生歸納證明的足跡，並用 assert 檢查數值。
"""


def zero_add_proof(n: int) -> str:
    if n == 0:
        return "base: 0 + 0 = 0"
    return f"step: 0 + {n} = {n}（由 {zero_add_proof(n - 1)} 推得）"


def demo() -> None:
    for n in range(6):
        print(zero_add_proof(n))
        assert 0 + n == n
    print("數值檢查通過：0 + n == n 對 n = 0..5 成立")


if __name__ == "__main__":
    demo()