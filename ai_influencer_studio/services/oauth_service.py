import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib import error, parse, request


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TOKEN_STORE_PATH = PROJECT_ROOT / "token_store.json"
TOKEN_STORE_PATH_ENV = "OAUTH_TOKEN_STORE_PATH"


PLATFORM_META: dict[str, dict[str, Any]] = {
    "weibo": {
        "display_name": "微博",
        "authorize_url_default": "https://api.weibo.com/oauth2/authorize",
        "token_url_default": "https://api.weibo.com/oauth2/access_token",
        "refresh_url_default": "https://api.weibo.com/oauth2/access_token",
        "client_id_envs": ["WEIBO_APP_KEY", "WEIBO_OAUTH_CLIENT_ID"],
        "client_secret_envs": ["WEIBO_APP_SECRET", "WEIBO_OAUTH_CLIENT_SECRET"],
        "redirect_uri_env": "WEIBO_OAUTH_REDIRECT_URI",
        "scope_env": "WEIBO_OAUTH_SCOPE",
        "authorize_url_env": "WEIBO_OAUTH_AUTHORIZE_URL",
        "token_url_env": "WEIBO_OAUTH_TOKEN_URL",
        "refresh_url_env": "WEIBO_OAUTH_REFRESH_URL",
        "client_id_field_env": "WEIBO_OAUTH_CLIENT_ID_FIELD",
        "client_secret_field_env": "WEIBO_OAUTH_CLIENT_SECRET_FIELD",
        "supports_refresh": True,
    },
    "xhs": {
        "display_name": "小红书",
        "authorize_url_default": "",
        "token_url_default": "",
        "refresh_url_default": "",
        "client_id_envs": ["XHS_APP_KEY", "XHS_OAUTH_CLIENT_ID"],
        "client_secret_envs": ["XHS_APP_SECRET", "XHS_OAUTH_CLIENT_SECRET"],
        "redirect_uri_env": "XHS_OAUTH_REDIRECT_URI",
        "scope_env": "XHS_OAUTH_SCOPE",
        "authorize_url_env": "XHS_OAUTH_AUTHORIZE_URL",
        "token_url_env": "XHS_OAUTH_TOKEN_URL",
        "refresh_url_env": "XHS_OAUTH_REFRESH_URL",
        "client_id_field_env": "XHS_OAUTH_CLIENT_ID_FIELD",
        "client_secret_field_env": "XHS_OAUTH_CLIENT_SECRET_FIELD",
        "supports_refresh": True,
    },
}


def list_oauth_platforms() -> list[str]:
    return list(PLATFORM_META.keys())


def get_platform_display_name(platform: str) -> str:
    return PLATFORM_META.get(platform, {}).get("display_name", platform)


def get_token_store_path() -> Path:
    configured = os.getenv(TOKEN_STORE_PATH_ENV, "").strip()
    if configured:
        return Path(configured).expanduser()
    return DEFAULT_TOKEN_STORE_PATH


def load_token_store() -> dict[str, Any]:
    path = get_token_store_path()
    if not path.exists():
        return {"platforms": {}}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"platforms": {}}


def save_token_store(data: dict[str, Any]) -> None:
    path = get_token_store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": _utc_now().isoformat(),
        "platforms": data.get("platforms", {}),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def has_required_oauth_config(platform: str) -> dict[str, Any]:
    config = _resolve_platform_config(platform)
    missing: list[str] = []
    if not config["client_id"]:
        missing.append("client_id")
    if not config["client_secret"]:
        missing.append("client_secret")
    if not config["redirect_uri"]:
        missing.append("redirect_uri")
    if not config["authorize_url"]:
        missing.append("authorize_url")
    if not config["token_url"]:
        missing.append("token_url")
    return {"ok": not missing, "missing": missing, "config": config}


def build_authorize_url(platform: str, state: str | None = None) -> dict[str, Any]:
    readiness = has_required_oauth_config(platform)
    config = readiness["config"]
    if not readiness["ok"]:
        return {
            "ok": False,
            "error": f"{get_platform_display_name(platform)} OAuth 配置不完整",
            "missing": readiness["missing"],
            "authorize_url": "",
        }

    actual_state = state or secrets.token_urlsafe(12)
    query = {
        "client_id": config["client_id"],
        "response_type": "code",
        "redirect_uri": config["redirect_uri"],
        "state": actual_state,
    }
    if config["scope"]:
        query["scope"] = config["scope"]
    authorize_url = f"{config['authorize_url']}?{parse.urlencode(query)}"
    return {"ok": True, "authorize_url": authorize_url, "state": actual_state}


def exchange_code_for_token(platform: str, code: str) -> dict[str, Any]:
    if not code.strip():
        return {"ok": False, "error": "授权码为空"}

    readiness = has_required_oauth_config(platform)
    config = readiness["config"]
    if not readiness["ok"]:
        return {
            "ok": False,
            "error": f"{get_platform_display_name(platform)} OAuth 配置不完整",
            "missing": readiness["missing"],
        }

    payload = {
        config["client_id_field"]: config["client_id"],
        config["client_secret_field"]: config["client_secret"],
        "grant_type": "authorization_code",
        "code": code.strip(),
        "redirect_uri": config["redirect_uri"],
    }
    ok, response_data = _post_form(config["token_url"], payload)
    if not ok:
        return {"ok": False, "error": "token 交换失败", "details": response_data}

    normalized = _normalize_token_response(response_data)
    _upsert_platform_token(platform, normalized)
    return {"ok": True, "platform": platform, "token": normalized, "raw": response_data}


def refresh_access_token(platform: str) -> dict[str, Any]:
    config = _resolve_platform_config(platform)
    if not config["supports_refresh"]:
        return {"ok": False, "error": f"{get_platform_display_name(platform)} 当前未启用 refresh"}
    if not config["refresh_url"]:
        return {"ok": False, "error": "未配置 refresh_url"}

    store = load_token_store()
    platform_token = store.get("platforms", {}).get(platform, {})
    refresh_token = (platform_token or {}).get("refresh_token", "")
    if not refresh_token:
        return {"ok": False, "error": "未找到 refresh_token，请重新授权"}

    payload = {
        config["client_id_field"]: config["client_id"],
        config["client_secret_field"]: config["client_secret"],
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }
    ok, response_data = _post_form(config["refresh_url"], payload)
    if not ok:
        return {"ok": False, "error": "refresh 失败", "details": response_data}

    normalized = _normalize_token_response(response_data, fallback_refresh_token=refresh_token)
    _upsert_platform_token(platform, normalized)
    return {"ok": True, "platform": platform, "token": normalized, "raw": response_data}


def ensure_platform_access_token(platform: str, auto_refresh: bool = True) -> dict[str, Any]:
    store = load_token_store()
    platform_token = store.get("platforms", {}).get(platform, {})
    access_token = (platform_token or {}).get("access_token", "")
    expires_at = _parse_datetime((platform_token or {}).get("expires_at"))

    if access_token and expires_at and expires_at > _utc_now() + timedelta(seconds=30):
        return {"ok": True, "access_token": access_token, "source": "token_store"}

    if access_token and not expires_at:
        return {"ok": True, "access_token": access_token, "source": "token_store_no_expiry"}

    if auto_refresh:
        refreshed = refresh_access_token(platform)
        if refreshed.get("ok"):
            token = refreshed.get("token", {}).get("access_token", "")
            if token:
                return {"ok": True, "access_token": token, "source": "token_store_refresh"}
        return {
            "ok": False,
            "error": "access_token 不可用且 refresh 失败，请重新 OAuth 授权",
            "details": refreshed,
        }

    return {"ok": False, "error": "token_store 中无可用 access_token"}


def get_oauth_status(platform: str) -> dict[str, Any]:
    readiness = has_required_oauth_config(platform)
    store = load_token_store()
    platform_token = store.get("platforms", {}).get(platform, {})
    expires_at_raw = (platform_token or {}).get("expires_at")
    expires_at = _parse_datetime(expires_at_raw)
    now = _utc_now()
    is_expired = bool(expires_at and expires_at <= now)
    has_access = bool((platform_token or {}).get("access_token"))
    has_refresh = bool((platform_token or {}).get("refresh_token"))

    return {
        "platform": platform,
        "display_name": get_platform_display_name(platform),
        "config_ready": readiness["ok"],
        "missing_config": readiness["missing"],
        "has_access_token": has_access,
        "has_refresh_token": has_refresh,
        "expires_at": expires_at_raw,
        "is_expired": is_expired,
        "token_store_path": str(get_token_store_path()),
    }


def _resolve_platform_config(platform: str) -> dict[str, Any]:
    if platform not in PLATFORM_META:
        raise ValueError(f"Unsupported platform: {platform}")
    meta = PLATFORM_META[platform]

    client_id = _first_non_empty(*meta["client_id_envs"])
    client_secret = _first_non_empty(*meta["client_secret_envs"])
    redirect_uri = os.getenv(meta["redirect_uri_env"], f"http://127.0.0.1:8787/callback/{platform}").strip()
    scope = os.getenv(meta["scope_env"], "").strip()
    authorize_url = os.getenv(meta["authorize_url_env"], meta["authorize_url_default"]).strip()
    token_url = os.getenv(meta["token_url_env"], meta["token_url_default"]).strip()
    refresh_url = os.getenv(meta["refresh_url_env"], meta["refresh_url_default"] or token_url).strip()

    return {
        "platform": platform,
        "display_name": meta["display_name"],
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "scope": scope,
        "authorize_url": authorize_url,
        "token_url": token_url,
        "refresh_url": refresh_url,
        "client_id_field": os.getenv(meta["client_id_field_env"], "client_id").strip() or "client_id",
        "client_secret_field": os.getenv(meta["client_secret_field_env"], "client_secret").strip() or "client_secret",
        "supports_refresh": bool(meta.get("supports_refresh", True)),
    }


def _post_form(url: str, payload: dict[str, Any]) -> tuple[bool, Any]:
    data = parse.urlencode(payload).encode("utf-8")
    req = request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return True, json.loads(raw)
            except json.JSONDecodeError:
                return True, {"raw": raw}
    except error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return False, {"http_status": exc.code, "error": parsed}
    except Exception as exc:
        return False, {"error": str(exc)}


def _normalize_token_response(response_data: dict[str, Any], fallback_refresh_token: str = "") -> dict[str, Any]:
    access_token = str(response_data.get("access_token", "")).strip()
    refresh_token = str(response_data.get("refresh_token", "")).strip() or fallback_refresh_token

    expires_in_raw = response_data.get("expires_in", 0)
    try:
        expires_in = int(expires_in_raw or 0)
    except Exception:
        expires_in = 0
    expires_at = (_utc_now() + timedelta(seconds=expires_in)).isoformat() if expires_in > 0 else ""

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_in": expires_in,
        "expires_at": expires_at,
        "obtained_at": _utc_now().isoformat(),
    }


def _upsert_platform_token(platform: str, token: dict[str, Any]) -> None:
    store = load_token_store()
    platforms = store.setdefault("platforms", {})
    existing = platforms.get(platform, {})
    merged = {**existing, **token}
    platforms[platform] = merged
    save_token_store(store)


def _first_non_empty(*keys: str) -> str:
    for key in keys:
        value = os.getenv(key, "").strip()
        if value:
            return value
    return ""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except Exception:
        return None
