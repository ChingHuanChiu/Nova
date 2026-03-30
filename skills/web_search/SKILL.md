---
name: web-search
description: Search the web for real-time information using DuckDuckGo. Use when the user's question requires up-to-date facts, news, or external knowledge beyond the model's training data. Completely free, no API key required.
---

# Web Search

## When to use
- User's question involves real-time information (news, weather, stock prices, sports scores, etc.).
- Need to query events after the model's training data cutoff date.
- User explicitly asks to "search", "look up", "find the latest...", etc.
- Need to verify facts or obtain external sources as evidence.

## When NOT to use
- User's question can be answered directly with model knowledge.
- Pure mathematical calculations (use `calculate` skill instead).
- Tasks involving local file operations or code generation.

## Workflow
1. Extract the best search keywords from the user's question (English usually works better).
2. Execute `scripts/web_search.py` to get search results.
3. Read the results, extract relevant information and integrate into your answer.
4. Provide source links for user verification.

## Script
- Main script: `scripts/web_search.py`
- Dependency: `ddgs` (run `uv add ddgs`)
- No API key required
- Available parameters:
  - `--query`: search query string (required)
  - `--max-results`: number of results to return (default 5)
  - `--mode`: search mode `text` (default) / `news`
  - `--region`: region code, e.g. `us-en`, `tw-tzh`, `wt-wt` (default: no region)
  - `--timelimit`: time filter `d`=day / `w`=week / `m`=month / `y`=year

## Examples
- `python skills/web_search/scripts/web_search.py --query "2026 NBA playoffs results"`
- `python skills/web_search/scripts/web_search.py --query "latest Python 3.13 features" --max-results 3`
- `python skills/web_search/scripts/web_search.py --query "TSMC stock price" --region tw-tzh`
- `python skills/web_search/scripts/web_search.py --query "breaking news today" --mode news --timelimit d`

## Output format
- JSON containing:
  - `query`: executed search query
  - `mode`: search mode (text / news)
  - `results`: array of search results (title, url, content)

## Cost
- Completely free, no API key, no usage limits

Reference: `reference.md`
