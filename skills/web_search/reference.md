# Web Search Skill Reference

## 1) Text search (default)

### Command
`python skills/web_search/scripts/web_search.py --query "your search query"`

### Output
```json
{
  "query": "your search query",
  "mode": "text",
  "results": [
    {
      "title": "Page Title",
      "url": "https://example.com",
      "content": "Relevant snippet from the page..."
    }
  ]
}
```

---

## 2) News search

### Command
`python skills/web_search/scripts/web_search.py --query "breaking news" --mode news`

### Notes
- Returns news results including date, source and other metadata.
- Suitable for real-time news, politics, sports, major events.

---

## 3) Region filter

### Command
`python skills/web_search/scripts/web_search.py --query "台積電" --region tw-tzh`

### Common region codes
- `wt-wt`: No region filter (default)
- `us-en`: United States English
- `uk-en`: United Kingdom English
- `tw-tzh`: Taiwan Traditional Chinese
- `jp-jp`: Japan

---

## 4) Time filter

### Command
`python skills/web_search/scripts/web_search.py --query "AI news" --timelimit d`

### Options
- `d`: Last 24 hours
- `w`: Last 7 days
- `m`: Last month
- `y`: Last year

---

## 5) Parameters

| Parameter       | Required | Default | Description                          |
|-----------------|----------|---------|--------------------------------------|
| `--query`       | Yes      | -       | Search query string                  |
| `--max-results` | No       | 5       | Number of results to return          |
| `--mode`        | No       | text    | text / news                          |
| `--region`      | No       | wt-wt   | Region code                          |
| `--timelimit`   | No       | None    | d / w / m / y                        |

---

## 6) Dependencies

- Requires `ddgs` package: `uv add ddgs`
- Completely free, no API key needed
- No account registration required

---

## 7) Error handling
- Missing `ddgs` package will prompt user to run `uv add ddgs`.
- Search failures will output error message directly for easy user reading.
