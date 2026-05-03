# AI 虚拟人设内容包生成器 V0.2

本项目用于本地生成 AI 虚拟角色社媒内容包，支持以下流程：
1. 角色选择与热点输入
2. 文案与图片提示词生成（DeepSeek / OpenAI）
3. 可选生成参考图（OpenAI Images）
4. 人工审核
5. 导出本地内容包
6. 可选：通过官方 API 自动发布（OAuth 优先）

项目位置：`G:\AI\project\ai_influencer_studio`

## Windows 终端快速开始

```powershell
cd "G:\AI\project\ai_influencer_studio"
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python -m streamlit run app.py
```

如果 `streamlit` 命令不可用，始终可以用：

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## 配置 .env

先复制模板：

```powershell
Copy-Item .env.example .env
```

按需填写：
1. 文案模型配置（DeepSeek 或 OpenAI）
2. 可选生图配置（OpenAI Images）
3. 自动发布配置（OAuth + endpoint）

## 两项目同步发布配置（推荐）

如果你希望 `ai_influencer_studio` 和 `gpt_web_workflow_studio` 共用一套发布配置：

```powershell
cd "G:\AI\project"
Copy-Item publish.env.example publish.env
notepad publish.env
python sync_publish_env.py
```

同步后会写入：
1. `G:\AI\project\ai_influencer_studio\.env`
2. `G:\AI\project\gpt_web_workflow_studio\.env`

## OAuth 一键发布（先微博）

1. 在微博开放平台创建应用，拿到 `WEIBO_APP_KEY` 和 `WEIBO_APP_SECRET`
2. 在 `.env` 填写微博 OAuth 配置（默认回调可用 `http://127.0.0.1:8787/callback/weibo`）
3. 打开 Streamlit 页面，在“连接平台（OAuth）”里点击“生成微博授权链接”
4. 浏览器授权后，把回调 URL（或 code）粘贴回页面，点击“保存微博 Token”
5. token 会保存到 `token_store.json`（默认 `G:\AI\project\token_store.json`）
6. 导出内容包后，在“自动发布（三平台）”先用 `dry-run` 验证，再切真实发布

说明：
1. 发布 token 优先读取 OAuth token_store
2. `.env` 中 `*_API_TOKEN` 仍可作为兜底
3. 小红书需先确认你账号确实开通“内容发布/笔记发布”能力
4. 抖音个人账号通常不具备直接发布 API 能力，建议保持手动发布

## 导出目录

内容包导出到：
`G:\AI\project\ai_influencer_studio\packages\`

自动发布后会在包目录新增 `publish_result.json`，并更新 `publish_status.json`。

## 第一次运行检查清单

1. 是否创建了 `.env`
2. 是否填写了 `OPENAI_API_KEY` 或 `DEEPSEEK_API_KEY`
3. 是否能读取 `data/characters/CHAR001_林见微/profile.json`
4. 是否能成功生成内容
5. 是否能导出 `packages` 文件夹
6. 是否能完成微博 OAuth 并保存 token
7. 是否能完成 `dry-run` 自动发布

## 当前版本不做什么

1. 不自动登录平台网页账号
2. 不使用 Cookie/密码托管登录
3. 不做群控、刷量、自动评论、自动私信
4. 不仿冒真人

## 下一版本计划

1. 接入更多图片生成引擎与工作流（如 ComfyUI）
2. 在可用官方能力前提下扩展平台发布
3. 增加失败重试与发布队列可视化
