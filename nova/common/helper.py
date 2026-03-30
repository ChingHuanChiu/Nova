from pathlib import Path


def load_env_file() -> None:
    """Load environment variables from .env when available.

    Priority:
    1) Current working directory .env
    2) Project root .env (relative to this file)
    Existing process environment variables are preserved.
    """
    try:
        from dotenv import load_dotenv
    except Exception:
        return

    candidates = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent.parent.parent / ".env",
    ]

    loaded = set()
    for env_path in candidates:
        resolved = env_path.resolve()
        if resolved in loaded:
            continue
        if resolved.exists() and resolved.is_file():
            load_dotenv(dotenv_path=resolved, override=False)
            loaded.add(resolved)
