# HW14 — 用 Lean 重做 Lambda Calculus

本作業把 **Lean 4 當成 λ-calculus 的宿主語言**：不寫直譯器，而是直接用 Lean 的
`fun x => ...`（抽象）與 `f a`（應用）表示 λ-term，讓 Lean kernel 做 β-reduction。

## 檔案

| 檔案 | 說明 |
| --- | --- |
| `LambdaCalculus.lean` | 全部定義、證明與 `#eval` 示範 |
| `lakefile.toml` | Lake 專案設定 |
| `lean-toolchain` | 固定 Lean 版本（v4.36.0） |
| `README.md` | 本說明 |

## 內容

0. 為什麼不用直譯器
1. 組合子 I / K / S / B / C / W（以 `rfl` 證明 β-reduction）
2. Church Booleans：`ctrue` / `cfalse` / `cif` / `cnot` / `cand` / `cor` / `cxor`
3. Church Numerals：`c0`–`c3`、`succ` / `add` / `mul`、`toNat`、`isZero`
4. Church Pairs：`pair` / `fst` / `snd`
5. 進階：`pow`、`pred`（示範有型 λ-calculus 需要多型 numeral）
6. 遞迴：Y 組合子與 `partial def fact`
7. 裸 `fun` 語法：Lean 本身就是 λ-calculus

## 執行

```bash
lake build
# 或
lean LambdaCalculus.lean
```

`#eval` 的輸出會在編譯／執行時印出。

## 重點觀察

- Church encoding 的布林與數字都是**函數**，不是資料。
- `rfl` 能證明的事情，就是「兩邊反覆 β-reduction 後定義上相等」。
- 有型 λ-calculus 中 `x x`（自我套用）不合法，所以 Y 組合子改用 `partial`。
- `pow` / `pred` / `isZero` 的經典寫法需要把 numeral 當成「對所有型別都成立」的函數，
  這是 Lean 的 predicative 型別系統與無型 λ-calculus 的差異。

## 備註

若本機尚未安裝 Lean，請先安裝 [elan](https://github.com/leanprover/elan)；
`lean-toolchain` 會自動下載對應版本。
