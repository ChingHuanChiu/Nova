#!/usr/bin/env python3
"""Web search script for Nova web_search skill using DuckDuckGo (ddgs)."""

from __future__ import annotations

import argparse
import json


def _search_text(
    query: str,
    *,
    max_results: int = 5,
    region: str = "wt-wt",
    timelimit: str | None = None,
) -> list[dict[str, str]]:
    """Execute a DuckDuckGo text search."""
    from ddgs import DDGS

    return DDGS().text(
        query,
        region=region,
        safesearch="moderate",
        timelimit=timelimit,
        max_results=max_results,
    )


def _search_news(
    query: str,
    *,
    max_results: int = 5,
    region: str = "wt-wt",
    timelimit: str | None = None,
) -> list[dict[str, str]]:
    """Execute a DuckDuckGo news search."""
    from ddgs import DDGS

    return DDGS().news(
        keywords=query,
        region=region,
        safesearch="moderate",
        timelimit=timelimit,
        max_results=max_results,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Nova web search skill script (DuckDuckGo)")
    parser.add_argument("--query", required=True, help="Search query string")
    parser.add_argument(
        "--max-results",
        type=int,
        default=5,
        help="Maximum number of results (default: 5)",
    )
    parser.add_argument(
        "--mode",
        choices=["text", "news"],
        default="text",
        help="Search mode: text (general web) or news",
    )
    parser.add_argument(
        "--region",
        default="wt-wt",
        help="Region code, e.g. us-en, uk-en, tw-tzh, wt-wt (no region, default)",
    )
    parser.add_argument(
        "--timelimit",
        choices=["d", "w", "m", "y"],
        default=None,
        help="Time filter: d=day, w=week, m=month, y=year",
    )
    args = parser.parse_args()

    try:
        if args.mode == "news":
            raw = _search_news(
                args.query,
                max_results=args.max_results,
                region=args.region,
                timelimit=args.timelimit,
            )
        else:
            raw = _search_text(
                args.query,
                max_results=args.max_results,
                region=args.region,
                timelimit=args.timelimit,
            )

        # Normalize output format
        results = []
        for item in raw:
            results.append({
                "title": item.get("title", ""),
                "url": item.get("href", item.get("url", "")),
                "content": item.get("body", ""),
            })

        output = {
            "query": args.query,
            "mode": args.mode,
            "results": results,
        }
        print(json.dumps(output, ensure_ascii=False))
        return 0

    except ImportError:
        print("錯誤：ddgs 套件未安裝，請執行 `uv add ddgs` 安裝。")
        return 1
    except Exception as exc:
        print(f"搜尋失敗：{exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
