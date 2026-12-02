# HW13：用 AI 和 minilib 學習 Lean 數學證明

## 1. 作業目標

使用 AI 輔助閱讀與整理，搭配 `ccc-lean/lean-minilib` 與相關 Lean 教材，理解 Lean 中「數學證明」是如何被表達與檢查的，並回答：

- 我看懂 Lean 證明什麼？
- 為什麼那樣就算證明完畢？

## 2. 學習材料

- minilib repo：<https://github.com/ccc-lean/lean-minilib/>
- minilib Logic 教材：<https://ccc-lean.github.io/lean-minilib-books/book/html/Logic.html>
- Lean 安裝文件：<https://lean-lang.org/install/manual/>
- cccbook《用 Lean 學 AI 數學證明》：<https://cccbook.github.io/cccbook2026/%E9%9B%BB%E8%85%A6/%E6%95%B8%E5%AD%B8/%E7%94%A8Lean%E5%AD%B8AI%E6%95%B8%E5%AD%B8%E8%AD%89%E6%98%8E/>
- cccbook《用 Lean 學數學》：<https://cccbook.github.io/cccbook2026/%E9%9B%BB%E8%85%A6/%E6%95%B8%E5%AD%B8/%E7%94%A8Lean%E5%AD%B8%E6%95%B8%E5%AD%B8/>

## 3. 我看懂 Lean 證明什麼？

### 3.1 命題即型別、證明即項（Curry–Howard）

Lean 的核心觀念是：**命題是型別，證明是該型別的項（term）**。

- 一個命題 `P : Prop` 可以被看成一種型別。
- 要證明 `P`，就是要構造出一個 `h : P`。
- 蘊含 `P → Q` 在 Lean 中就是函數型別：給你 `P` 的證明，就能產出 `Q` 的證明。
- 否定 `¬P` 在 Lean core 中定義為 `P → False`：給你 `P` 的證明，就能推出矛盾。

這代表 Lean 證明不是「用自然語言說服人」，而是「寫出一個能被型別系統檢查的物件」。

### 3.2 證明可以寫成 term，也可以用 tactic 組裝

從 minilib 的 `Logic.lean` 可以看到兩種常見風格：

- **term proof**：直接寫函數與結構，例如 `fun hp => ...`、`⟨h.left, h.right⟩`。
- **tactic proof**：用 `by` 進入 tactic 模式，透過 `cases`、`exact`、`refine` 等指令逐步組出證明。

兩者本質相同：tactic 最後仍是產生一個 proof term。差別在於寫法，一個像直接寫程式，一個像互動式地把證明拼起來。

### 3.3 minilib 讓公理與依賴變得透明

minilib 的設計重點是「小而可審計」：

- 不依賴 Mathlib，只用 Lean core。
- 整個函式庫公理透明：核心公理只有 4 條（排中律 `em`、實數 `Real`、有序域結構、Dedekind 完備性），再加上代數/機率等類別欄位。
- 對定理、定義、實例做公理稽核；出現 `sorry` 或非預期公理就視為失敗。

這讓我看懂一件事：Lean 證明不只看「有沒有證出來」，也看「這個證明依賴了哪些公理」。

## 4. minilib 證明例子拆解

> 另附 Python 版範例，放在 [`examples/`](./examples/)：
> `01_imp_trans.py`、`02_by_contra.py`、`03_peano_induction.py`、
> `04_and_comm.py`、`05_demorgan_or.py`、`06_not_forall.py`、`07_zero_add.py`。
> 這些檔案用函數與型別註解示意 Lean 的資料流，可直接用 `python 01_imp_trans.py` 執行。
> 注意：Python 版是教學示意，不是形式證明；真正的檢查仍以 Lean kernel 為準，Lean 原始碼放在各檔的 docstring 中。

### 例 1：`imp_trans` —— 蘊含的傳遞就是函數組合

```lean
theorem imp_trans {p q r : Prop} (h1 : p → q) (h2 : q → r) : p → r :=
  fun hp => h2 (h1 hp)
```

看懂的地方：

- `h1 : p → q` 是「從 p 推到 q 的方法」。
- `h2 : q → r` 是「從 q 推到 r 的方法」。
- `hp : p` 是輸入的 p 證明。
- `h1 hp` 得到 `q`，再餵給 `h2` 得到 `r`。

為什麼算證明完畢：這個 `fun hp => h2 (h1 hp)` 的型別剛好就是 `p → r`，Lean kernel 檢查通過，表示從前提到結論的轉換是合法的。

### 例 2：`by_contra` —— 反證法把「否定導致矛盾」變成證明

```lean
theorem by_contra {p : Prop} (h : ¬ p → False) : p := by
  cases em p with
  | inl hp => exact hp
  | inr hnp => exact absurd hnp h
```

看懂的地方：

- `em p` 是排中律：`p ∨ ¬p`，這是 minilib Logic 層的唯一公理。
- `inl hp` 分支：已經有 `hp : p`，直接完成。
- `inr hnp` 分支：有 `hnp : ¬p`，但假設 `h : ¬p → False` 表示「假設 ¬p 會矛盾」，因此用 `absurd hnp h` 由矛盾推出目標 `p`。

為什麼算證明完畢：兩個分支都把目標 `p` 補上，且 `cases em p` 涵蓋了所有情況；Lean 接受這個 term，代表反證法在此邏輯系統下被完整形式化。

### 例 3：`peano_induction` —— 歸納法來自 Nat 的結構遞迴

```lean
theorem peano_induction {P : Nat → Prop}
    (h0 : P 0)
    (hs : ∀ n, P n → P (n + 1)) :
    ∀ n, P n := Nat.rec h0 hs
```

看懂的地方：

- `P : Nat → Prop` 是「對每個自然數都可能成立的命題族」。
- `h0` 是基底：`P 0` 成立。
- `hs` 是歸納步驟：若 `P n` 成立，則 `P (n+1)` 成立。
- `Nat.rec` 是 Lean core 對 `Nat` 提供的遞迴/歸納原理，不是 minilib 額外偷加的公理。

為什麼算證明完畢：`Nat.rec` 的型別正好能吃下基底與遞推，產出 `∀ n, P n`。型別檢查通過，就代表歸納論證已被形式系統接受。

### 例 4：`and_comm` —— 合取交換就是拆箱再重裝

```lean
theorem and_comm {p q : Prop} : p ∧ q ↔ q ∧ p :=
  ⟨fun h => ⟨h.right, h.left⟩, fun h => ⟨h.right, h.left⟩⟩
```

看懂的地方：

- `p ∧ q` 在 Lean 中是結構 `And p q`，可用 `.left`、`.right` 取出兩個證明。
- `↔`（Iff）需要兩個方向：左到右、右到左。
- 正向拿到 `h : p ∧ q`，就用 `h.right : q`、`h.left : p` 組出 `q ∧ p`；反向對稱。

為什麼算證明完畢：兩個方向都產出了正確型別的 term，`⟨..., ...⟩` 同時滿足 `Iff` 的兩個欄位，kernel 可直接檢查。

### 例 5：`demorgan_or` —— 析取的德摩根律（直覺主義可證）

```lean
theorem demorgan_or {p q : Prop} : ¬ (p ∨ q) ↔ ¬ p ∧ ¬ q :=
  ⟨fun h => ⟨fun hp => h (Or.inl hp), fun hq => h (Or.inr hq)⟩,
   fun h hpq => by
     cases hpq with
     | inl hp => exact h.left hp
     | inr hq => exact h.right hq⟩
```

看懂的地方：

- 正向：已知 `h : ¬(p ∨ q)`，要造 `¬p` 只要假設 `hp : p`，把 `Or.inl hp` 餵給 `h` 就得到 `False`；`¬q` 同理。
- 反向：已知 `h : ¬p ∧ ¬q`，對 `hpq : p ∨ q` 做 `cases`。若是 `p` 就用 `h.left hp`，若是 `q` 就用 `h.right hq`，都得到矛盾。

為什麼算證明完畢：這條定理不需要排中律 `em`，純靠型別結構與分支處理就能構造出目標。Lean 檢查通過，代表直覺主義邏輯也接受它。

### 例 6：`not_forall` —— 「不是所有人都成立」等於「存在反例」

```lean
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
```

看懂的地方：

- 正向需要 `em`：不能憑直覺直接從 `¬∀` 抓出反例，必須先對 `∃ x, ¬ p x` 做排中律。
- 若 `hnex : ¬ ∃ x, ¬ p x`，反而可推出 `∀ x, p x`（對每個 `x`，若 `¬ p x` 就能造出存在反例矛盾），再與 `h` 衝突。
- 反向很直接：拿到見證者 `x` 與 `hnp : ¬ p x`，再從 `hall : ∀ x, p x` 取得 `p x`，就矛盾。

為什麼算證明完畢：Lean 檢查每個分支的型別；`#print axioms` 會顯示它依賴 `em`（經典邏輯）。這也說明「證明完畢」同時包含「依賴哪些公理」。

### 例 7：`zero_add` —— 用歸納法證明 `0 + n = n`

```lean
theorem zero_add (n : Nat) : 0 + n = n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    simp [Nat.add_succ, ih]
```

看懂的地方：

- `induction n` 把目標拆成兩個子目標：`n = 0` 的基底、`n = succ n` 的遞推。
- 基底 `0 + 0 = 0` 可由 `rfl`（定義相等/反射）完成。
- 遞推時有歸納假設 `ih : 0 + n = n`，目標是 `0 + (n+1) = n+1`；`Nat.add_succ` 與 `ih` 改寫後即可完成。

為什麼算證明完畢：歸納法的兩個 case 都被填滿，沒有 `sorry`；Lean kernel 接受最後產生的 term，代表這個等式證明成立。

## 5. 為什麼那樣就算證明完畢？

我目前的理解是：在 Lean 裡，「證明完畢」不是感覺合理，而是滿足下列機器可檢查條件。

1. **有完整的 proof term**  
   定理宣告的型別（命題）被一個完整項填滿，沒有缺口。

2. **通過 Lean kernel 型別檢查**  
   Lean 核心只檢查這個 term 是否真的屬於該命題型別。只要型別正確，就代表每一步推導都符合規則。

3. **沒有 `sorry`**  
   `sorry` 可以暫時讓未完成證明通過，但它代表「這裡還沒證」。有 `sorry` 就不算真正證明完畢。

4. **公理依賴是明確且可接受的**  
   可以用 `#print axioms` 檢查定理依賴哪些公理。minilib 強調公理透明，例如 Logic 層很多定理只依賴 `em`，`peano_induction` 則可不依賴額外公理。知道依賴什麼，才能判斷這個證明在什麼基礎上成立。

簡單說：

> 紙上證明是「人檢查推理」；Lean 證明是「把推理編碼成型別正確的程式，交給小而可信的 kernel 檢查」。

## 6. AI 在學習 Lean 證明中的角色

AI 在這次學習中有幫助，但不能取代 Lean kernel：

- **AI 適合做的事**：整理教材、解釋錯誤訊息、提出證明草稿、找可能的 lemma、把自然語言想法轉成 Lean 方向。
- **AI 不夠的地方**：可能產生看似合理但型別不符的證明、亂用不存在的 lemma、或隱藏 `sorry`/不必要公理。
- **最後裁判**：只有 Lean kernel 接受，且公理依賴符合預期，才算證明完成。

因此，AI 是「證明助理」，Lean 是「形式化驗證器」。

## 7. 心得與待補強

這次讀 minilib 最大的收穫，是把「證明」從語言說服轉成「型別構造」。以前看數學證明常會卡在「這一步為什麼顯然」，但在 Lean 裡不能寫顯然，必須把資料流寫出來：哪個變數是誰綁的、型別是什麼、下一步餵給哪個函數或定理。

我還需要補強的地方：

1. **tactic 熟練度**：看到 term proof 還能理解，但自己從零寫 tactic proof 仍需要練習。
2. **Mathlib/Lean 生態**：minilib 適合理解原理，實際大型形式化會大量使用 Mathlib 的型別類別與 lemma。
3. **公理敏感度**：之後看到證明應養成習慣檢查 `#print axioms`，確認沒有 `sorry` 或意外依賴。

## 8. 範例執行結果

以下為在 `HW13/examples` 目錄實際執行各 Python 檔案的輸出（Python 版為教學示意，不是形式證明）。

### `01_imp_trans.py`

```text
$ python 01_imp_trans.py
h(3) = 8 （預期 8）
```

### `02_by_contra.py`

```text
$ python 02_by_contra.py
p=True  -> True
p=False -> 得到矛盾： p 與 ¬p 同時成立
```

### `03_peano_induction.py`

```text
$ python 03_peano_induction.py
P(0): 0 + 0 = 0
P(1): 0 + 1 = 1（由 0 + 0 = 0 推得）
P(2): 0 + 2 = 2（由 0 + 1 = 1（由 0 + 0 = 0 推得） 推得）
P(3): 0 + 3 = 3（由 0 + 2 = 2（由 0 + 1 = 1（由 0 + 0 = 0 推得） 推得） 推得）
P(4): 0 + 4 = 4（由 0 + 3 = 3（由 0 + 2 = 2（由 0 + 1 = 1（由 0 + 0 = 0 推得） 推得） 推得） 推得）
P(5): 0 + 5 = 5（由 0 + 4 = 4（由 0 + 3 = 3（由 0 + 2 = 2（由 0 + 1 = 1（由 0 + 0 = 0 推得） 推得） 推得） 推得） 推得）
數值檢查：0 + n == n 對 n = 0..5 成立
```

### `04_and_comm.py`

```text
$ python 04_and_comm.py
原本： ('p 的證明', 'q 的證明')
交換： ('q 的證明', 'p 的證明')
```

### `05_demorgan_or.py`

```text
$ python 05_demorgan_or.py
得到矛盾： ¬p：p 的證明
得到矛盾： ¬q：q 的證明
```

### `06_not_forall.py`

```text
$ python 06_not_forall.py
domain = [1, 2, 3, 4]
p(x) = x 是偶數
¬∀x p(x) = True
∃x ¬p(x) 的見證 = 1
兩者等價： True

domain = [2, 4, 6]
¬∀x p(x) = False
∃x ¬p(x) 的見證 = None
兩者等價： True
```

### `07_zero_add.py`

```text
$ python 07_zero_add.py
base: 0 + 0 = 0
step: 0 + 1 = 1（由 base: 0 + 0 = 0 推得）
step: 0 + 2 = 2（由 step: 0 + 1 = 1（由 base: 0 + 0 = 0 推得） 推得）
step: 0 + 3 = 3（由 step: 0 + 2 = 2（由 step: 0 + 1 = 1（由 base: 0 + 0 = 0 推得） 推得） 推得）
step: 0 + 4 = 4（由 step: 0 + 3 = 3（由 step: 0 + 2 = 2（由 step: 0 + 1 = 1（由 base: 0 + 0 = 0 推得） 推得） 推得） 推得）
step: 0 + 5 = 5（由 step: 0 + 4 = 4（由 step: 0 + 3 = 3（由 step: 0 + 2 = 2（由 step: 0 + 1 = 1（由 base: 0 + 0 = 0 推得） 推得） 推得） 推得） 推得）
數值檢查通過：0 + n == n 對 n = 0..5 成立
```

## 9. 參考資料

1. ccc-lean, *lean-minilib*. <https://github.com/ccc-lean/lean-minilib/>
2. ccc-lean, *Minilib / Logic.lean 互動式逐行註解*. <https://ccc-lean.github.io/lean-minilib-books/book/html/Logic.html>
3. Lean Prover, *Manual Installation*. <https://lean-lang.org/install/manual/>
4. 陳鍾誠, *用 Lean 學 AI 數學證明*. <https://cccbook.github.io/cccbook2026/%E9%9B%BB%E8%85%A6/%E6%95%B8%E5%AD%B8/%E7%94%A8Lean%E5%AD%B8AI%E6%95%B8%E5%AD%B8%E8%AD%89%E6%98%8E/>
5. 陳鍾誠, *用 Lean 學數學*. <https://cccbook.github.io/cccbook2026/%E9%9B%BB%E8%85%A6/%E6%95%B8%E5%AD%B8/%E7%94%A8Lean%E5%AD%B8%E6%95%B8%E5%AD%B8/>