"""Lista de modelos da conta. O domínio não vê a chave nem esta escolha."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

MODELS_URL = "https://api.cursor.com/v1/models"

OpenUrl = Callable[..., object]
ListModels = Callable[[str], "list[ModelOption] | None"]


class ModelValue:
    def __init__(self, value: str, display_name: str) -> None:
        self.value = value
        self.display_name = display_name


class ModelParam:
    def __init__(self, param_id: str, display_name: str, values: tuple[ModelValue, ...]) -> None:
        self.id = param_id
        self.display_name = display_name
        self.values = values


class ModelOption:
    def __init__(
        self,
        model_id: str,
        display_name: str,
        parameters: tuple[ModelParam, ...],
        defaults: dict[str, str],
    ) -> None:
        self.id = model_id
        self.display_name = display_name
        self.parameters = parameters
        self.defaults = defaults


class ModelChoice:
    def __init__(self, model_id: str | None, params: tuple[tuple[str, str], ...]) -> None:
        self.model_id = model_id
        self.params = params

    def for_run(self) -> str | dict[str, object]:
        if self.model_id is None:
            return "auto"
        payload: dict[str, object] = {"id": self.model_id}
        if self.params:
            payload["params"] = [{"id": key, "value": value} for key, value in self.params]
        return payload


def default_model_path(key_path: Path) -> Path:
    return key_path.with_name("model.json")


def load_choice(path: Path) -> ModelChoice:
    if not path.is_file():
        return ModelChoice(None, ())
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return ModelChoice(None, ())
    if not isinstance(data, dict):
        return ModelChoice(None, ())
    model_id = data.get("id")
    if not isinstance(model_id, str) or model_id.strip() in {"", "auto"}:
        return ModelChoice(None, ())
    params: list[tuple[str, str]] = []
    raw_params = data.get("params")
    if isinstance(raw_params, list):
        for item in raw_params:
            if not isinstance(item, dict):
                continue
            key = item.get("id")
            value = item.get("value")
            if isinstance(key, str) and isinstance(value, str) and key and value:
                params.append((key, value))
    return ModelChoice(model_id.strip(), tuple(params))


def save_choice(path: Path, choice: ModelChoice) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if choice.model_id is None:
        payload: dict[str, object] = {"id": "auto"}
    else:
        payload = {
            "id": choice.model_id,
            "params": [{"id": key, "value": value} for key, value in choice.params],
        }
    raw = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    temporary = path.with_suffix(".json.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(descriptor, raw)
    finally:
        os.close(descriptor)
    os.chmod(temporary, 0o600)
    temporary.replace(path)
    os.chmod(path, 0o600)


def forget_choice(path: Path) -> None:
    if path.is_file():
        path.unlink()


def models_document(models: list[ModelOption], choice: ModelChoice, failed: bool) -> dict[str, object]:
    return {
        "failed": failed,
        "models": [
            {
                "id": model.id,
                "displayName": model.display_name,
                "parameters": [
                    {
                        "id": param.id,
                        "displayName": param.display_name,
                        "defaultValue": model.defaults.get(param.id, param.values[0].value),
                        "values": [
                            {"value": item.value, "displayName": item.display_name}
                            for item in param.values
                        ],
                    }
                    for param in model.parameters
                ],
            }
            for model in models
        ],
        "choice": {
            "id": choice.model_id or "auto",
            "params": [{"id": key, "value": value} for key, value in choice.params],
        },
    }


def choice_from_body(data: object, models: list[ModelOption]) -> ModelChoice | None:
    if not isinstance(data, dict):
        return None
    raw = data.get("id", "auto")
    if not isinstance(raw, str) or raw.strip() in {"", "auto"}:
        return ModelChoice(None, ())
    model = next((item for item in models if item.id == raw.strip()), None)
    if model is None:
        return None
    incoming: dict[str, str] = {}
    raw_params = data.get("params")
    if isinstance(raw_params, list):
        for item in raw_params:
            if not isinstance(item, dict):
                continue
            key = item.get("id")
            value = item.get("value")
            if isinstance(key, str) and isinstance(value, str):
                incoming[key] = value
    params: list[tuple[str, str]] = []
    for param in model.parameters:
        value = incoming.get(param.id, model.defaults.get(param.id, param.values[0].value))
        if value not in {item.value for item in param.values}:
            return None
        params.append((param.id, value))
    return ModelChoice(model.id, tuple(params))


def choice_from_form(form: dict[str, str], models: list[ModelOption]) -> ModelChoice | None:
    raw = form.get("modelo", "auto")
    if raw == "auto":
        return ModelChoice(None, ())
    for index, model in enumerate(models):
        if model.id != raw:
            continue
        params: list[tuple[str, str]] = []
        for offset, param in enumerate(model.parameters):
            value = form.get(f"p-{index}-{offset}", "")
            allowed = {item.value for item in param.values}
            if value not in allowed:
                return None
            params.append((param.id, value))
        return ModelChoice(model.id, tuple(params))
    return None


def describe(choice: ModelChoice, models: list[ModelOption]) -> str:
    if choice.model_id is None:
        return "Auto, o padrão da conta"
    model = next((item for item in models if item.id == choice.model_id), None)
    if model is None:
        return choice.model_id
    parts = [model.display_name]
    labels = {param.id: param for param in model.parameters}
    for key, value in choice.params:
        param = labels.get(key)
        if param is None:
            continue
        shown = next((item.display_name for item in param.values if item.value == value), value)
        parts.append(f"{param.display_name}: {shown}")
    return ". ".join(parts)


def fetch_models(secret: str, open_url: OpenUrl | None = None) -> list[ModelOption] | None:
    listed = _from_sdk(secret)
    if listed is not None:
        return listed
    return _from_http(secret, open_url)


def _from_sdk(secret: str) -> list[ModelOption] | None:
    try:
        from cursor_sdk import Cursor
    except ImportError:
        return None
    try:
        raw = Cursor.models.list(api_key=secret)
    except Exception:
        return None
    return _normalize(raw)


def _from_http(secret: str, open_url: OpenUrl | None) -> list[ModelOption] | None:
    opener = open_url or urllib.request.urlopen
    request = urllib.request.Request(
        MODELS_URL,
        headers={"Accept": "application/json", "Authorization": f"Bearer {secret}"},
        method="GET",
    )
    try:
        with opener(request, timeout=10) as response:
            status = int(getattr(response, "status", 200))
            raw = response.read()
    except urllib.error.HTTPError:
        return None
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    if status != 200:
        return None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    return _normalize(payload)


def _normalize(raw: object) -> list[ModelOption] | None:
    items = _items(raw)
    if items is None:
        return None
    options: list[ModelOption] = []
    for item in items:
        option = _option(item)
        if option is not None:
            options.append(option)
    return options


def _items(raw: object) -> list[object] | None:
    if isinstance(raw, dict):
        found = raw.get("items")
        if isinstance(found, list):
            return found
        return None
    if isinstance(raw, (list, tuple)):
        return list(raw)
    found = getattr(raw, "items", None)
    if isinstance(found, (list, tuple)):
        return list(found)
    try:
        return list(raw)  # type: ignore[arg-type]
    except TypeError:
        return None


def _option(item: object) -> ModelOption | None:
    model_id = _text(item, "id")
    if model_id is None:
        return None
    display = _text(item, "display_name", "displayName") or model_id
    parameters = tuple(
        param
        for raw in _seq(item, "parameters")
        if (param := _param(raw)) is not None
    )
    defaults = _defaults(item, parameters)
    return ModelOption(model_id, display, parameters, defaults)


def _param(item: object) -> ModelParam | None:
    param_id = _text(item, "id")
    if param_id is None:
        return None
    display = _text(item, "display_name", "displayName") or param_id
    values = tuple(
        value
        for raw in _seq(item, "values")
        if (value := _value(raw)) is not None
    )
    if not values:
        return None
    return ModelParam(param_id, display, values)


def _value(item: object) -> ModelValue | None:
    value = _text(item, "value")
    if value is None:
        return None
    display = _text(item, "display_name", "displayName") or value
    return ModelValue(value, display)


def _defaults(item: object, parameters: tuple[ModelParam, ...]) -> dict[str, str]:
    chosen: dict[str, str] = {}
    for variant in _seq(item, "variants"):
        if not _flag(variant, "is_default", "isDefault"):
            continue
        for raw in _seq(variant, "params"):
            key = _text(raw, "id")
            value = _text(raw, "value")
            if key and value:
                chosen[key] = value
        break
    for param in parameters:
        if param.id not in chosen:
            chosen[param.id] = param.values[0].value
    return chosen


def _seq(item: object, name: str) -> list[object]:
    if isinstance(item, dict):
        found = item.get(name)
    else:
        found = getattr(item, name, None)
    if isinstance(found, (list, tuple)):
        return list(found)
    return []


def _text(item: object, *names: str) -> str | None:
    for name in names:
        if isinstance(item, dict):
            found = item.get(name)
        else:
            found = getattr(item, name, None)
        if isinstance(found, str) and found.strip():
            return found.strip()
    return None


def _flag(item: object, *names: str) -> bool:
    for name in names:
        if isinstance(item, dict):
            found = item.get(name)
        else:
            found = getattr(item, name, None)
        if found is True:
            return True
    return False
