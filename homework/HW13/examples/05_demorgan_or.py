"""
HW13 範例 5：析取的德摩根律（直覺主義可證）

Lean:
    theorem demorgan_or {p q : Prop} : ¬ (p ∨ q) ↔ ¬ p ∧ ¬ q :=
      ⟨fun h => ⟨fun hp => h (Or.inl hp), fun hq => h (Or.inr hq)⟩,
       fun h hpq => by
         cases hpq with
         | inl hp => exact h.left hp
         | inr hq => exact h.right hq⟩

Python 用 Or 物件表示 p ∨ q，用會拋出 Contradiction 的函數表示 ¬p。
"""
from typing import Callable, Generic, NoReturn, Tuple, TypeVar, Union

P = TypeVar("P")
Q = TypeVar("Q")


class Contradiction(Exception):
    """代表 False。"""


class Or(Generic[P, Q]):
    def __init__(self, value: Union[P, Q], is_left: bool):
        self.value = value
        self.is_left = is_left

    @classmethod
    def inl(cls, p: P) -> "Or[P, Q]":
        return cls(p, True)

    @classmethod
    def inr(cls, q: Q) -> "Or[P, Q]":
        return cls(q, False)


def demorgan_or_forward(
    h: Callable[[Or[P, Q]], NoReturn],
) -> Tuple[Callable[[P], NoReturn], Callable[[Q], NoReturn]]:
    """¬(p ∨ q) -> ¬p ∧ ¬q"""
    return (lambda hp: h(Or.inl(hp)), lambda hq: h(Or.inr(hq)))


def demorgan_or_backward(
    h: Tuple[Callable[[P], NoReturn], Callable[[Q], NoReturn]],
) -> Callable[[Or[P, Q]], NoReturn]:
    """¬p ∧ ¬q -> ¬(p ∨ q)"""
    def proof(hpq: Or[P, Q]) -> NoReturn:
        if hpq.is_left:
            h[0](hpq.value)
        else:
            h[1](hpq.value)
    return proof


def demo() -> None:
    def not_p(p: str) -> NoReturn:
        raise Contradiction(f"¬p：{p}")

    def not_q(q: str) -> NoReturn:
        raise Contradiction(f"¬q：{q}")

    h = (not_p, not_q)
    proof = demorgan_or_backward(h)
    for item in (Or.inl("p 的證明"), Or.inr("q 的證明")):
        try:
            proof(item)
        except Contradiction as e:
            print("得到矛盾：", e)


if __name__ == "__main__":
    demo()