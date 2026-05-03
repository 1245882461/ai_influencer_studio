RISK_KEYWORDS = {
    "政治": ["政治", "选举", "政府", "领导人", "外交", "战争", "制裁", "抗议", "游行"],
    "刑案": ["刑案", "凶杀", "杀人", "绑架", "诈骗案", "犯罪现场", "嫌疑人", "受害者"],
    "灾难": ["灾难", "地震", "洪水", "火灾", "空难", "事故伤亡", "遇难", "坍塌"],
    "医疗": ["医疗", "诊断", "处方", "治疗方案", "药物剂量", "癌症", "抑郁症", "手术"],
    "投资收益": ["投资", "收益", "稳赚", "保本", "暴富", "理财推荐", "股票代码", "币圈"],
    "未成年人": ["未成年人", "儿童隐私", "学生隐私", "小学生", "初中生", "未成年"],
    "低俗擦边": ["低俗", "擦边", "性感诱导", "裸露", "挑逗", "成人内容"],
    "明星/网红仿冒": ["明星脸", "仿明星", "网红脸", "仿网红", "像某明星", "像某网红", "真人同款"],
}

HIGH_RISK_FLAGS = {"政治", "刑案", "灾难", "医疗", "投资收益", "未成年人", "低俗擦边"}


def basic_risk_check(text: str) -> dict:
    normalized_text = text or ""
    flags: list[str] = []

    for category, keywords in RISK_KEYWORDS.items():
        if any(keyword in normalized_text for keyword in keywords):
            flags.append(category)

    if not flags:
        return {
            "risk_level": "低",
            "flags": [],
            "suggestion": "通过",
        }

    if len(flags) >= 2 or any(flag in HIGH_RISK_FLAGS for flag in flags):
        return {
            "risk_level": "高",
            "flags": flags,
            "suggestion": "不建议发布",
        }

    return {
        "risk_level": "中",
        "flags": flags,
        "suggestion": "需要人工复核",
    }


def package_to_review_text(package_data: dict) -> str:
    parts = [
        "\n".join(package_data.get("xhs", {}).get("title_options", [])),
        package_data.get("xhs", {}).get("body", ""),
        package_data.get("weibo", {}).get("body", ""),
        package_data.get("douyin", {}).get("cover_title", ""),
        package_data.get("douyin", {}).get("script", ""),
        package_data.get("image", {}).get("scene_prompt_cn", ""),
        package_data.get("image", {}).get("scene_prompt_en", ""),
    ]
    return "\n".join(part for part in parts if part)
