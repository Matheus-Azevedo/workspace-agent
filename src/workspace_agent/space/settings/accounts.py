"""A conta do espaço: Detalhes, consumo e troca da chave."""

from __future__ import annotations

from pathlib import Path

from workspace_agent.core.copy_store import accounts_lock, provider_of, read_accounts, write_accounts
from workspace_agent.core.domain import is_extension
from workspace_agent.space.settings.context import SpaceContext
from workspace_agent.space.settings.texts import (
    ASK_OTHER_NAME,
    DASHBOARD,
    EXTENSION_NOTE,
    EXTENSION_OPEN_LABEL,
    KEY_OFFLINE,
    KEY_REFUSED,
    OTHER_ACCOUNT,
    UNREAD,
)


def composer_allowed(period: dict[str, object] | None) -> bool:
    if not isinstance(period, dict) or period.get("limited") is not True:
        return False
    other = period.get("other")
    return isinstance(other, int) and other >= 100


def _initial(name: str) -> str:
    cleaned = name.strip()
    return cleaned[:1].upper() if cleaned else "?"


class AccountTab:
    """A conta do espaço: Detalhes, consumo e troca da chave."""

    def __init__(self, ctx: SpaceContext) -> None:
        self.ctx = ctx
        self.detail_id: str | None = None
        self.key_notice = ""
        self.key_ask = False

    def cli_login(self, tool: str, host: str) -> str | None:
        command = self.ctx.cli_logins.login_command(tool, host)
        if command is None:
            return "empty"
        self.ctx.terminal = {"name": f"{tool} {host}", "command": command, "cwd": str(Path.home())}
        self.ctx.cli_logins.forget()
        return None

    def replace_key(self, account_id: str, key: str, confirmed: bool) -> str | None:
        """Trocar renova a chave da mesma conta: confere a nova em `GET /v1/me` antes de gravar."""
        self.key_notice = ""
        self.key_ask = False
        cleaned = key.strip()
        if not cleaned:
            return "empty"
        # A chave digitada vai a `api.cursor.com` para conferir: só para conta do Cursor.
        if self.provider_of(account_id) != "cursor":
            return "unavailable"
        if self.ctx.confirm is None:
            return self._set_key(account_id, cleaned)
        outcome = self.ctx.confirm(cleaned)
        kind = getattr(outcome, "kind", "")
        found = getattr(outcome, "account", None)
        if kind in {"rejected", "forbidden", "unconfirmed"}:
            self.key_notice = KEY_REFUSED
            self.ctx.announce(KEY_REFUSED, "Detalhes", True)
            return "rejected"
        if kind != "accepted" or found is None:
            self.key_notice = KEY_OFFLINE
            self.ctx.announce(KEY_OFFLINE, "Detalhes", True)
            return "offline"
        stored = next(
            (item for item in self.listed() if item["id"] == account_id),
            None,
        )
        if stored is None:
            return "missing"
        new_mail = (getattr(found, "email", None) or "").strip().casefold()
        old_mail = str(stored.get("email") or "").strip().casefold()
        if new_mail and old_mail:
            if new_mail != old_mail:
                self.key_notice = OTHER_ACCOUNT
                self.ctx.announce(OTHER_ACCOUNT, "Detalhes", True)
                return "other_account"
        elif str(getattr(found, "name", "")).strip() != str(stored.get("name") or "").strip() and not confirmed:
            # Sem e-mail para comparar nos dois lados, o nome da chave decide; se diferir, a pessoa confirma.
            self.key_notice = ASK_OTHER_NAME
            self.key_ask = True
            return "confirm"
        return self._set_key(
            account_id,
            cleaned,
            name=str(getattr(found, "name", "")).strip() or None,
            email=(getattr(found, "email", None) or "").strip() or None,
        )

    def provider_of(self, account_id: str) -> str:
        raw = read_accounts(self.ctx.accounts_path()).get("accounts")
        record = next(
            (item for item in raw if isinstance(item, dict) and item.get("id") == account_id),
            None,
        ) if isinstance(raw, list) else None
        return provider_of(record)

    def listed(self) -> list[dict[str, object]]:
        doc = read_accounts(self.ctx.accounts_path())
        raw = doc.get("accounts")
        active = doc.get("active")
        rows: list[dict[str, object]] = []
        if not isinstance(raw, list):
            return rows
        for item in raw:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                continue
            name = item.get("name") if isinstance(item.get("name"), str) else ""
            email = item.get("email") if isinstance(item.get("email"), str) else ""
            label = item.get("label") if isinstance(item.get("label"), str) else ""
            rows.append(
                {
                    "id": item["id"],
                    "name": name,
                    "email": email,
                    "label": label,
                    "initial": _initial(name),
                    "provider": provider_of(item),
                    "active": item["id"] == active,
                    "plan": item.get("plan") if isinstance(item.get("plan"), str) else "",
                }
            )
        return rows

    def detail(self, accounts: list[dict[str, object]]) -> dict[str, object] | None:
        target = self.detail_id or self.ctx.own_account()
        if target is None:
            return None
        account = next((item for item in accounts if item["id"] == target), None)
        if account is None:
            return None
        if is_extension(str(account["provider"])):
            # D9: sem chave, Trocar, Admin, gasto nem consumo. O que a conta tem fica no painel da extensão.
            warning = self.ctx.extension_warning() if self.ctx.extension_warning is not None else ""
            return {
                "id": account["id"],
                "initial": account["initial"],
                "name": account["name"],
                "provider": account["provider"],
                "fixed": True,
                "extension": {
                    "label": "Extensão do Claude",
                    "text": EXTENSION_NOTE,
                    "openLabel": EXTENSION_OPEN_LABEL,
                    "openAction": "openClaudePanel",
                    "warning": warning,
                },
            }
        # O consumo é de `api.cursor.com`: só a conta do Cursor o lê.
        cursor = account["provider"] == "cursor"
        period = self.ctx.usage(str(account["id"])) if self.ctx.usage is not None and cursor else None
        loading = isinstance(period, dict) and period.get("loading") is True
        if loading:
            period = None
        unread = cursor and not loading and not isinstance(period, dict)
        usage: dict[str, object] = {"unread": unread, "loading": loading, "text": UNREAD if unread else ""}
        if isinstance(period, dict):
            usage = {
                "unread": False,
                "loading": False,
                "text": "",
                "plan": period.get("plan") if isinstance(period.get("plan"), str) else "",
                "price": period.get("price") if isinstance(period.get("price"), str) else "",
                "autoLabel": period.get("autoLabel") if isinstance(period.get("autoLabel"), str) else "do Auto e Composer",
                "auto": period.get("auto"),
                "other": period.get("other"),
                "onDemand": period.get("onDemand"),
                "renews": period.get("renews") if isinstance(period.get("renews"), str) else "",
                "resets": period.get("resets") if isinstance(period.get("resets"), str) else "",
            }
        return {
            "id": account["id"],
            "initial": account["initial"],
            "name": account["name"],
            "email": account["email"],
            "plan": account["plan"],
            "provider": account["provider"],
            "usage": usage,
            "link": {
                "text": "Abrir a conta no Cursor",
                "href": DASHBOARD,
                "external": True,
                "filled": False,
            },
            "fixed": True,
            "keyVisible": False,
            "key": {
                "present": self._key_present(str(account["id"])),
                "visible": False,
                "replace": "Trocar",
            },
            "keyNotice": self.key_notice,
            "keyAsk": self.key_ask,
            "composer": composer_allowed(period if isinstance(period, dict) else None),
        }

    def _key_present(self, account_id: str) -> bool:
        return bool(self._stored_key(account_id).strip())

    def _stored_key(self, account_id: str) -> str:
        doc = read_accounts(self.ctx.accounts_path())
        raw = doc.get("accounts")
        if not isinstance(raw, list):
            return ""
        for item in raw:
            if isinstance(item, dict) and item.get("id") == account_id:
                key = item.get("key")
                return key if isinstance(key, str) else ""
        return ""

    def key_of(self, account_id: str) -> str:
        """Só para a leitura do consumo, em `api.cursor.com`: conta de outro provedor devolve vazio."""
        if self.provider_of(account_id) != "cursor":
            return ""
        return self._stored_key(account_id)

    def _set_key(
        self,
        account_id: str,
        key: str,
        *,
        name: str | None = None,
        email: str | None = None,
    ) -> str | None:
        path = self.ctx.accounts_path()
        with accounts_lock(path):
            doc = read_accounts(path)
            raw = doc.get("accounts")
            accounts = [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
            found = False
            for item in accounts:
                if item.get("id") == account_id:
                    item["key"] = key
                    if name:
                        item["name"] = name
                    if email and not item.get("email"):
                        item["email"] = email
                    found = True
            if not found:
                return "missing"
            active = doc.get("active") if isinstance(doc.get("active"), str) else None
            write_accounts(path, accounts, active)
        forget = getattr(self.ctx.usage, "forget", None)
        if callable(forget):
            forget(account_id)
        return None

    def profile_label(self) -> str | None:
        active = self.ctx.own_account()
        if not active:
            return None
        return f"browser/{active}"
