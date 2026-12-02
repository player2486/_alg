/-
  HW13：Lean / minilib 風格範例
  --------------------------------
  這個檔案放的是可閱讀、可檢查的 Lean 4 核心範例。
  目的：示範「命題即型別、證明即項」，以及為什麼 Lean 接受就算證明完畢。

  若要檢查，可在有 Lean 4 的環境執行：
    lean Examples.lean
-/

namespace HW13

/-! ## 1. 命題邏輯：term proof -/

theorem imp_trans {p q r : Prop} (h1 : p → q) (h2 : q → r) : p → r :=
  fun hp => h2 (h1 hp)

theorem and_comm {p q : Prop} : p ∧ q ↔ q ∧ p :=
  ⟨fun h => ⟨h.right, h.left⟩, fun h => ⟨h.right, h.left⟩⟩

theorem or_comm {p q : Prop} : p ∨ q ↔ q ∨ p :=
  ⟨fun h => h.elim Or.inr Or.inl, fun h => h.elim Or.inr Or.inl⟩

theorem demorgan_or {p q : Prop} : ¬ (p ∨ q) ↔ ¬ p ∧ ¬ q :=
  ⟨fun h => ⟨fun hp => h (Or.inl hp), fun hq => h (Or.inr hq)⟩,
   fun h hpq => by
     cases hpq with
     | inl hp => exact h.left hp
     | inr hq => exact h.right hq⟩

/-! ## 2. 經典邏輯：需要 Classical.em -/

open Classical

theorem by_contra {p : Prop} (h : ¬ p → False) : p := by
  cases em p with
  | inl hp => exact hp
  | inr hnp => exact absurd hnp h

theorem dne {p : Prop} (h : ¬ ¬ p) : p := by
  refine by_contra fun hn => h ?_
  exact fun hp => hn hp

theorem not_forall {α : Sort u} {p : α → Prop} :
    ¬ (∀ x, p x) ↔ ∃ x, ¬ p x := by
  constructor
  · intro h
    cases em (∃ x, ¬ p x) with
    | inl hex => exact hex
    | inr hnex =>
      exact absurd (fun x => by
        refine by_contra fun hnp => hnex ⟨x, hnp⟩) h
  · intro ⟨x, hnp⟩ hall
    exact hnp (hall x)

/-! ## 3. 自然數與歸納法 -/

theorem zero_add (n : Nat) : 0 + n = n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    simp [Nat.add_succ, ih]

theorem add_zero_right (n : Nat) : n + 0 = n := by
  rfl

theorem succ_add (n m : Nat) : (Nat.succ n) + m = Nat.succ (n + m) := by
  induction m with
  | zero => rfl
  | succ m ih =>
    simp [Nat.add_succ, ih]

/-! ## 4. 公理檢查 -/

-- 直覺主義可證的定理：不應依賴 Classical.choice / Classical.em
#print axioms imp_trans
#print axioms and_comm
#print axioms or_comm
#print axioms demorgan_or
#print axioms zero_add

-- 經典邏輯定理：會看到 Classical.choice / Quot.sound / propext 等依賴
#print axioms by_contra
#print axioms dne
#print axioms not_forall

end HW13