from pathlib import Path

import pytest

from workspace_agent.core.domain import Folder, Scope

# Credencial interna fixa nos testes: os auxiliares a mandam em `Authorization: Bearer`.
CREDENTIAL = "wsi_credencial-de-teste"


@pytest.fixture(autouse=True)
def _no_real_code_oss(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nenhum teste acha o Electron compilado desta máquina por acaso."""
    empty: Path = tmp_path_factory.mktemp("sem-code-oss")
    monkeypatch.setenv("WORKSPACE_AGENT_CODE_OSS", str(empty))


@pytest.fixture(autouse=True)
def _known_credential(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("workspace_agent.core.spaces.new_credential", lambda: CREDENTIAL)
    monkeypatch.delenv("WORKSPACE_AGENT_CREDENTIAL", raising=False)
    monkeypatch.delenv("WORKSPACE_AGENT_ESPACO", raising=False)


@pytest.fixture(autouse=True)
def _no_real_guide(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """O guia em teste nunca abre a 8765, nunca sobe processo de verdade e nunca roda o cloudflared."""

    def refused(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("processo de verdade em teste")

    monkeypatch.setattr("workspace_agent.machine.guide.HOME_BIND", ("127.0.0.1", 0))
    monkeypatch.setattr("workspace_agent.machine.guide.spawn_guide", refused)
    monkeypatch.setattr("workspace_agent.machine.guide.spawn_runtime", refused)
    monkeypatch.setattr("workspace_agent.machine.guide.open_cloudflared", refused)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("config")))


@pytest.fixture(autouse=True)
def _no_real_open_vsx(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nenhum teste fala com o Open VSX de verdade: o cliente real recusa. Quem precisa de galeria injeta a sua."""
    from workspace_agent.tools.gallery import UNREACHABLE, ExtensionRefused, OpenVsxClient

    def refused(self: OpenVsxClient, url: str) -> bytes:
        raise ExtensionRefused(UNREACHABLE)

    monkeypatch.setattr(OpenVsxClient, "get_bytes", refused)


def space_scope(*folders: Folder, name: str | None = None, account: str = "", space_id: str = "") -> Scope:
    """O escopo de um espaço nos testes de `Runs`: o nome é o da raiz principal se não vier outro."""
    shown = name if name is not None else (folders[0].name if folders else "")
    return Scope(space_id, shown, account, tuple(folders))


def saved_text(root: Path) -> str:
    """Tudo o que o espaço gravou das conversas: o índice `conversations.json` e o arquivo de cada uma."""
    parts = [root / "conversations.json", *sorted((root / "conversations").glob("*.json"))]
    return "\n".join(path.read_text(encoding="utf-8") for path in parts if path.is_file())


def saved_records(root: Path) -> list[dict[str, object]]:
    """Os registros do índice com o fio de cada conversa em `thread`, venha do arquivo dela ou inline."""
    from workspace_agent.core.copy_store import read_conversations

    return read_conversations(root / "conversations.json")


def with_credential(raw: bytes) -> bytes:
    """O pedido da janela leva a credencial interna; pedido que já traz `Authorization` fica igual."""
    head, sep, body = raw.partition(b"\r\n\r\n")
    if b"\r\nAuthorization:" in head:
        return raw
    line, _, rest = head.partition(b"\r\n")
    return line + b"\r\nAuthorization: Bearer " + CREDENTIAL.encode() + (b"\r\n" + rest if rest else b"") + sep + body


def phone_gateway(running, phone_path: Path | None = None):
    """Uma escuta da casa em 127.0.0.1, porta 0, diante das rotas do celular deste runtime.

    O runtime não abre a escuta da casa: em produção o guia a abre e encaminha a `/celular/<rota>`.
    Os testes do contrato do celular montam aqui a mesma escuta sobre as rotas do runtime, com o
    segredo do arquivo, e `stop` a fecha.
    """
    from workspace_agent.space.http import HomeListener
    from workspace_agent.network.phone import load_phone

    phone = running.listener.phone if phone_path is None else load_phone(phone_path)
    phone.ensure()
    running.listener.phone.secret = phone.secret
    home = HomeListener(phone, ("127.0.0.1", 0), running.listener.phone_routes.route, running.listener.journal)
    home.serve()
    running.home = home
    return running


def space_args(
    tmp_path: Path, *, account: str | None = None, folder: str = "repo", path: Path | None = None, name: str = "workspace-teste"
) -> dict[str, object]:
    """Os argumentos de `start` para um espaço em `tmp_path/dados`: a conta é a ativa do arquivo de chave, se houver."""
    from workspace_agent.core.copy_store import existing_active_id
    from workspace_agent.core.spaces import create_space, list_spaces

    machine = tmp_path
    if account is None:
        account = ""
        for filename in ("platform-key.json", "accounts.json"):
            if (tmp_path / filename).is_file():
                account = existing_active_id(tmp_path / filename) or ""
                break
    account = account or "ana"
    disk = path if path is not None else tmp_path / "disco" / folder
    disk.mkdir(parents=True, exist_ok=True)
    found = next(iter(list_spaces(machine)), None)
    if found is None:
        found, error = create_space(machine, name, account, (Folder(folder, str(disk)),))
        assert error is None and found is not None
    return {"space": found.id, "data_root": machine}


@pytest.fixture(autouse=True)
def _no_real_github(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nenhum teste procura versão no GitHub de verdade: quem precisa injeta a resposta."""
    from workspace_agent.machine import updates

    def refused(_url: str) -> bytes:
        raise updates.SearchFailed(updates.OFFLINE)

    monkeypatch.setattr(updates, "fetch", refused)
