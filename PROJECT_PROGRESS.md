# 项目进度总档（持续更新）

最后更新：2026-05-03 17:21（Asia/Shanghai）

## 文档用途

这份文档是 `G:\AI\project` 的唯一进度事实源，目标是让下次继续协作时可以直接读它恢复上下文，而不需要重新全盘排查。

## 项目总览

- 根目录：`G:\AI\project`
- 子项目 1：`ai_influencer_studio`（本地 LLM 直连生成内容包）
- 子项目 2：`gpt_web_workflow_studio`（网页 GPT 协同 + 本地解析导出）
- 共用配置与工具：`publish.env`、`publish.env.example`、`sync_publish_env.py`、`smoke_check.py`

## 当前完成度（2026-05-03 快照）

- 核心业务闭环：已完成
- 人工审核流程：已完成
- 内容包导出：已完成
- 三平台发布（官方 API + dry-run）：已完成
- 自动化健康检查：已完成（`smoke_check.py`）
- 环境稳定性：部分完成（`ai_influencer_studio` 虚拟环境异常）

## 已完成里程碑

1. 已建立角色资产：`CHAR001_林见微`（`profile.json` / `identity.json` / `prompts.json` + 10 张母图）
2. 已实现双工作流：
   - `ai_influencer_studio`：角色 + 热点 -> LLM 生成 -> 审核 -> 导出 -> 发布
   - `gpt_web_workflow_studio`：任务提示词 -> 网页 GPT 返回 JSON -> 本地解析 -> 审核 -> 导出 -> 发布
3. 已完成发布配置同步机制：`sync_publish_env.py`
4. 已完成 UI 对齐修复：
   - 两个 `app.py` 标题统一到 `V0.2`
   - `st.image(... use_column_width=True)` 已替换为 `width="stretch"`
5. 已新增本地健康检查工具：`smoke_check.py`

## 最新验证结果（2026-05-03）

- `smoke_check.py`：`88 ok, 1 warnings, 0 failures`
- 两个项目 `publish_cli.py --dry-run true`：可执行并返回结果
- 语法检查：核心 `.py` 文件可通过 `py_compile`
- 唯一警告：
  - `ai_influencer_studio\.venv` 的 Python 基座不可启动（路径指向失效环境）

## 当前风险与阻塞

1. `ai_influencer_studio` 运行环境阻塞：现有 `.venv` 不可启动，影响该项目直接运行与依赖安装。
2. 代码重复维护风险：两个项目在 `character_loader` / `package_exporter` / `publish_service` / `review_service` 有大量重复，后续容易出现一边修复另一边遗漏。
3. 后台服务驻留限制：当前 Codex shell 场景下难以稳定常驻 Streamlit 后台进程，前台验证可用但超时后会被回收。

## 下一步建议（优先级）

1. P0：重建 `ai_influencer_studio` 虚拟环境并验证可启动
2. P1：抽取重复服务为共享模块，降低双端维护成本
3. P1：补全 smoke tests（解析、导出、发布 payload）
4. P2：增强发布可靠性（失败重试、平台可选、日志脱敏）

## 实时更新规则

从现在开始，所有后续改动都按下面规则更新本文件：

1. 每次发生代码改动、配置改动、验证结论变化，都追加一条日志到“更新日志”
2. 每次会话结束前，至少更新：
   - `最后更新` 时间
   - `最新验证结果`（如果有新验证）
   - `当前风险与阻塞`（如果状态变化）
3. 日志格式统一：
   - `YYYY-MM-DD HH:MM | 类型 | 范围 | 变更摘要 | 验证结果`

可选快捷方式：运行 `update_progress.ps1` 追加日志，减少手动编辑误差。

## 更新日志

- 2026-05-03 17:21 | Git | 远程推送 | 本地提交完成，push 因沙箱网络授权超时暂阻塞 | origin 已配置，待执行 git push -u origin main

- 2026-05-03 17:17 | Git | 根仓库 | 完成初始化、首个提交、绑定 origin | commit=471ff64，待 push

- 2026-05-03 00:14 | 交付 | PROJECT_PROGRESS.md | 按用户要求完成全量进度整理并建立持续更新机制 | 文档与脚本已落地并可追加日志

- 2026-05-03 00:14 | 流程 | 进度管理 | 新增自动追加日志脚本并完成自测 | 脚本执行成功

- 2026-05-03 00:12 | 文档 | 根目录 | 将进度文档升级为“总档 + 实时更新规范”结构 | 文档结构完成
- 2026-05-03 00:07 | 工具 | 根目录 | 新增 `smoke_check.py`（关键文件/语法/包完整度/venv 检查） | `88 ok, 1 warnings, 0 failures`
- 2026-05-03 00:04 | UI | 双项目 `app.py` | 版本号统一到 `V0.2`，`use_column_width=True` 替换为 `width="stretch"` | 语法通过，警告项消除
- 2026-05-03 00:03 | 发布链路 | 双项目 `publish_cli.py` | 执行 `--dry-run true` 验证回写与预览 payload | 执行成功
- 2026-05-02 23:50 | 梳理 | 全项目 | 完成双项目结构、功能、日志与导出包盘点 | 形成首版进度文档