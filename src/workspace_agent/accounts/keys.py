"""Caso de uso da chave da plataforma. O domínio não vê o segredo."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from workspace_agent.core.copy_store import (
    account_key,
    account_ready,
    account_record,
    accounts_lock,
    data_home,
    existing_cursor_id,
    read_accounts,
    remove_profile,
    write_accounts,
)
from workspace_agent.core.domain import KeyGate, KeyRecord

ACCOUNT_URL = "https://api.cursor.com/v1/me"

OpenUrl = Callable[..., object]
Confirm = Callable[[str], "Confirmation"]


class Account:
    def __init__(self, name: str, email: str | None) -> None:
        self.name = name
        self.email = email


class Confirmation:
    def __init__(self, kind: str, account: Account | None = None) -> None:
        self.kind = kind
        self.account = account


def default_key_path() -> Path:
    return data_home() / "accounts.json"


def load_gate(path: Path, account: str | None = None) -> KeyGate:
    """Presença da chave. Com `account`, a da conta do espaço; sem ela, a do topo do arquivo."""
    if account is not None:
        record = account_record(path, account)
        # «Pronta» (conta de extensão, sem chave, também conta); a chave em si só existe nas outras contas.
        if record is None or not account_ready(record):
            return KeyGate()
        name = record.get("name")
        email = record.get("email")
        shown = name.strip() if isinstance(name, str) and name.strip() else account
        mail = email.strip() if isinstance(email, str) and email.strip() else None
        return KeyGate(KeyRecord(shown, mail))
    if not path.is_file():
        return KeyGate()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return KeyGate()
    if not isinstance(data, dict):
        return KeyGate()
    name = data.get("name")
    if not isinstance(name, str) or name.strip() == "":
        return KeyGate()
    email = data.get("email")
    if not isinstance(email, str) or email.strip() == "":
        email = None
    else:
        email = email.strip()
    return KeyGate(KeyRecord(name.strip(), email))


def read_platform_key(path: Path, account: str | None = None) -> str | None:
    if account is not None:
        return account_key(path, account)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    key = data.get("key")
    if not isinstance(key, str) or key.strip() == "":
        return None
    return key


def write_key(path: Path, secret: str, name: str, email: str | None) -> None:
    with accounts_lock(path):
        doc = read_accounts(path)
        # Só uma conta do Cursor é regravada: o legado nunca sobrescreve o registro de uma conta Claude.
        account_id = existing_cursor_id(path) or secrets.token_hex(8)
        raw_accounts = doc.get("accounts")
        accounts = [
            item
            for item in raw_accounts
            if isinstance(item, dict) and item.get("id") != account_id
        ] if isinstance(raw_accounts, list) else []
        accounts.append({"id": account_id, "name": name, "email": email, "key": secret})
        write_accounts(path, accounts, account_id)


def confirm_account(secret: str, open_url: OpenUrl | None = None) -> Confirmation:
    opener = open_url or urllib.request.urlopen
    request = urllib.request.Request(
        ACCOUNT_URL,
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {secret}",
        },
        method="GET",
    )
    try:
        with opener(request, timeout=10) as response:
            status = int(getattr(response, "status", 200))
            raw = response.read()
    except urllib.error.HTTPError as error:
        if error.code == 401:
            return Confirmation("rejected")
        if error.code == 403:
            return Confirmation("forbidden")
        return Confirmation("offline")
    except (urllib.error.URLError, TimeoutError, OSError):
        return Confirmation("offline")
    if status != 200:
        return Confirmation("offline")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return Confirmation("unconfirmed")
    if not isinstance(payload, dict):
        return Confirmation("unconfirmed")
    name = payload.get("apiKeyName")
    if not isinstance(name, str) or name.strip() == "":
        return Confirmation("unconfirmed")
    email = payload.get("userEmail")
    if not isinstance(email, str) or email.strip() == "":
        email = None
    else:
        email = email.strip()
    return Confirmation("accepted", Account(name.strip(), email))


class PlatformKeys:
    def __init__(self, gate: KeyGate, path: Path, account: str | None = None) -> None:
        self.gate = gate
        self.path = path
        # A conta fixa do espaço; None fora de um runtime de espaço.
        self.account = account
        self.notice: str | None = None
        self.reason: str | None = None
        self.dialog: str | None = None

    def save(self, secret: str, confirm: Confirm) -> str | None:
        cleaned = secret.strip()
        if cleaned == "":
            self.reason = "empty"
            self.notice = None
            self._keep_dialog()
            return "empty"
        outcome = confirm(cleaned)
        account = outcome.account
        if outcome.kind == "accepted" and account is not None:
            write_key(self.path, cleaned, account.name, account.email)
            self.gate.remember(account.name, account.email)
            self.notice = None
            self.reason = None
            self.dialog = None
            return None
        if outcome.kind == "rejected":
            self.reason = "rejected"
            self.notice = "Nada foi gravado."
        elif outcome.kind == "forbidden":
            self.reason = "forbidden"
            self.notice = "Nada foi gravado."
        elif outcome.kind == "unconfirmed":
            self.reason = "unconfirmed"
            self.notice = "Nada foi gravado."
        else:
            self.reason = "offline"
            self.notice = None
        self._keep_dialog()
        return self.reason

    def delete(self) -> None:
        root = self.path.parent
        self.gate.forget()
        with accounts_lock(self.path):
            # Só a conta do Cursor sai; as contas Claude do mesmo arquivo ficam como estão.
            account_id = existing_cursor_id(self.path)
            doc = read_accounts(self.path)
            raw = doc.get("accounts")
            kept = [item for item in raw if isinstance(item, dict) and item.get("id") != account_id] if isinstance(raw, list) else []
            if account_id is not None and kept:
                active = doc.get("active")
                ids = {item.get("id") for item in kept}
                if not isinstance(active, str) or active not in ids:
                    first = kept[0].get("id")
                    active = first if isinstance(first, str) else None
                write_accounts(self.path, kept, active)
            elif account_id is not None and self.path.is_file():
                self.path.unlink()
        if account_id:
            remove_profile(root, account_id)
        self.notice = None
        self.reason = None
        self.dialog = None

    def ask(self, action: str) -> None:
        if self.gate.record is None or action not in {"trocar", "apagar"}:
            self.dialog = None
            return
        self.dialog = action

    def _keep_dialog(self) -> None:
        if self.gate.record is not None:
            self.dialog = "trocar"
