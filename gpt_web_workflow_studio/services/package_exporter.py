import json
import re
from datetime import datetime
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
PACKAGES_DIR = BASE_DIR / "packages"
WINDOWS_ILLEGAL_CHARS = r'[<>:"/\\|?*\x00-\x1F]'


def export_package(
    package_data: dict,
    character: dict,
    trend_input: dict,
    review_result: dict,
    raw_response_text: str,
    uploaded_images: list | None = None,
) -> str:
    PACKAGES_DIR.mkdir(parents=True, exist_ok=True)
    export_dir = _build_export_dir(character, trend_input)
    export_dir.mkdir(parents=True, exist_ok=False)

    meta = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "character_id": character.get("character_id"),
        "character_name": character.get("name"),
        "trend_input": trend_input,
        "target_platform": trend_input.get("target_platform"),
        "content_direction": trend_input.get("content_direction"),
        "workflow_mode": "web_chatgpt_manual_collab",
    }

    _write_json(export_dir / "meta.json", meta)
    _write_text(export_dir / "xhs_title_options.txt", "\n".join(package_data.get("xhs", {}).get("title_options", [])))
    _write_text(export_dir / "xhs_body.txt", package_data.get("xhs", {}).get("body", ""))
    _write_text(export_dir / "weibo_body.txt", package_data.get("weibo", {}).get("body", ""))
    _write_text(export_dir / "douyin_script.txt", _format_douyin(package_data))
    _write_text(export_dir / "hashtags.txt", _format_hashtags(package_data))
    _write_text(export_dir / "image_prompt_cn.txt", package_data.get("image", {}).get("scene_prompt_cn", ""))
    _write_text(export_dir / "image_prompt_en.txt", package_data.get("image", {}).get("scene_prompt_en", ""))
    _write_text(export_dir / "negative_prompt.txt", _format_negative_prompt(package_data))
    _write_text(export_dir / "ai_disclaimer.txt", character.get("ai_disclaimer", ""))
    _write_json(export_dir / "identity_snapshot.json", character.get("identity", {}))
    _write_json(export_dir / "reference_gallery_snapshot.json", character.get("reference_gallery", {}))
    _write_text(export_dir / "web_raw_response.txt", raw_response_text or "")
    _write_json(export_dir / "review_result.json", review_result)
    _write_json(
        export_dir / "publish_status.json",
        {
            "xhs": "未发布",
            "weibo": "未发布",
            "douyin": "未发布",
        },
    )
    _export_uploaded_images(export_dir, uploaded_images or [])

    return str(export_dir)


def _build_export_dir(character: dict, trend_input: dict) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    character_id = _sanitize_filename(character.get("character_id", "CHAR000"))
    character_name = _sanitize_filename(character.get("name", "未命名角色"))
    keyword = _sanitize_filename(_extract_keyword(trend_input.get("trend_title", "未命名热点")))
    folder_name = f"{timestamp}_{character_id}_{character_name}_{keyword}"
    export_dir = PACKAGES_DIR / folder_name

    if not export_dir.exists():
        return export_dir

    index = 2
    while True:
        candidate = PACKAGES_DIR / f"{folder_name}_{index}"
        if not candidate.exists():
            return candidate
        index += 1


def _extract_keyword(title: str) -> str:
    compact_title = re.sub(r"\s+", "", title or "未命名热点")
    return compact_title[:24] or "未命名热点"


def _sanitize_filename(value: str) -> str:
    sanitized = re.sub(WINDOWS_ILLEGAL_CHARS, "_", value)
    sanitized = sanitized.strip().strip(".")
    return sanitized or "未命名"


def _write_text(path: Path, content: str) -> None:
    path.write_text(content or "", encoding="utf-8")


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _format_douyin(package_data: dict) -> str:
    douyin = package_data.get("douyin", {})
    return f"封面标题：{douyin.get('cover_title', '')}\n\n脚本：\n{douyin.get('script', '')}"


def _format_hashtags(package_data: dict) -> str:
    xhs_tags = package_data.get("xhs", {}).get("hashtags", [])
    weibo_tags = package_data.get("weibo", {}).get("hashtags", [])
    douyin_tags = package_data.get("douyin", {}).get("hashtags", [])

    return "\n".join(
        [
            "小红书：" + " ".join(f"#{tag.lstrip('#')}" for tag in xhs_tags),
            "微博：" + " ".join(f"#{tag.lstrip('#')}" for tag in weibo_tags),
            "抖音：" + " ".join(f"#{tag.lstrip('#')}" for tag in douyin_tags),
        ]
    )


def _format_negative_prompt(package_data: dict) -> str:
    image = package_data.get("image", {})
    return "\n\n".join(
        [
            "中文负面提示词：",
            image.get("negative_prompt_cn", ""),
            "English negative prompt:",
            image.get("negative_prompt_en", ""),
        ]
    )


def _export_uploaded_images(export_dir: Path, uploaded_images: list) -> None:
    if not uploaded_images:
        return

    image_dir = export_dir / "images"
    image_dir.mkdir(parents=True, exist_ok=True)
    saved_files: list[str] = []

    for index, image in enumerate(uploaded_images, start=1):
        original_name = getattr(image, "name", f"image_{index}.png")
        suffix = Path(original_name).suffix or ".png"
        safe_name = _sanitize_filename(Path(original_name).stem) + suffix
        file_name = f"{index:02d}_{safe_name}"
        (image_dir / file_name).write_bytes(image.getvalue())
        saved_files.append(file_name)

    _write_json(export_dir / "images_manifest.json", {"files": saved_files})
