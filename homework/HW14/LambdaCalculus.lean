/-!
# HW14 — 用 Lean 重做 Lambda Calculus

這份作業**不是**要寫一個 λ-calculus 直譯器，而是把 Lean 本身當成
λ-calculus 的宿主語言（host language）：

* 變數      ⇒ Lean 的變數
* 抽象 λx.t ⇒ Lean 的 `fun x => t`
* 應用 f a  ⇒ Lean 的 `f a`

Lean 的定義性相等（definitional equality）就是「反覆 β-reduction 到相同形式」，
所以很多 λ-calculus 的計算定律都可以用 `rfl` 直接證明；
用 `#eval` 則可以看到 Lean 把 term 規約（β-reduce）後的結果。

檔案分七節：
0. 為什麼不用直譯器
1. 組合子 I / K / S / B / C / W
2. Church Booleans
3. Church Numerals
4. Church Pairs
5. 進階：pow 與 pred（多型的角色）
6. 遞迴：Y 組合子與 `partial`
7. 裸的 Lean λ 語法
-/

namespace LambdaCalc

/-! ## 0. 為什麼不用直譯器

若自己定義 `inductive Term` 再寫 substitution / β-reduction，那是在「實作」
λ-calculus。這裡反過來：Lean 的 core language 本來就是有型別的 λ-calculus，
所以我們直接把 Church encoding 寫成 Lean 的函數，讓 Lean 的 kernel 負責規約。
-/

/-! ## 1. 組合子（combinators）

組合子是沒有自由變數的 λ-term。下面每一個 `def` 都是一個 λ-term，
而緊接著的 `example ... := rfl` 就是在證明它的 β-reduction 行為。
-/

/-- I = λx. x -/
def I {α : Type} : α → α := fun x => x

/-- K = λx. λy. x -/
def K {α β : Type} : α → β → α := fun x _ => x

/-- S = λx. λy. λz. x z (y z) -/
def S {α β γ : Type} : (α → β → γ) → (α → β) → α → γ :=
  fun x y z => x z (y z)

/-- B = λx. λy. λz. x (y z) -/
def B {α β γ : Type} : (β → γ) → (α → β) → α → γ :=
  fun x y z => x (y z)

/-- C = λx. λy. λz. x z y -/
def C {α β γ : Type} : (α → β → γ) → β → α → γ :=
  fun x y z => x z y

/-- W = λx. λy. x y y -/
def W {α β : Type} : (α → α → β) → α → β :=
  fun x y => x y y

example {α : Type} (x : α) : I x = x := rfl

example {α β : Type} (x : α) (y : β) : K x y = x := rfl

example {α β γ : Type} (x : α → β → γ) (y : α → β) (z : α) :
    S x y z = x z (y z) := rfl

example {α β γ : Type} (x : β → γ) (y : α → β) (z : α) :
    B x y z = x (y z) := rfl

example {α β γ : Type} (x : α → β → γ) (y : β) (z : α) :
    C x y z = x z y := rfl

example {α β : Type} (x : α → α → β) (y : α) : W x y = x y y := rfl

/-! ## 2. Church Booleans：用函數編碼真假

`true` 與 `false` 都是「從兩個候選中挑一個」的函數：

* true  = λt. λf. t
* false = λt. λf. f

型別寫成 `CB α = α → α → α`。
-/

/-- Church boolean 的型別：`λt. λf. ...`，也就是「從兩個候選挑一個」。 -/
abbrev CB (α : Type) := α → α → α

/-- true = λt. λf. t：回傳第一個候選 -/
def ctrue {α : Type} : CB α := fun t _ => t

/-- false = λt. λf. f：回傳第二個候選 -/
def cfalse {α : Type} : CB α := fun _ f => f

/-- if b then t else f = b t f -/
def cif {α : Type} (b : CB α) (t f : α) : α := b t f

/-- not = λp. λt. λf. p f t：把兩個候選交換 -/
def cnot {α : Type} (p : CB α) : CB α := fun t f => p f t

/-- and = λp. λq. λt. λf. p (q t f) f：p 為真時才看 q -/
def cand {α : Type} (p q : CB α) : CB α := fun t f => p (q t f) f

/-- or = λp. λq. λt. λf. p t (q t f)：p 為真就短路 -/
def cor {α : Type} (p q : CB α) : CB α := fun t f => p t (q t f)

/-- xor = λp. λq. λt. λf. p (q f t) (q t f) -/
def cxor {α : Type} (p q : CB α) : CB α := fun t f => p (q f t) (q t f)

example {α : Type} (t f : α) : cif ctrue t f = t := rfl
example {α : Type} (t f : α) : cif cfalse t f = f := rfl
example {α : Type} (p : CB α) (t f : α) : cnot p t f = p f t := rfl
example {α : Type} (p : CB α) (t f : α) : cnot (cnot p) t f = p t f := rfl

-- 用 String 當「值」觀察 Church boolean 的選擇行為
#eval IO.println s!"cif ctrue  \"T\" \"F\"  = {cif ctrue "T" "F"}"
#eval IO.println s!"cif cfalse \"T\" \"F\"  = {cif cfalse "T" "F"}"
#eval IO.println s!"cif (cnot ctrue)  \"T\" \"F\"  = {cif (cnot ctrue) "T" "F"}"
#eval IO.println s!"cif (cnot cfalse) \"T\" \"F\"  = {cif (cnot cfalse) "T" "F"}"
#eval IO.println s!"cif (cand ctrue ctrue)  \"T\" \"F\"  = {cif (cand ctrue ctrue) "T" "F"}"
#eval IO.println s!"cif (cand ctrue cfalse) \"T\" \"F\"  = {cif (cand ctrue cfalse) "T" "F"}"
#eval IO.println s!"cif (cor cfalse ctrue)  \"T\" \"F\"  = {cif (cor cfalse ctrue) "T" "F"}"
#eval IO.println s!"cif (cor cfalse cfalse) \"T\" \"F\"  = {cif (cor cfalse cfalse) "T" "F"}"
#eval IO.println s!"cif (cxor ctrue cfalse) \"T\" \"F\"  = {cif (cxor ctrue cfalse) "T" "F"}"
#eval IO.println s!"cif (cxor ctrue ctrue)  \"T\" \"F\"  = {cif (cxor ctrue ctrue) "T" "F"}"

/-! ## 3. Church Numerals：用「套用 f 幾次」編碼自然數

cₙ = λf. λx. fⁿ(x)，型別 `Ch α = (α → α) → α → α`。
-/

/-- Church numeral 的型別：把 `f` 套用 n 次到 `x`。 -/
abbrev Ch (α : Type) := (α → α) → α → α

/-- 0 = λf. λx. x -/
def c0 {α : Type} : Ch α := fun _ x => x

/-- 1 = λf. λx. f x -/
def c1 {α : Type} : Ch α := fun f x => f x

/-- 2 = λf. λx. f (f x) -/
def c2 {α : Type} : Ch α := fun f x => f (f x)

/-- 3 = λf. λx. f (f (f x)) -/
def c3 {α : Type} : Ch α := fun f x => f (f (f x))

/-- succ = λn. λf. λx. f (n f x) -/
def succ {α : Type} (n : Ch α) : Ch α := fun f x => f (n f x)

/-- add = λm. λn. λf. λx. m f (n f x) -/
def add {α : Type} (m n : Ch α) : Ch α := fun f x => m f (n f x)

/-- mul = λm. λn. λf. m (n f) -/
def mul {α : Type} (m n : Ch α) : Ch α := fun f => m (n f)

/-- 把 Church numeral 還原成 Lean 的 Nat（用 `n (·+1) 0`）。 -/
def toNat (n : Ch Nat) : Nat := n (· + 1) 0

/-- isZero n = n (λ_. false) true；需要多型的 n，原因和 pow / pred 相同。 -/
def isZero {α : Type} (n : {β : Type} → (β → β) → β → β) : CB α :=
  n (fun _ => cfalse) ctrue

-- 幾個基本定律都能用 rfl 證明（定義性相等 = β-reduction）
example {α : Type} (f : α → α) (x : α) : succ c0 f x = c1 f x := rfl
example {α : Type} (n : Ch α) (f : α → α) (x : α) : add c0 n f x = n f x := rfl
example {α : Type} (m : Ch α) (f : α → α) (x : α) : add m c0 f x = m f x := rfl
example {α : Type} (n : Ch α) (f : α → α) (x : α) : mul c1 n f x = n f x := rfl
example {α : Type} (m : Ch α) (f : α → α) (x : α) : mul c0 m f x = c0 f x := rfl

#eval IO.println s!"toNat c0            = {toNat c0}"
#eval IO.println s!"toNat c3            = {toNat c3}"
#eval IO.println s!"toNat (succ c3)     = {toNat (succ c3)}"
#eval IO.println s!"toNat (add c2 c3)   = {toNat (add c2 c3)}"
#eval IO.println s!"toNat (mul c2 c3)   = {toNat (mul c2 c3)}"
#eval IO.println s!"isZero c0           = {cif (isZero c0) "true" "false"}"
#eval IO.println s!"isZero c3           = {cif (isZero c3) "true" "false"}"

/-! ## 4. Church Pairs：用函數打包兩個值

pair a b = λf. f a b，型別 `Pr α = (α → α → α) → α`。
-/

/-- Church pair 的型別：`λf. f a b`。 -/
abbrev Pr (α : Type) := (α → α → α) → α

/-- pair a b = λf. f a b -/
def pair {α : Type} (a b : α) : Pr α := fun f => f a b

/-- fst = λp. p (λa. λb. a) -/
def fst {α : Type} (p : Pr α) : α := p (fun a _ => a)

/-- snd = λp. p (λa. λb. b) -/
def snd {α : Type} (p : Pr α) : α := p (fun _ b => b)

example {α : Type} (a b : α) : fst (pair a b) = a := rfl
example {α : Type} (a b : α) : snd (pair a b) = b := rfl

#eval IO.println s!"fst (pair \"L\" \"R\") = {fst (pair "L" "R")}"
#eval IO.println s!"snd (pair \"L\" \"R\") = {snd (pair "L" "R")}"

/-! ## 5. 進階：pow 與 pred

`pow m n = m^n` 與 `pred n` 的經典無型寫法，會「把 Church numeral 套用到
另一個型別上」：

* `pow m n = n (mul m) c1`（n 在型別 `Ch α` 上迭代）
* `pred n = fst (n step (pair c0 c0))`（n 在型別 `Pr (Ch α)` 上迭代）

但在 Lean 這種有型別且 predicative 的系統裡，`n` 不能只有單一型別，
必須宣告成「對所有 β 都成立的 numeral」：

  `n : {β : Type} → (β → β) → β → β`

這正是有型 λ-calculus 與無型 λ-calculus 的差異之一。
-/

/-- pow m n = n (mul m) c1，也就是 m^n。 -/
def pow {α : Type} (m : Ch α)
    (n : {β : Type} → (β → β) → β → β) : Ch α :=
  n (fun k => mul m k) c1

/-- pred n：用 pair 迭代 (prev, curr) ↦ (curr, succ curr)，起點 (0, 0)。 -/
def pred {α : Type} (n : {β : Type} → (β → β) → β → β) : Ch α :=
  fun f x =>
    fst (n (fun p => pair (snd p) (succ (snd p))) (pair c0 c0)) f x

#eval IO.println s!"toNat (pow c2 c3)   = {toNat (pow c2 c3)}"
#eval IO.println s!"toNat (pred c3)     = {toNat (pred c3)}"
#eval IO.println s!"toNat (pred c1)     = {toNat (pred c1)}"
#eval IO.println s!"toNat (pred c0)     = {toNat (pred c0)}"

/-! ## 6. 遞迴：Y 組合子與 `partial`

無型 λ-calculus 用 Y = λf. (λx. f (x x)) (λx. f (x x)) 製造遞迴。
但 `x x`（自我套用）在 Lean 的有型系統中會造成型別循環：
不存在型別 α 使得 α = α → β（除非把系統破壞掉）。

所以 Lean 用 `partial` 來表達「可能不停機的一般遞迴」。
下面用 Lean 原生的 `partial def` 寫階乘，效果上就是 Y 組合子能達到的遞迴。
-/

/-- 用 Lean 原生遞迴寫階乘。 -/
partial def fact (n : Nat) : Nat :=
  if n = 0 then 1 else n * fact (n - 1)

#eval IO.println s!"fact 5 = {fact 5}"

/-! ## 7. 裸的 Lean λ 語法：Lean 本身就是 λ-calculus

下面不用任何自訂定義，直接寫 `fun`，Lean 自己就會 β-reduce。
-/

-- (λx. x + 1) 41 = 42
#eval IO.println s!"(fun x => x + 1) 41        = {(fun x => x + 1) 41}"

-- (λx. λy. x + y) 3 4 = 7（currying）
#eval IO.println s!"(fun x y => x + y) 3 4     = {(fun x y => x + y) 3 4}"

-- 內聯的 Church numeral 3，套到 (+10) 與 0
#eval IO.println s!"inline Church 3 (+10) 0    = {(fun f x => f (f (f x))) (· + 10) 0}"

-- 定義性相等就是 β-reduction：((λx. λy. x) a) b = a
example {α β : Type} (a : α) (b : β) :
    (fun (x : α) (_ : β) => x) a b = a := rfl

end LambdaCalc
