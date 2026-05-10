import hashlib
import json
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parents[1] / "cache"

def get_content_hash(content: bytes) -> str:
    """SHA256 hash of bytes."""
    return hashlib.sha256(content).hexdigest()

def get_cached_result(content_hash: str) -> dict | None:
    """Return cached diagnosis if it exists."""
    cache_path = CACHE_DIR / f"{content_hash}.json"
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text())
        except (json.JSONDecodeError, IOError):
            return None
    return None

def set_cached_result(content_hash: str, result: dict):
    """Save diagnosis to cache."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{content_hash}.json"
    cache_path.write_text(json.dumps(result, indent=2))
