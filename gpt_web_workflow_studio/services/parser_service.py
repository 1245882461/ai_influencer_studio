import json
import re

from pydantic import ValidationError

from schemas.content_schema import ContentPackage


def parse_content_package(raw_text: str) -> tuple[dict | None, dict | None]:
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return None, {"message": "你还没有粘贴网页返回内容。"}

    candidate = _extract_json_candidate(cleaned)
    if not candidate:
        return None, {"message": "没有检测到 JSON 对象。请粘贴完整内容。"}

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        return None, {"message": f"JSON 解析失败：{exc}"}

    try:
        if hasattr(ContentPackage, "model_validate"):
            validated = ContentPackage.model_validate(parsed)
            return validated.model_dump(), None
        validated = ContentPackage.parse_obj(parsed)
        return validated.dict(), None
    except ValidationError as exc:
        return None, {"message": f"JSON 结构不符合要求：{exc}"}


def _extract_json_candidate(text: str) -> str | None:
    fenced_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced_match:
        return fenced_match.group(1)

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    return text[start : end + 1]
