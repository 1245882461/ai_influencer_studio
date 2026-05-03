# GPT 网页协同内容包工作台 V0.2

本项目用于“网页协同”模式：
1. 本地生成任务提示词
2. 你在网页版 GPT 执行生成
3. 把 JSON 结果贴回本地解析
4. 人工审核并导出内容包
5. 可选：通过官方 API 自动发布（OAuth 优先）

项目位置：`G:\AI\project\gpt_web_workflow_studio`

## Windows 终端快速开始

```powershell
cd "G:\AI\project\gpt_web_workflow_studio"
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python -m streamlit run app.py
```

如果 `streamlit` 命令不可用：

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## 配置 .env

先复制模板：

```powershell
Copy-Item .env.example .env
```

按需填写：
1. 自动发布配置（OAuth + endpoint）
2. 可选 OpenAI Key（仅用于后续扩展）

## 两项目同步发布配置（推荐）

```powershell
cd "G:\AI\project"
Copy-Item publish.env.example publish.env
notepad publish.env
python sync_publish_env.py
```

同步目标：
1. `G:\AI\project\gpt_web_workflow_studio\.env`
2. `G:\AI\project\ai_influencer_studio\.env`

## OAuth 一键发布（先微博）

1. 在微博开放平台创建应用，拿到 `WEIBO_APP_KEY` / `WEIBO_APP_SECRET`
2. 在 `.env` 填写微博 OAuth 配置（默认回调 `http://127.0.0.1:8787/callback/weibo`）
3. 在页面“连接平台（OAuth）”中生成授权链接并完成授权
4. 粘贴回调 URL 或 code，点击“保存微博 Token”
5. token 保存到 `token_store.json`（默认 `G:\AI\project\token_store.json`）
6. 导出包后先 `dry-run` 自动发布，再切真实发布

说明：
1. 发布时优先使用 OAuth token_store
2. `.env` 的 `*_API_TOKEN` 仍可兜底
3. 小红书需先确认是否开通内容发布能力
4. 抖音个人账号通常不具备直接发布 API 能力

## 工作流程

1. 选择角色，填写热点
2. 点击“生成网页任务提示词”
3. 把提示词贴到网页版 GPT 生成结果
4. 把返回 JSON 粘贴回本地并解析
5. 审核通过后导出内容包
6. 在“自动发布（三平台）”执行发布

## 导出目录

导出到：
`G:\AI\project\gpt_web_workflow_studio\packages\`

自动发布后会新增 `publish_result.json` 并更新 `publish_status.json`。

## 第一次运行检查清单

1. 是否创建了 `.env`
2. 是否填写了必要发布配置（至少微博 OAuth）
3. 是否能读取 `profile.json`
4. 是否能解析网页返回 JSON
5. 是否能导出 `packages` 内容包
6. 是否能完成微博 OAuth 并保存 token
7. 是否能完成 `dry-run` 自动发布

## 当前版本不做什么

1. 不自动登录平台网页账号
2. 不做 Cookie/密码托管登录
3. 不做群控、刷量、自动评论、自动私信
4. 不仿冒真人
