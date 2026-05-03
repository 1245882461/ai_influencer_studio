import base64
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()


def resolve_image_config() -> dict:
    api_key = (os.getenv("OPENAI_IMAGE_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    model = (os.getenv("OPENAI_IMAGE_MODEL") or "gpt-image-2").strip()
    size = (os.getenv("OPENAI_IMAGE_SIZE") or "1024x1536").strip()
    quality = (os.getenv("OPENAI_IMAGE_QUALITY") or "auto").strip()
    base_url = (os.getenv("OPENAI_IMAGE_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "").strip() or None

    return {
        "provider": "openai_image",
        "provider_display": "OpenAI Images",
        "api_key": api_key,
        "model": model,
        "size": size,
        "quality": quality,
        "base_url": base_url,
        "required_key_name": "OPENAI_IMAGE_API_KEY（或 OPENAI_API_KEY）",
    }


def generate_reference_image(package_data: dict, character: dict, trend_input: dict) -> dict:
    config = resolve_image_config()
    if not config["api_key"] or config["api_key"] == "your_openai_api_key_here":
        return {
            "_error": "未检测到有效的 OpenAI 图片 API Key。请在 .env 配置 OPENAI_IMAGE_API_KEY（或 OPENAI_API_KEY）。",
        }

    prompt = _build_image_prompt(package_data, character, trend_input)
    client = _build_client(config)

    primary = _generate_with_model(
        client=client,
        model=config["model"],
        prompt=prompt,
        size=config["size"],
        quality=config["quality"],
    )
    if not primary.get("_error"):
        primary["prompt_used"] = prompt
        return primary

    if config["model"] != "gpt-image-1.5":
        fallback = _generate_with_model(
            client=client,
            model="gpt-image-1.5",
            prompt=prompt,
            size=config["size"],
            quality=config["quality"],
        )
        if not fallback.get("_error"):
            fallback["prompt_used"] = prompt
            fallback["_warning"] = (
                f"模型 {config['model']} 调用失败，已自动回退到 gpt-image-1.5。"
            )
            return fallback
        return {
            "_error": "图片生成失败。请检查 OpenAI 图片 API Key、模型名、网络或账户权限。",
            "_details": {
                "primary_model": config["model"],
                "primary_error": primary.get("_error"),
                "fallback_model": "gpt-image-1.5",
                "fallback_error": fallback.get("_error"),
            },
        }

    return {
        "_error": "图片生成失败。请检查 OpenAI 图片 API Key、模型名、网络或账户权限。",
        "_details": {"model": config["model"], "error": primary.get("_error")},
    }


def _build_client(config: dict) -> OpenAI:
    if config.get("base_url"):
        return OpenAI(api_key=config["api_key"], base_url=config["base_url"])
    return OpenAI(api_key=config["api_key"])


def _generate_with_model(client: OpenAI, model: str, prompt: str, size: str, quality: str) -> dict:
    params = {
        "model": model,
        "prompt": prompt,
        "size": size,
    }
    if quality:
        params["quality"] = quality

    try:
        response = client.images.generate(**params)
    except Exception as exc:
        message = str(exc)
        if "quality" in message.lower():
            try:
                params.pop("quality", None)
                response = client.images.generate(**params)
            except Exception as inner_exc:
                return {"_error": str(inner_exc)}
        else:
            return {"_error": message}

    if not response.data:
        return {"_error": "图片接口返回为空。"}

    item = response.data[0]
    image_b64 = getattr(item, "b64_json", None)
    if not image_b64:
        return {"_error": "图片接口未返回 b64 数据。"}

    try:
        image_bytes = base64.b64decode(image_b64)
    except Exception as exc:
        return {"_error": f"图片解码失败：{exc}"}

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return {
        "image_bytes": image_bytes,
        "filename": f"generated_cover_{timestamp}.png",
        "model_used": model,
        "size_used": size,
        "quality_used": quality or "auto",
    }


def save_generated_image(image_result: dict, output_path: Path) -> None:
    output_path.write_bytes(image_result["image_bytes"])


def _build_image_prompt(package_data: dict, character: dict, trend_input: dict) -> str:
    image = package_data.get("image", {})
    identity = character.get("identity", {})
    visual_anchors = identity.get("visual_anchors", {})
    image_rules = identity.get("image_consistency_rules", [])
    negative_identity_rules = identity.get("negative_identity_rules", [])
    trend_title = trend_input.get("trend_title", "")
    trend_summary = trend_input.get("trend_summary", "")
    target_platform = trend_input.get("target_platform", "")
    ai_disclaimer = character.get("ai_disclaimer", "")

    prompt_cn = image.get("scene_prompt_cn", "")
    prompt_en = image.get("scene_prompt_en", "")
    negative_cn = image.get("negative_prompt_cn", "")
    negative_en = image.get("negative_prompt_en", "")

    return (
        "你正在为 AI 虚构角色制作社媒配图。角色是原创虚构成年女性，不对应现实真人。\n"
        "人物一致性优先级最高：先锁定同一人物，再改变场景、姿态、道具、光线和情绪氛围。\n"
        f"身份版本：{identity.get('identity_version', 'CHAR001_LINJIANWEI_V1')}\n"
        f"视觉锚点：{visual_anchors}\n"
        f"一致性规则：{image_rules}\n"
        f"热点标题：{trend_title}\n"
        f"热点摘要：{trend_summary}\n"
        f"目标平台：{target_platform}\n\n"
        "【中文正向提示词】\n"
        f"{prompt_cn}\n\n"
        "【English positive prompt】\n"
        f"{prompt_en}\n\n"
        "【中文负面提示词】\n"
        f"{negative_cn}\n\n"
        "【English negative prompt】\n"
        f"{negative_en}\n\n"
        "约束：不得生成现实人物肖像，不得模仿明星网红，不得出现品牌 logo、水印、乱码文本。\n"
        f"额外身份负面规则：{negative_identity_rules}\n"
        f"附加声明：{ai_disclaimer}"
    )
