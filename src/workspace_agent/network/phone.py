"""Caso de uso do segredo do celular. O domínio não vê o valor."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

from workspace_agent.core.folders import default_folders_path


def default_phone_path() -> Path:
    return default_folders_path().parent / "phone-secret.json"


def generate_secret() -> str:
    return "wsa_" + secrets.token_urlsafe(18)


def load_phone(path: Path) -> "Phone":
    secret: str | None = None
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            data = None
        if isinstance(data, dict):
            value = data.get("secret")
            if isinstance(value, str) and value.startswith("wsa_") and len(value) > 4:
                secret = value
    return Phone(path, secret)


def write_secret(path: Path, secret: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps({"secret": secret}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    temporary = path.with_suffix(".json.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(descriptor, raw)
    finally:
        os.close(descriptor)
    os.chmod(temporary, 0o600)
    temporary.replace(path)
    os.chmod(path, 0o600)


class Phone:
    def __init__(self, path: Path, secret: str | None = None) -> None:
        self.path = path
        self.secret = secret
        self.dialog = False

    def ensure(self) -> str:
        if self.secret is None:
            self.secret = generate_secret()
            write_secret(self.path, self.secret)
        return self.secret

    def replace(self) -> str:
        self.secret = generate_secret()
        write_secret(self.path, self.secret)
        self.dialog = False
        return self.secret

    def accepts(self, presented: str) -> bool:
        current = self.secret
        if current is None:
            return False
        return secrets.compare_digest(presented.encode("utf-8", "replace"), current.encode("utf-8"))
