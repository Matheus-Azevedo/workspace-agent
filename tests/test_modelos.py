from conftest import space_args
import json
from pathlib import Path

from workspace_agent.__main__ import start, stop
from workspace_agent.accounts.keys import write_key
from workspace_agent.agent.models import ModelOption, ModelParam, ModelValue
from workspace_agent.agent.run_types import Opened
from conftest import with_credential


def _launch(_args: list[str]) -> None:
    return None


def _grok() -> ModelOption:
    return ModelOption(
        "grok-4.7",
        "Grok 4.7",
        (
            ModelParam(
                "effort",
                "Effort",
                (
                    ModelValue("low", "Low"),
                    ModelValue("medium", "Medium"),
                    ModelValue("high", "High"),
                ),
            ),
        ),
        {"effort": "medium"},
    )


def _up(tmp_path: Path, models: list[ModelOption] | None, calls: list[str]):
    def list_models(secret: str) -> list[ModelOption] | None:
        calls.append(secret)
        return models

    write_key(tmp_path / "accounts.json", "chave-da-conta-123456", "Ana", None)
    return start(
        launch=_launch,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        **space_args(tmp_path),
        pick=lambda: None,
        key_path=tmp_path / "accounts.json",
        phone_path=tmp_path / "phone-secret.json",
        list_models=list_models,
    )


def _exchange(host: str, port: int, raw: bytes) -> str:
    import socket

    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(with_credential(raw))
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    _head, _, body = data.partition(b"\r\n\r\n")
    return body.decode("utf-8")


def _get(host: str, port: int) -> str:
    raw = b"GET /editor/configuracoes HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
    return _exchange(host, port, raw)


def _phone(
    host: str,
    port: int,
    method: str,
    path: str,
    secret: str,
    payload: dict[str, object] | None = None,
) -> tuple[int, str]:
    import socket

    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    length = f"Content-Length: {len(body)}\r\n" if payload is not None else ""
    raw = (
        f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        f"Authorization: Bearer {secret}\r\n{length}"
        "Connection: close\r\n\r\n"
    ).encode() + body
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(with_credential(raw))
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    head, _, text = data.partition(b"\r\n\r\n")
    status = int(head.split(b" ", 2)[1])
    return status, text.decode("utf-8")


def _post(host: str, port: int, path: str, form: str = "") -> str:
    payload = form.encode()
    raw = (
        f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        "Content-Type: application/x-www-form-urlencoded\r\n"
        f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
    ).encode() + payload
    return _exchange(host, port, raw)


def test_models_stay_hidden_without_account(tmp_path: Path) -> None:
    running = start(
        launch=_launch,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        **space_args(tmp_path),
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        list_models=lambda _secret: [_grok()],
    )
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    payload = json.loads(page)
    assert payload["detail"] is None
    assert "models" not in payload
    assert "crsr_" not in page


def test_window_does_not_offer_models(tmp_path: Path) -> None:
    calls: list[str] = []
    running = _up(tmp_path, [_grok()], calls)
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    payload = json.loads(page)
    assert payload["detail"]["name"] == "Ana"
    assert "chave-da-conta-123456" not in page
    assert "models" not in payload
    assert calls == []


def test_phone_reads_models_without_the_key(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import space_dir

    """As rotas do celular do runtime (o guia as alcança em `/celular/modelos`): a lista sem a chave."""
    from conftest import phone_gateway

    calls: list[str] = []
    running = phone_gateway(_up(tmp_path, [_grok()], calls))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _phone(running.home.host, running.home.port, "GET", "/modelos", secret)
    finally:
        stop(running)

    payload = json.loads(body)
    assert status == 200
    assert payload["models"][0]["displayName"] == "Grok 4.7"
    assert payload["models"][0]["parameters"][0]["displayName"] == "Effort"
    assert payload["choice"]["id"] == "auto"
    assert "chave-da-conta-123456" not in body
    assert calls == ["chave-da-conta-123456"]
    # A lista lida da conta fica em `modelos.json`, para o guia unir sem subir o runtime.
    stored = json.loads((space_dir(tmp_path, str(space_args(tmp_path)["space"])) / "modelos.json").read_text(encoding="utf-8"))
    assert [item["id"] for item in stored["models"]] == ["grok-4.7"]
    assert "chave-da-conta-123456" not in json.dumps(stored)


def test_chat_menu_lists_the_account_models(tmp_path: Path) -> None:
    import time

    calls: list[str] = []
    running = _up(tmp_path, [_grok()], calls)
    try:
        names: list[str] = []
        page = ""
        for _ in range(40):
            raw = b"GET /editor/chat HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
            page = _exchange(running.listener.host, running.listener.port, raw)
            names = [item["displayName"] for item in json.loads(page)["models"]]
            if "Grok 4.7" in names:
                break
            time.sleep(0.05)
    finally:
        stop(running)

    assert names == ["Auto", "Grok 4.7"]
    assert "chave-da-conta-123456" not in page
    assert calls == ["chave-da-conta-123456"]


# 3.11 — modelo do celular (D11): lista unida e escolha no guia, sem mexer no `model.json` dos espaços


def _option(model_id: str, name: str, *efforts: str) -> ModelOption:
    params = (ModelParam("effort", "Effort", tuple(ModelValue(item, item.title()) for item in efforts)),) if efforts else ()
    return ModelOption(model_id, name, params, {"effort": efforts[0]} if efforts else {})


AUTO = _option("auto", "Auto")
COMPOSER = _option("composer", "Composer")
GPT_X = _option("gpt-x", "GPT X", "low", "high")


def _models_of(machine: Path, space_id: str, *listed: ModelOption) -> None:
    from workspace_agent.agent.models import write_model_list
    from workspace_agent.core.spaces import space_dir

    write_model_list(space_dir(machine, space_id) / "modelos.json", list(listed))


def _editor_choice(machine: Path, space_id: str, model_id: str) -> Path:
    from workspace_agent.agent.models import ModelChoice, save_choice
    from workspace_agent.core.spaces import space_dir

    path = space_dir(machine, space_id) / "model.json"
    save_choice(path, ModelChoice(model_id, ()))
    return path


def _model_guide(tmp_path: Path, options: dict[str, dict[str, object]] | None = None):
    from test_espacos import _machine, _space
    from test_guia import _guide, _SpacePort, _Spawns

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    ports = {acme.id: _SpacePort("acme"), orion.id: _SpacePort("orion")}
    spawns = _Spawns(machine, ports, options=options)
    return machine, acme, orion, spawns, _guide(machine, spawns)


def test_modelo_sem_conta(tmp_path: Path) -> None:
    from test_espacos import _space
    from test_guia import _ask, _guide, _Spawns

    machine = tmp_path / "maquina"
    machine.mkdir()
    lonely = _space(machine, "workspace-solto", "carla", "solto")
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        assert _ask(guide, "GET", "/modelos") == (409, "Sem chave gravada, uma run local não começa.")
        assert _ask(guide, "POST", "/modelos", {"id": "auto"})[0] == 409
        # O espaço subiu sem janela uma vez e continua no ar para o pedido seguinte.
        assert spawns.calls == [lonely.id]
    finally:
        spawns.close()
        guide.stop()
    empty = tmp_path / "vazia"
    empty.mkdir()
    guide = _guide(empty)
    try:
        assert _ask(guide, "GET", "/modelos")[0] == 409
    finally:
        guide.stop()


def test_modelo_lista_para_o_celular(tmp_path: Path) -> None:
    from test_espacos import ANA_KEY, BIA_KEY
    from test_guia import _ask

    machine, acme, orion, spawns, guide = _model_guide(tmp_path)
    _models_of(machine, acme.id, AUTO, COMPOSER)
    _models_of(machine, orion.id, AUTO, COMPOSER, GPT_X)
    try:
        status, body = _ask(guide, "GET", "/modelos")
        assert status == 200
        payload = json.loads(body)
        assert [item["id"] for item in payload["models"]] == ["auto", "composer", "gpt-x"]
        assert payload["models"][2]["parameters"][0]["values"][1] == {"value": "high", "displayName": "High"}
        assert payload["choice"] == {"id": "auto", "params": []}
        assert payload["failed"] is False
        assert spawns.calls == []
        assert ANA_KEY not in body and BIA_KEY not in body
        stored = (machine / "espacos" / orion.id / "modelos.json").read_text(encoding="utf-8")
        assert "crsr_" not in stored
        assert (machine / "espacos" / orion.id / "modelos.json").stat().st_mode & 0o777 == 0o600
    finally:
        guide.stop()


def test_modelo_escolha_separada_do_editor(tmp_path: Path) -> None:
    from test_guia import _ask

    machine, acme, orion, spawns, guide = _model_guide(tmp_path)
    _models_of(machine, acme.id, AUTO, COMPOSER)
    _models_of(machine, orion.id, AUTO, COMPOSER, GPT_X)
    editor = _editor_choice(machine, orion.id, "composer")
    before = editor.read_bytes()
    try:
        assert _ask(guide, "POST", "/modelos", {"id": "gpt-x", "params": [{"id": "effort", "value": "high"}]}) == (
            200,
            '{"id": "gpt-x"}',
        )
        assert editor.read_bytes() == before
        assert not (machine / "espacos" / acme.id / "model.json").exists()
        payload = json.loads(_ask(guide, "GET", "/modelos")[1])
        assert payload["choice"] == {"id": "gpt-x", "params": [{"id": "effort", "value": "high"}]}
        assert json.loads((machine / "guia.json").read_text(encoding="utf-8"))["modelo"]["id"] == "gpt-x"
        assert _ask(guide, "POST", "/modelos", {"id": "modelo-que-nao-existe"}) == (400, "Esse modelo não está na lista.")
        assert spawns.calls == []
    finally:
        guide.stop()
    # O guia sobe de novo e a escolha do celular continua.
    from test_guia import _guide

    again = _guide(machine)
    try:
        assert json.loads(_ask(again, "GET", "/modelos")[1])["choice"]["id"] == "gpt-x"
    finally:
        again.stop()


def test_modelo_escolha_na_run(tmp_path: Path) -> None:
    from test_espacos import _close
    from test_guia import _ask
    from workspace_agent.core.copy_store import read_conversations

    options = {"workspace-orion": {"list_models": lambda _secret: [AUTO, COMPOSER, GPT_X]}}
    machine, acme, orion, spawns, guide = _model_guide(tmp_path, options)
    _models_of(machine, orion.id, AUTO, COMPOSER, GPT_X)
    _editor_choice(machine, orion.id, "composer")
    try:
        assert _ask(guide, "POST", "/modelos", {"id": "gpt-x", "params": [{"id": "effort", "value": "high"}]})[0] == 200
        status, body = _ask(guide, "POST", "/runs", {"folder": "workspace-orion", "prompt": "chat novo"})
        assert status == 201
        port = spawns.ports[orion.id]
        assert port.opened[0].model == {"id": "gpt-x", "params": [{"id": "effort", "value": "high"}]}  # type: ignore[attr-defined]
        _close(spawns.apps[orion.id])
        stored = read_conversations(machine / "espacos" / orion.id / "conversations.json")
        assert [(item["agentId"], item["model"]) for item in stored] == [(json.loads(body)["agentId"], "gpt-x")]
        assert stored[0]["modelParams"] == [{"id": "effort", "value": "high"}]
    finally:
        spawns.close()
        guide.stop()


def test_modelo_que_o_espaco_nao_tem(tmp_path: Path) -> None:
    from test_guia import _ask

    options = {"workspace-acme": {"list_models": lambda _secret: [AUTO, COMPOSER]}}
    machine, acme, orion, spawns, guide = _model_guide(tmp_path, options)
    _models_of(machine, acme.id, AUTO, COMPOSER)
    _models_of(machine, orion.id, AUTO, COMPOSER, GPT_X)
    _editor_choice(machine, acme.id, "composer")
    try:
        assert _ask(guide, "POST", "/modelos", {"id": "gpt-x"})[0] == 200
        status, _body = _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "chat novo"})
        assert status == 201
        assert spawns.ports[acme.id].opened[0].model == {"id": "composer"}  # type: ignore[attr-defined]
    finally:
        spawns.close()
        guide.stop()


def test_modelo_chat_existente_mantem(tmp_path: Path) -> None:
    from test_guia import _ask, _record

    options = {"workspace-acme": {"list_models": lambda _secret: [AUTO, COMPOSER, GPT_X]}}
    machine, acme, orion, spawns, guide = _model_guide(tmp_path, options)
    _models_of(machine, acme.id, AUTO, COMPOSER, GPT_X)
    _record(machine, acme.id, ("acme-agent-3", "nasceu com composer"))
    try:
        assert _ask(guide, "POST", "/modelos", {"id": "gpt-x", "params": [{"id": "effort", "value": "low"}]})[0] == 200
        status, _body = _ask(guide, "POST", "/runs/acme-agent-3", {"prompt": "continua"})
        assert status == 201
        resumed = spawns.ports[acme.id].resumed  # type: ignore[attr-defined]
        assert [request.model for request in resumed] == [{"id": "composer"}]
    finally:
        spawns.close()
        guide.stop()
