"""
HW13 範例 4：合取交換律（拆箱再重裝）

Lean:
    theorem and_comm {p q : Prop} : p ∧ q ↔ q ∧ p :=
      ⟨fun h => ⟨h.right, h.left⟩, fun h => ⟨h.right, h.left⟩⟩

Python 用 tuple 表示 p ∧ q。
"""
from typing import Tuple, TypeVar

P = TypeVar("P")
Q = TypeVar("Q")


def and_comm(h: Tuple[P, Q]) -> Tuple[Q, P]:
    """p ∧ q -> q ∧ p"""
    return (h[1], h[0])


def demo() -> None:
    h = ("p 的證明", "q 的證明")
    print("原本：", h)
    print("交換：", and_comm(h))


if __name__ == "__main__":
    demo()