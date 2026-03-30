# Calculate Skill Reference

## 1) Eval mode

### Command
`python skills/calculate/scripts/calculate.py --mode eval --expr "(a+b)/c"`

### Supported operators
- `+`, `-`, `*`, `/`, `**`, `%`
- Unary `+` / `-`
- Parentheses

### Notes
- 使用 AST 白名單，避免執行任意程式碼。
- 不支援變數名稱與函式呼叫。

---

## 2) Stats mode

### Command
`python skills/calculate/scripts/calculate.py --mode stats --values "1,2,3,4"`

### Output fields
- `count`
- `sum`
- `mean`
- `min`
- `max`

---

## 3) Error handling
- 空值或無法解析數字會回傳錯誤。
- 除以 0 會回傳錯誤訊息。
