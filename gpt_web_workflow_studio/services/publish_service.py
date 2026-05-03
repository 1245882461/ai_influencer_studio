import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib import error, request

from services.oauth_service import ensure_platform_access_token, get_oauth_status


BASE_DIR = Path(__file__).resolve().parent.parent
PACKAGES_DIR = BASE_DIR / "packages"

PLATFORM_CONFIG: dict[str, dict[str, str | None]] = {
    "xhs": {
        "endpoint_env": "XHS_PUBLISH_ENDPOINT",
        "token_env": "XHS_API_TOKEN",
        "oauth_platform": "xhs",
    },
    "weibo": {
        "endpoint_env": "WEIBO_PUBLISH_ENDPOINT",
        "token_env": "WEIBO_API_TOKEN",
        "oauth_platform": "weibo",
    },
    "douyin": {
        "endpoint_env": "DOUYIN_PUBLISH_ENDPOINT",
        "token_env": "DOUYIN_API_TOKEN",
        "oauth_platform": None,
    },
}


def list_export_packages() -> list[Path]:
    if not PACKAGES_DIR.exists():
        return []
    return sorted([path for path in PACKAGES_DIR.iterdir() if path.is_dir()], reverse=True)


def auto_publish_from_package(package_dir: str | Path, dry_run_override: bool | None = None) -> dict[str, Any]:
    package_path = Path(package_dir)
    if not package_path.exists() or not package_path.is_dir():
        raise FileNotFoundError(f"Package directory not found: {package_path}")

    package_data = _read_package_data(package_path)
    dry_run = dry_run_override if dry_run_override is not None else _get_bool_env("PUBLISH_DRY_RUN", default=True)
    timeout_seconds = int(os.getenv("PUBLISH_TIMEOUT_SECONDS", "30"))

    result: dict[str, Any] = {
        "package_dir": str(package_path),
        "published_at": datetime.now().isoformat(timespec="seconds"),
        "dry_run": dry_run,
        "platforms": {},
    }
    new_status: dict[str, str] = {}

    for platform in ("xhs", "weibo", "douyin"):
        endpoint = os.getenv(str(PLATFORM_CONFIG[platform]["endpoint_env"]), "").strip()
        payload = _build_payload(platform, package_data)

        if dry_run:
            token_preview = _resolve_token_preview(platform)
            status = "模拟发布（未真实提交）"
            result["platforms"][platform] = {
                "status": status,
                "endpoint": endpoint or "",
                "has_token": token_preview.get("has_token", False),
                "token_source": token_preview.get("token_source", "none"),
                "notes": _build_platform_notes(platform, endpoint=endpoint, token_message=token_preview.get("message", "")),
                "payload_preview": payload,
            }
            new_status[platform] = status
            continue

        token_result = _resolve_token_for_publish(platform)
        if not endpoint or not token_result.get("ok"):
            status = "发布失败：缺少 endpoint 或 token"
            result["platforms"][platform] = {
                "status": status,
                "endpoint": endpoint or "",
                "has_token": bool(token_result.get("ok")),
                "token_source": token_result.get("token_source", "none"),
                "token_error": token_result.get("error", ""),
                "token_details": token_result.get("details", {}),
                "notes": _build_platform_notes(platform, endpoint=endpoint, token_message=token_result.get("error", "")),
            }
            new_status[platform] = status
            continue

        ok, response_data = _post_json(
            endpoint=endpoint,
            token=str(token_result["token"]),
            payload=payload,
            timeout_seconds=timeout_seconds,
        )
        status = "已发布" if ok else "发布失败"

        result["platforms"][platform] = {
            "status": status,
            "endpoint": endpoint,
            "has_token": True,
            "token_source": token_result.get("token_source", "unknown"),
            "notes": _build_platform_notes(platform, endpoint=endpoint, token_message=""),
            "response": response_data,
        }
        new_status[platform] = status

    _write_publish_status(package_path, new_status)
    _write_publish_result(package_path, result)
    return result


def _resolve_token_preview(platform: str) -> dict[str, Any]:
    env_token = os.getenv(str(PLATFORM_CONFIG[platform]["token_env"]), "").strip()
    if env_token:
        return {
            "has_token": True,
            "token_source": "env",
            "message": "使用 .env 中的 API token 进行发布。",
        }

    oauth_platform = PLATFORM_CONFIG[platform].get("oauth_platform")
    if not oauth_platform:
        return {
            "has_token": False,
            "token_source": "none",
            "message": "该平台当前未配置 OAuth token 自动管理，请手动填写 API token。",
        }

    oauth_status = get_oauth_status(str(oauth_platform))
    if oauth_status.get("has_access_token"):
        return {
            "has_token": True,
            "token_source": "token_store",
            "message": "检测到 token_store 中已有 OAuth access_token。",
        }

    return {
        "has_token": False,
        "token_source": "none",
        "message": "未检测到可用 token，可先执行 OAuth 授权或填写 .env token。",
    }


def _resolve_token_for_publish(platform: str) -> dict[str, Any]:
    env_token = os.getenv(str(PLATFORM_CONFIG[platform]["token_env"]), "").strip()
    if env_token:
        return {"ok": True, "token": env_token, "token_source": "env"}

    oauth_platform = PLATFORM_CONFIG[platform].get("oauth_platform")
    if not oauth_platform:
        return {
            "ok": False,
            "token_source": "none",
            "error": "该平台未配置 OAuth token 管理，且 .env token 为空。",
        }

    oauth_result = ensure_platform_access_token(str(oauth_platform), auto_refresh=True)
    if oauth_result.get("ok") and oauth_result.get("access_token"):
        return {
            "ok": True,
            "token": oauth_result["access_token"],
            "token_source": oauth_result.get("source", "token_store"),
        }

    return {
        "ok": False,
        "token_source": "token_store",
        "error": str(oauth_result.get("error", "OAuth token 不可用")),
        "details": oauth_result.get("details", {}),
    }


def _read_package_data(package_path: Path) -> dict[str, Any]:
    def read_text(name: str) -> str:
        path = package_path / name
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8").strip()

    def read_json(name: str) -> dict[str, Any]:
        path = package_path / name
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    return {
        "meta": read_json("meta.json"),
        "xhs_titles": read_text("xhs_title_options.txt").splitlines(),
        "xhs_body": read_text("xhs_body.txt"),
        "weibo_body": read_text("weibo_body.txt"),
        "douyin_script": read_text("douyin_script.txt"),
        "hashtags_text": read_text("hashtags.txt"),
        "image_prompt_cn": read_text("image_prompt_cn.txt"),
        "image_prompt_en": read_text("image_prompt_en.txt"),
        "negative_prompt": read_text("negative_prompt.txt"),
        "ai_disclaimer": read_text("ai_disclaimer.txt"),
    }


def _build_payload(platform: str, package_data: dict[str, Any]) -> dict[str, Any]:
    meta = package_data.get("meta", {})
    trend_title = meta.get("trend_input", {}).get("trend_title", "")
    trend_summary = meta.get("trend_input", {}).get("trend_summary", "")
    base_payload = {
        "character_id": meta.get("character_id", ""),
        "character_name": meta.get("character_name", ""),
        "trend_title": trend_title,
        "trend_summary": trend_summary,
        "ai_disclaimer": package_data.get("ai_disclaimer", ""),
    }

    if platform == "xhs":
        return {
            **base_payload,
            "title_options": package_data.get("xhs_titles", []),
            "body": package_data.get("xhs_body", ""),
            "hashtags": package_data.get("hashtags_text", ""),
        }
    if platform == "weibo":
        return {
            **base_payload,
            "body": package_data.get("weibo_body", ""),
            "hashtags": package_data.get("hashtags_text", ""),
        }
    return {
        **base_payload,
        "script": package_data.get("douyin_script", ""),
        "hashtags": package_data.get("hashtags_text", ""),
    }


def _build_platform_notes(platform: str, endpoint: str, token_message: str) -> list[str]:
    notes: list[str] = []
    if not endpoint:
        notes.append("未配置发布 endpoint。")

    if platform == "xhs":
        notes.append("小红书请先确认已开通“内容发布/笔记发布”能力，再进行自动发布。")
    elif platform == "douyin":
        notes.append("抖音个人账号通常不具备直接发布 API 能力，建议保持手动发布。")

    if token_message:
        notes.append(token_message)
    return notes


def _post_json(endpoint: str, token: str, payload: dict[str, Any], timeout_seconds: int) -> tuple[bool, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"Bearer {token}",
    }
    req = request.Request(endpoint, data=body, headers=headers, method="POST")
    try:
        with request.urlopen(req, timeout=timeout_seconds) as resp:
            content_type = resp.headers.get("Content-Type", "")
            raw = resp.read()
            if "application/json" in content_type:
                return True, json.loads(raw.decode("utf-8"))
            return True, raw.decode("utf-8", errors="replace")
    except error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        return False, {"http_status": exc.code, "error": raw}
    except Exception as exc:
        return False, {"error": str(exc)}


def _write_publish_status(package_path: Path, new_status: dict[str, str]) -> None:
    status_path = package_path / "publish_status.json"
    current = {"xhs": "未发布", "weibo": "未发布", "douyin": "未发布"}
    if status_path.exists():
        try:
            current.update(json.loads(status_path.read_text(encoding="utf-8")))
        except Exception:
            pass
    current.update(new_status)
    status_path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_publish_result(package_path: Path, result: dict[str, Any]) -> None:
    result_path = package_path / "publish_result.json"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_bool_env(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}
