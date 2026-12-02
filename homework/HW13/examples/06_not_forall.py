"""
HW13 範例 6：¬∀ 與 ∃¬ 的等價（需要排中律）

Lean:
    theorem not_forall {α : Sort u} {p : α → Prop} :
        ¬ (∀ x, p x) ↔ ∃ x, ¬ p x

Python 在有限域上直接計算；Lean 需要 Classical.em 才能對一般命題成立。
"""
from typing import Callable, Iterable, Optional, Tuple, TypeVar

T = TypeVar("T")


def not_forall_equiv(
    domain: Iterable[T],
    p: Callable[[T], bool],
) -> Tuple[bool, Optional[T]]:
    """回傳 (¬∀x p(x), 一個反例見證或 None)。"""
    xs = list(domain)
    all_hold = all(p(x) for x in xs)
    witness = next((x for x in xs if not p(x)), None)
    return (not all_hold, witness)


def demo() -> None:
    domain = [1, 2, 3, 4]
    p = lambda x: x % 2 == 0

    not_all, witness = not_forall_equiv(domain, p)
    print("domain =", domain)
    print("p(x) = x 是偶數")
    print("¬∀x p(x) =", not_all)
    print("∃x ¬p(x) 的見證 =", witness)
    print("兩者等價：", not_all == (witness is not None))

    domain2 = [2, 4, 6]
    not_all2, witness2 = not_forall_equiv(domain2, p)
    print("\ndomain =", domain2)
    print("¬∀x p(x) =", not_all2)
    print("∃x ¬p(x) 的見證 =", witness2)
    print("兩者等價：", not_all2 == (witness2 is not None))


if __name__ == "__main__":
    demo()