from urllib.parse import parse_qs, urlparse

import streamlit as st
from dotenv import load_dotenv

from services.character_loader import list_characters, load_character
from services.image_service import generate_reference_image, resolve_image_config
from services.llm_service import generate_content_package, resolve_llm_config
from services.oauth_service import (
    build_authorize_url,
    exchange_code_for_token,
    get_oauth_status,
    list_oauth_platforms,
    refresh_access_token,
)
from services.package_exporter import export_package
from services.publish_service import auto_publish_from_package, list_export_packages
from services.review_service import basic_risk_check, package_to_review_text


load_dotenv()

st.set_page_config(page_title="AI 虚拟人设内容包生成器 V0.2", layout="wide")


OAUTH_UI_PLATFORMS = [platform for platform in ("weibo", "xhs") if platform in list_oauth_platforms()]


def init_session_state() -> None:
    defaults = {
        "generated_package": None,
        "generation_error": None,
        "trend_input": None,
        "risk_check": None,
        "review_run_id": 0,
        "export_path": None,
        "generated_image": None,
        "image_generation_error": None,
        "image_generation_warning": None,
        "publish_last_result": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def render_character_info(character: dict) -> None:
    st.subheader("1. 角色选择区")
    identity = character.get("identity", {})
    visual_anchors = identity.get("visual_anchors", {})
    reference_gallery = character.get("reference_gallery", {})
    col_left, col_right = st.columns([2, 1])

    with col_left:
        st.markdown(f"**角色名：** {character.get('name', '')}")
        st.markdown(f"**角色 ID：** {character.get('character_id', '')}")
        st.markdown(f"**年龄设定：** {character.get('age_range', '')}")
        st.markdown(f"**定位：** {character.get('positioning', '')}")
        st.markdown(f"**说话风格：** {character.get('speaking_style', '')}")
        st.markdown("**内容方向：** " + "、".join(character.get("content_tracks", [])))

    with col_right:
        st.info(character.get("ai_disclaimer", ""))
        if identity:
            st.markdown(f"**身份版本：** {identity.get('identity_version', '')}")

    if visual_anchors:
        with st.expander("人物一致性锚点", expanded=False):
            st.json(visual_anchors)

    if reference_gallery:
        ready = reference_gallery.get("ready_count", 0)
        total = reference_gallery.get("total_count", 0)
        st.markdown(f"**人物母图就绪度：** {ready}/{total}")
        cols = st.columns(5)
        for index, item in enumerate(reference_gallery.get("items", [])):
            with cols[index % 5]:
                if item.get("exists"):
                    st.image(item.get("path"), caption=item.get("label", ""), use_container_width=True)
                else:
                    st.caption(f"缺失：{item.get('label', '')}")


def build_trend_input() -> dict:
    st.subheader("2. 热点输入区")
    trend_title = st.text_input("热点标题", placeholder="例如：年轻人开始重新整理自己的书桌")
    trend_summary = st.text_area(
        "热点摘要",
        placeholder="简要说明热点背景，不要粘贴敏感个人信息。",
        height=120,
    )

    col_source, col_direction, col_platform = st.columns(3)
    with col_source:
        source_platform = st.selectbox("热点来源平台", ["微博", "小红书", "抖音", "百度", "手动"])
    with col_direction:
        content_direction = st.selectbox("内容方向", ["情绪", "学习", "工作", "生活", "AI", "城市日常"])
    with col_platform:
        target_platform = st.selectbox("目标平台", ["小红书", "微博", "抖音", "三平台都生成"])

    return {
        "trend_title": trend_title.strip(),
        "trend_summary": trend_summary.strip(),
        "source_platform": source_platform,
        "content_direction": content_direction,
        "target_platform": target_platform,
    }


def render_generated_content(package_data: dict, risk_check: dict | None) -> None:
    st.subheader("生成结果")

    if package_data.get("_warning"):
        st.warning(package_data["_warning"])

    xhs, weibo, douyin, image, review = (
        package_data.get("xhs", {}),
        package_data.get("weibo", {}),
        package_data.get("douyin", {}),
        package_data.get("image", {}),
        package_data.get("review", {}),
    )

    tab_xhs, tab_weibo, tab_douyin, tab_image, tab_review = st.tabs(
        ["小红书", "微博", "抖音", "图片提示词", "风险提示"]
    )

    with tab_xhs:
        st.markdown("**标题候选**")
        for index, title in enumerate(xhs.get("title_options", []), start=1):
            st.write(f"{index}. {title}")
        st.markdown("**正文**")
        st.write(xhs.get("body", ""))
        st.markdown("**标签**")
        st.write(" ".join(f"#{tag.lstrip('#')}" for tag in xhs.get("hashtags", [])))

    with tab_weibo:
        st.markdown("**正文**")
        st.write(weibo.get("body", ""))
        st.markdown("**标签**")
        st.write(" ".join(f"#{tag.lstrip('#')}" for tag in weibo.get("hashtags", [])))

    with tab_douyin:
        st.markdown("**封面标题**")
        st.write(douyin.get("cover_title", ""))
        st.markdown("**脚本**")
        st.write(douyin.get("script", ""))
        st.markdown("**标签**")
        st.write(" ".join(f"#{tag.lstrip('#')}" for tag in douyin.get("hashtags", [])))

    with tab_image:
        st.markdown("**中文提示词**")
        st.write(image.get("scene_prompt_cn", ""))
        st.markdown("**英文提示词**")
        st.write(image.get("scene_prompt_en", ""))
        st.markdown("**中文负面提示词**")
        st.write(image.get("negative_prompt_cn", ""))
        st.markdown("**英文负面提示词**")
        st.write(image.get("negative_prompt_en", ""))
        st.markdown(f"**建议比例：** {image.get('suggested_ratio', '4:5')}")

    with tab_review:
        st.markdown(f"**模型自评风险等级：** {review.get('risk_level', '未知')}")
        notes = review.get("risk_notes", [])
        if notes:
            for note in notes:
                st.write(f"- {note}")
        else:
            st.write("模型未返回额外风险提示。")

        if risk_check:
            st.markdown("---")
            st.markdown(f"**本地关键词审核：** {risk_check.get('risk_level', '未知')}")
            st.write(f"建议：{risk_check.get('suggestion', '')}")
            flags = risk_check.get("flags", [])
            if flags:
                st.write("命中风险：" + "、".join(flags))


def render_image_generation_section(package_data: dict, character: dict, trend_input: dict) -> None:
    st.subheader("3.5 图片生成（OpenAI，可选）")
    image_config = resolve_image_config()
    st.caption(
        f"当前图片引擎：{image_config['provider_display']} | 模型：{image_config['model']} | 尺寸：{image_config['size']}"
    )

    image_key_ok = bool(image_config["api_key"] and image_config["api_key"] != "your_openai_api_key_here")
    if not image_key_ok:
        st.warning("未检测到可用 OpenAI 图片 Key。请在 .env 配置 OPENAI_IMAGE_API_KEY（或 OPENAI_API_KEY）。")

    if st.button("生成参考图（OpenAI gpt-image）", disabled=not image_key_ok):
        with st.spinner("正在生成图片，请稍候..."):
            image_result = generate_reference_image(package_data, character, trend_input)

        if image_result.get("_error"):
            st.session_state.generated_image = None
            st.session_state.image_generation_error = image_result
            st.error(image_result["_error"])
            if image_result.get("_details"):
                st.json(image_result["_details"])
        else:
            st.session_state.generated_image = image_result
            st.session_state.image_generation_error = None
            st.session_state.image_generation_warning = image_result.get("_warning")
            st.success("图片已生成，可人工审核后随内容包导出。")

    if st.session_state.image_generation_warning:
        st.warning(st.session_state.image_generation_warning)

    if st.session_state.image_generation_error and not st.session_state.generated_image:
        details = st.session_state.image_generation_error.get("_details")
        if details:
            st.json(details)

    generated_image = st.session_state.generated_image
    if generated_image and generated_image.get("image_bytes"):
        st.image(
            generated_image["image_bytes"],
            caption=(
                f"模型：{generated_image.get('model_used', 'unknown')} | "
                f"文件名：{generated_image.get('filename', 'generated_cover.png')}"
            ),
            use_container_width=True,
        )


def render_manual_review(package_data: dict, character: dict, trend_input: dict, risk_check: dict | None) -> None:
    st.subheader("4. 人工审核区")
    run_id = st.session_state.review_run_id

    checks = [
        st.checkbox("是否包含 AI 声明", key=f"review_disclaimer_{run_id}"),
        st.checkbox("是否没有冒充真人", key=f"review_not_real_person_{run_id}"),
        st.checkbox("是否没有仿冒明星/网红/素人", key=f"review_no_impersonation_{run_id}"),
        st.checkbox("是否没有涉及政治、刑案、灾难、医疗、金融收益承诺", key=f"review_no_high_risk_{run_id}"),
        st.checkbox("是否没有引战攻击", key=f"review_no_attack_{run_id}"),
        st.checkbox("是否适合目标平台", key=f"review_platform_fit_{run_id}"),
        st.checkbox("是否可以导出内容包", key=f"review_export_ready_{run_id}"),
    ]
    all_passed = all(checks)

    review_result = {
        "manual_review_passed": all_passed,
        "checklist": {
            "contains_ai_disclaimer": checks[0],
            "not_impersonating_real_person": checks[1],
            "no_star_influencer_or_private_person_imitation": checks[2],
            "no_politics_crime_disaster_medical_financial_promises": checks[3],
            "no_attack_or_conflict_bait": checks[4],
            "fits_target_platform": checks[5],
            "ready_to_export": checks[6],
        },
        "local_keyword_risk_check": risk_check or {},
        "model_review": package_data.get("review", {}),
        "image_generation": {
            "generated": bool(st.session_state.generated_image),
            "model_used": (st.session_state.generated_image or {}).get("model_used"),
            "image_file": (st.session_state.generated_image or {}).get("filename"),
        },
        "reference_gallery_status": {
            "ready_count": character.get("reference_gallery", {}).get("ready_count", 0),
            "total_count": character.get("reference_gallery", {}).get("total_count", 0),
        },
    }

    st.subheader("5. 导出内容包")
    if not all_passed:
        st.caption("请完成全部人工审核清单后再导出。")

    if st.button("导出内容包", disabled=not all_passed):
        try:
            export_path = export_package(
                package_data=package_data,
                character=character,
                trend_input=trend_input,
                review_result=review_result,
                generated_image=st.session_state.generated_image,
            )
            st.session_state.export_path = export_path
            st.success(f"内容包已导出：{export_path}")
        except Exception as exc:
            st.error(f"导出失败：{exc}")

    if st.session_state.export_path:
        st.info(f"最近一次导出路径：{st.session_state.export_path}")


def _extract_code_from_callback_url(callback_url: str) -> tuple[str, str]:
    parsed = urlparse(callback_url.strip())
    query = parse_qs(parsed.query)
    code = query.get("code", [""])[0].strip()
    state = query.get("state", [""])[0].strip()
    return code, state


def render_oauth_connection_section() -> None:
    st.subheader("6. 连接平台（OAuth）")
    st.caption("建议先连接微博。小红书先做能力核验；抖音个人账号通常不具备自动发布能力。")

    if not OAUTH_UI_PLATFORMS:
        st.info("当前未检测到可用 OAuth 平台配置。")
        return

    for platform in OAUTH_UI_PLATFORMS:
        status = get_oauth_status(platform)
        display_name = status.get("display_name", platform)

        with st.expander(f"{display_name} OAuth", expanded=(platform == "weibo")):
            if status.get("config_ready"):
                st.success("OAuth 配置已就绪")
            else:
                missing = status.get("missing_config", [])
                st.warning("OAuth 配置未完成，缺少：" + "、".join(missing))

            st.caption(f"token_store: {status.get('token_store_path', '')}")
            st.write(
                f"access_token：{'已保存' if status.get('has_access_token') else '未保存'} | "
                f"refresh_token：{'已保存' if status.get('has_refresh_token') else '未保存'} | "
                f"过期：{'是' if status.get('is_expired') else '否'}"
            )
            if status.get("expires_at"):
                st.caption(f"expires_at: {status['expires_at']}")

            auth_state_key = f"oauth_auth_state_{platform}"
            auth_url_key = f"oauth_auth_url_{platform}"

            if st.button(f"生成 {display_name} 授权链接", key=f"oauth_generate_{platform}"):
                auth_result = build_authorize_url(platform)
                if auth_result.get("ok"):
                    st.session_state[auth_state_key] = auth_result.get("state", "")
                    st.session_state[auth_url_key] = auth_result.get("authorize_url", "")
                    st.success("授权链接已生成，请在浏览器打开并完成授权。")
                else:
                    st.error(auth_result.get("error", "生成授权链接失败"))

            auth_url = st.session_state.get(auth_url_key, "")
            if auth_url:
                st.code(auth_url, language="text")

            callback_url = st.text_input(
                f"{display_name} 回调 URL（可选）",
                key=f"oauth_callback_url_{platform}",
                placeholder=f"粘贴回调地址，例如 http://127.0.0.1:8787/callback/{platform}?code=...",
            )
            code_input = st.text_input(
                f"{display_name} 授权码 code（可选）",
                key=f"oauth_code_{platform}",
                placeholder="也可以直接粘贴 code",
            )

            col_left, col_right = st.columns(2)
            with col_left:
                if st.button(f"保存 {display_name} Token", key=f"oauth_exchange_{platform}"):
                    code = code_input.strip()
                    callback_state = ""
                    if not code and callback_url.strip():
                        code, callback_state = _extract_code_from_callback_url(callback_url)

                    if callback_state:
                        expected_state = st.session_state.get(auth_state_key, "")
                        if expected_state and expected_state != callback_state:
                            st.warning("回调 state 与本地记录不一致，请确认是否为同一次授权。")

                    if not code:
                        st.error("未获取到授权 code，请检查回调 URL 或手动粘贴 code。")
                    else:
                        result = exchange_code_for_token(platform, code)
                        st.session_state[f"oauth_result_{platform}"] = result
                        if result.get("ok"):
                            st.success("Token 已保存到 token_store。")
                        else:
                            st.error(result.get("error", "Token 保存失败"))

            with col_right:
                if st.button(f"刷新 {display_name} Token", key=f"oauth_refresh_{platform}"):
                    refresh_result = refresh_access_token(platform)
                    st.session_state[f"oauth_result_{platform}"] = refresh_result
                    if refresh_result.get("ok"):
                        st.success("Token 刷新成功。")
                    else:
                        st.error(refresh_result.get("error", "Token 刷新失败"))

            last_result = st.session_state.get(f"oauth_result_{platform}")
            if last_result:
                st.json(last_result)


def render_auto_publish_section() -> None:
    st.subheader("7. 自动发布（三平台）")
    st.caption("仅支持平台官方 API。优先使用 OAuth token_store，其次使用 .env 的 API token 作为兜底。")

    package_dirs = list_export_packages()
    if not package_dirs:
        st.info("当前还没有可发布的内容包，请先完成导出。")
        return

    labels = [item.name for item in package_dirs]
    selected_label = st.selectbox("选择要发布的内容包", labels, key="publish_package_select")
    selected_path = next(item for item in package_dirs if item.name == selected_label)
    st.code(str(selected_path), language="text")

    dry_run = st.checkbox(
        "模拟发布（只写回状态，不调用真实平台）",
        value=True,
        key="publish_dry_run_checkbox",
    )

    if st.button("开始自动发布到三平台"):
        try:
            publish_result = auto_publish_from_package(selected_path, dry_run_override=dry_run)
            st.session_state.publish_last_result = publish_result
            st.success("发布任务已执行完成。")
        except Exception as exc:
            st.error(f"自动发布执行失败：{exc}")

    if st.session_state.publish_last_result:
        st.markdown("**发布结果**")
        st.json(st.session_state.publish_last_result)


def main() -> None:
    init_session_state()

    st.title("AI 虚拟人设内容包生成器 V0.2")
    st.caption("本工具支持本地内容包生成与导出；可选接入官方 API 做自动发布。")

    text_llm_config = resolve_llm_config()
    st.caption(f"文案引擎：{text_llm_config['provider_display']} | 模型：{text_llm_config['model']}")

    characters = list_characters()
    if not characters:
        st.error("未找到角色资料。请检查 data/characters/ 目录。")
        return

    selected_label = st.selectbox("选择角色", [character["label"] for character in characters])
    selected = next(character for character in characters if character["label"] == selected_label)

    try:
        character, prompts = load_character(selected["directory_name"])
    except Exception as exc:
        st.error(f"角色资料读取失败：{exc}")
        return

    render_character_info(character)
    trend_input = build_trend_input()

    st.subheader("3. 文案与提示词生成")
    if st.button("生成文案和图片提示词"):
        if not trend_input["trend_title"]:
            st.warning("请先填写热点标题。")
        elif not trend_input["trend_summary"]:
            st.warning("请先填写热点摘要。")
        elif not text_llm_config["api_key"] or text_llm_config["api_key"] == "your_api_key_here":
            st.error(
                f"没有检测到有效 API Key。当前文案提供方：{text_llm_config['provider_display']}。"
                f"请在 .env 填写 {text_llm_config['required_key_name']}。"
            )
        else:
            with st.spinner("正在生成内容包，请稍候..."):
                result = generate_content_package(character, prompts, trend_input)

            if result.get("_error"):
                st.session_state.generation_error = result
                st.session_state.generated_package = None
                st.error(result["_error"])
                if result.get("_details"):
                    st.json(result["_details"])
            else:
                review_text = package_to_review_text(result)
                risk_check = basic_risk_check(review_text)
                st.session_state.generated_package = result
                st.session_state.trend_input = trend_input
                st.session_state.risk_check = risk_check
                st.session_state.generation_error = None
                st.session_state.export_path = None
                st.session_state.generated_image = None
                st.session_state.image_generation_error = None
                st.session_state.image_generation_warning = None
                st.session_state.review_run_id += 1
                st.success("内容包已生成，请继续人工审核。")

    package_data = st.session_state.generated_package
    if package_data:
        final_trend_input = st.session_state.trend_input or trend_input
        render_generated_content(package_data, st.session_state.risk_check)
        render_image_generation_section(package_data, character, final_trend_input)
        render_manual_review(
            package_data=package_data,
            character=character,
            trend_input=final_trend_input,
            risk_check=st.session_state.risk_check,
        )

    render_oauth_connection_section()
    render_auto_publish_section()


if __name__ == "__main__":
    main()
