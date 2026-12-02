"""
HW13 範例 2：反證法

Lean:
    theorem by_contra {p : Prop} (h : ¬ p → False) : p := by
      cases em p with
      | inl hp => exact hp
      | inr hnp => exact absurd hnp h

Python 沒有一般的排中律；下面用「可決定命題」的布林值示範資料流。
真正的 Lean 版本靠 Classical.em 公理。
"""
from typing import Callable, NoReturn


class Contradiction(Exception):
    """代表 Lean 的 False。"""


def by_contra_decidable(
    p: bool,
    h: Callable[[Callable[[], NoReturn]], NoReturn],
) -> bool:
    """p=True 代表 p 成立；p=False 代表 ¬p 成立。"""
    if p:
        return True

    def not_p() -> NoReturn:
        raise Contradiction("p 與 ¬p 同時成立")

    h(not_p)
    raise AssertionError("h 應該要由 ¬p 推出矛盾")


def demo() -> None:
    def h(not_p: Callable[[], NoReturn]) -> NoReturn:
        # 已知 ¬p；直接把「¬p 的證明」套用到矛盾上。
        not_p()

    print("p=True  ->", by_contra_decidable(True, h))
    try:
        by_contra_decidable(False, h)
    except Contradiction as e:
        print("p=False -> 得到矛盾：", e)


if __name__ == "__main__":
    demo()