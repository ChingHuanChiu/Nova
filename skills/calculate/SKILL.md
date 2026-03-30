---
name: calculate
description: Perform reliable calculations with a Python script for deterministic numeric results and reproducible outputs.
---

# Calculate

## When to use
- 需要精準計算（而不是心算）。
- 要求可重現、可驗證的數值結果。
- 涉及多步驟運算或統計摘要。

## Workflow
1. 先確認輸入值與單位。
2. 優先使用 `scripts/calculate.py` 執行運算。
3. 回傳結果時附上公式與中間值（必要時）。
4. 若輸入有歧義，先提出假設再計算。

## Script
- 主腳本：`scripts/calculate.py`
- 可用模式：
  - `eval`：一般數學表達式（安全 AST）
  - `stats`：平均、總和、最小、最大、計數

## Examples
- `python skills/calculate/scripts/calculate.py --mode eval --expr "(12.5*4+8)/3"`
- `python skills/calculate/scripts/calculate.py --mode stats --values "12,18,30,6"`

## Output format
- 結果
- 公式/方法
- 假設（若有）
- 單位（若有）

參考文件：`reference.md`
