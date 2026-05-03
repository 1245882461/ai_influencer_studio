import json


def build_web_task_prompt(character: dict, prompts: dict, trend_input: dict) -> str:
    forbidden_topics = "、".join(character.get("forbidden_topics", []))
    ai_disclaimer = character.get("ai_disclaimer", "")
    identity = character.get("identity", {})
    reference_gallery = character.get("reference_gallery", {})
    identity_principle = identity.get(
        "identity_principle",
        "先固定人物，再围绕同一人物生成文案、图片和视频。",
    )

    task = {
        "character_profile": character,
        "character_identity_lock": identity,
        "character_reference_gallery": reference_gallery,
        "character_image_prompts": prompts,
        "trend_input": trend_input,
        "output_schema": {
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

    instruction = f"""
你是社媒内容策划助手。请基于输入信息输出一个严格 JSON（不要 Markdown，不要解释）。

硬性要求：
1. 角色必须是 AI 虚构成年女性角色，不可冒充真人，不可影射现实人物。
2. 不要捏造热点事实，不要写成真实到访/真实经历。
3. 避免高风险内容：{forbidden_topics}。
4. 文案风格温柔、自然、细腻，不鸡汤，不营销号口吻。
5. 小红书、微博、抖音正文末尾必须包含这句声明：{ai_disclaimer}
6. 必须遵守人物一致性原则：{identity_principle}
7. 图片提示词必须完整融合 character_identity_lock.visual_anchors，并结合 character_reference_gallery 中已有母图类别；热点只能改变场景、姿态、道具、光线和情绪氛围。
8. 视频或图文脚本必须遵守 video_consistency_rules，镜头间不能改变脸型、发型、年龄感和整体气质。
9. 只返回 JSON，字段必须和给定结构一致。

输入数据如下：
{json.dumps(task, ensure_ascii=False, indent=2)}
""".strip()

    return instruction
