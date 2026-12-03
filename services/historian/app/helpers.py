import os
from pathlib import Path

def env_or_raise(var: str) -> str:
    v = os.environ.get(var)
    if v is None:
        raise RuntimeError(f"The environment variable {var} was not set")
    return v

def read_secret(path_str: str):
    return Path(path_str).read_text(encoding="utf-8").strip()