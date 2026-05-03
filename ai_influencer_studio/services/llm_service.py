import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import ValidationError

from schemas.content_schema import ContentPackage
from services.prompt_builder import build_generation_messages


load_dotenv()


CONTENT_PACKAGE_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "xhs": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "title_options": {
                    "type": "array",
                    "minItems": 3,
                    "maxItems": 3,
                    "items": {"type": "string"},
                },
                "body": {"type": "string"},
                "hashtags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["title_options", "body", "hashtags"],
        },
        "weibo": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "body": {"type": "string"},
                "hashtags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["body", "hashtags"],
        },
        "douyin": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "cover_title": {"type": "string"},
                "script": {"type": "string"},
                "hashtags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["cover_title", "script", "hashtags"],
        },
        "image": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "scene_prompt_cn": {"type": "string"},
                "scene_prompt_en": {"type": "string"},
                "negative_prompt_cn": {"type": "string"},
                "negative_prompt_en": {"type": "string"},
                "suggested_ratio": {"type": "string"},
            },
            "required": [
                "scene_prompt_cn",
                "scene_prompt_en",
                "negative_prompt_cn",
                "negative_prompt_en",
                "suggested_ratio",
            ],
        },
        "review": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "risk_level": {"type": "string", "enum": ["低", "中", "高"]},
                "risk_notes": {"type": "array", "items": {"type": "string"}},
                "must_include_disclaimer": {"type": "boolean"},
            },
            "required": ["risk_level", "risk_notes", "must_include_disclaimer"],
        },
    },
    "required": ["xhs", "weibo", "douyin", "image", "review"],
}


def resolve_llm_config() -> dict:
    provider = (os.getenv("LLM_PROVIDER", "openai") or "openai").strip().lower()
    if provider not in {"openai", "deepseek"}:
        provider = "openai"

    if provider == "deepseek":
        api_key = (os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
        model = (os.getenv("DEEPSEEK_MODEL") or os.getenv("OPENAI_MODEL") or "deepseek-v4-flash").strip()
        base_url = (
            os.getenv("DEEPSEEK_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or "https://api.deepseek.com"
        ).strip()
        return {
            "provider": "deepseek",
            "provider_display": "DeepSeek",
            "api_key": api_key,
            "model": model,
            "base_url": base_url,
            "required_key_name": "DEEPSEEK_API_KEY（或 OPENAI_API_KEY）",
        }

    api_key = (os.getenv("OPENAI_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or "").strip()
    model = (os.getenv("OPENAI_MODEL") or "gpt-4.1-mini").strip()
    base_url = (os.getenv("OPENAI_BASE_URL") or "").strip() or None
    return {
        "provider": "openai",
        "provider_display": "OpenAI",
        "api_key": api_key,
        "model": model,
        "base_url": base_url,
        "required_key_name": "OPENAI_API_KEY（或 DEEPSEEK_API_KEY）",
    }


def generate_content_package(character: dict, prompts: dict, trend_input: dict) -> dict:
    llm_config = resolve_llm_config()

    if not llm_config["api_key"] or llm_config["api_key"] == "your_api_key_here":
        return {
            "_error": (
                f"未检测到有效 API Key。当前提供方：{llm_config['provider_display']}。"
                f"请在 .env 填写 {llm_config['required_key_name']}。"
            ),
        }

    client = _build_client(llm_config)
    messages = build_generation_messages(character, prompts, trend_input)

    structured_result = _call_with_json_schema(client, llm_config["model"], messages)
    if not structured_result.get("_error"):
        return _ensure_disclaimer(structured_result, character.get("ai_disclaimer", ""))

    fallback_result = _call_with_json_object(client, llm_config["model"], messages)
    if not fallback_result.get("_error"):
        fallback_result["_warning"] = "Structured Outputs 调用失败，已自动退回 JSON mode。"
        return _ensure_disclaimer(fallback_result, character.get("ai_disclaimer", ""))

    return {
        "_error": "内容生成失败。请检查 API Key、模型名、base_url、网络连接，或稍后重试。",
        "_details": {
            "provider": llm_config["provider_display"],
            "model": llm_config["model"],
            "base_url": llm_config["base_url"],
            "structured_outputs_error": structured_result.get("_error"),
            "json_mode_error": fallback_result.get("_error"),
        },
    }


def _build_client(llm_config: dict) -> OpenAI:
    if llm_config.get("base_url"):
        return OpenAI(api_key=llm_config["api_key"], base_url=llm_config["base_url"])
    return OpenAI(api_key=llm_config["api_key"])


def _call_with_json_schema(client: OpenAI, model: str, messages: list[dict]) -> dict:
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "ai_influencer_content_package",
                    "strict": True,
                    "schema": CONTENT_PACKAGE_JSON_SCHEMA,
                },
            },
            temperature=0.7,
        )
        raw_content = response.choices[0].message.content or ""
        return _parse_and_validate_json(raw_content)
    except Exception as exc:
        return {"_error": str(exc)}


def _call_with_json_object(client: OpenAI, model: str, messages: list[dict]) -> dict:
    json_mode_messages = messages + [
        {
            "role": "system",
            "content": "你必须返回一个合法 JSON 对象，不能包含 Markdown 代码块或任何额外解释。",
        }
    ]

    try:
        response = client.chat.completions.create(
            model=model,
            messages=json_mode_messages,
            response_format={"type": "json_object"},
            temperature=0.7,
        )
        raw_content = response.choices[0].message.content or ""
        return _parse_and_validate_json(raw_content)
    except Exception as exc:
        return {"_error": str(exc)}


def _parse_and_validate_json(raw_content: str) -> dict:
    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError:
        extracted = _extract_json_object(raw_content)
        if not extracted:
            return {
                "_error": "模型返回内容不是合法 JSON，且无法提取 JSON 对象。",
                "_raw_response": raw_content,
            }
        try:
            parsed = json.loads(extracted)
        except json.JSONDecodeError as exc:
            return {
                "_error": f"模型返回 JSON 解析失败：{exc}",
                "_raw_response": raw_content,
            }

    try:
        if hasattr(ContentPackage, "model_validate"):
            validated = ContentPackage.model_validate(parsed)
            return validated.model_dump()
        validated = ContentPackage.parse_obj(parsed)
        return validated.dict()
    except ValidationError as exc:
        return {
            "_error": f"模型返回 JSON 结构不符合内容包 Schema：{exc}",
            "_raw_response": raw_content,
        }


def _extract_json_object(text: str) -> str | None:
    fenced_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced_match:
        return fenced_match.group(1)

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    return text[start : end + 1]


def _ensure_disclaimer(package_data: dict, ai_disclaimer: str) -> dict:
    if not ai_disclaimer:
        return package_data

    for section, field_name in [("xhs", "body"), ("weibo", "body"), ("douyin", "script")]:
        text = package_data.get(section, {}).get(field_name, "")
        if ai_disclaimer not in text:
            package_data[section][field_name] = f"{text.rstrip()}\n\n{ai_disclaimer}"

    package_data.setdefault("review", {})
    package_data["review"]["must_include_disclaimer"] = True
    return package_data
