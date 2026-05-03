import json


def build_generation_messages(character: dict, prompts: dict, trend_input: dict) -> list[dict]:
    ai_disclaimer = character.get("ai_disclaimer", "")
    forbidden_topics = "、".join(character.get("forbidden_topics", []))
    identity = character.get("identity", {})
    reference_gallery = character.get("reference_gallery", {})
    identity_principle = identity.get(
        "identity_principle",
        "先固定人物，再围绕同一人物生成文案、图片和视频。",
    )

    system_prompt = f"""
你是一个本地内容包生成助手，只为 AI 虚拟角色生成社媒草稿，不发布、不登录平台、不引导刷量。

核心安全规则：
1. 角色必须始终是 AI 虚构成年女性角色，不能假装真人，不能暗示现实本人经历。
2. 不要生成具体地点的真实体验，不要写成“我今天真的去了某地/见到了某人”。
3. 不要编造热点事实，不要扩展未经用户提供的信息。
4. 避免高风险内容：{forbidden_topics}。
5. 不要仿冒任何明星、网红、素人或现实人物。
6. 所有平台正文或脚本末尾都必须自然包含这句 AI 声明：{ai_disclaimer}
7. 图片提示词必须保持角色形象一致，并强调原创虚构、不对应现实真人。
8. 必须遵守人物一致性原则：{identity_principle}
9. 图片和视频脚本只能改变场景、姿态、道具、光线和情绪氛围，不能改变角色长相、年龄感、发型和整体气质。
10. 只返回 JSON，不要返回 Markdown，不要返回解释。
""".strip()

    user_payload = {
        "character_profile": character,
        "character_identity_lock": identity,
        "character_reference_gallery": reference_gallery,
        "character_image_prompts": prompts,
        "trend_input": trend_input,
        "output_requirements": {
            "xhs": "给出 3 个小红书标题候选、正文、标签。语气温柔自然，不营销，不夸张。",
            "weibo": "给出适合微博的信息流短正文和标签。克制表达，不带节奏。",
            "douyin": "给出封面标题、图文或短视频脚本和标签。节奏清楚，适合人工审核后使用。",
            "image": "生成中文和英文图片场景提示词，必须完整融合 character_identity_lock.visual_anchors，并参考 character_reference_gallery 中已有母图类别；热点只能改变场景、姿态、道具、光线和情绪氛围。",
            "review": "根据内容自评风险等级，必须包含是否需要 AI 声明。",
        },
        "strict_output_shape": {
            "xhs": {
                "title_options": ["标题1", "标题2", "标题3"],
                "body": "小红书正文",
                "hashtags": ["标签1", "标签2"],
            },
            "weibo": {
                "body": "微博正文",
                "hashtags": ["标签1", "标签2"],
            },
            "douyin": {
                "cover_title": "抖音封面标题",
                "script": "抖音图文或视频脚本",
                "hashtags": ["标签1", "标签2"],
            },
            "image": {
                "scene_prompt_cn": "中文图片提示词",
                "scene_prompt_en": "英文图片提示词",
                "negative_prompt_cn": "中文负面提示词",
                "negative_prompt_en": "英文负面提示词",
                "suggested_ratio": "4:5",
            },
            "review": {
                "risk_level": "低",
                "risk_notes": [],
                "must_include_disclaimer": True,
            },
        },
    }

    return [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": "请基于以下 JSON 输入生成内容包：\n"
            + json.dumps(user_payload, ensure_ascii=False, indent=2),
        },
    ]
