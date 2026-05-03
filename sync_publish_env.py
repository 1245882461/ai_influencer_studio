from __future__ import annotations

import argparse
from pathlib import Path


PUBLISH_KEYS = [
    "PUBLISH_DRY_RUN",
    "PUBLISH_TIMEOUT_SECONDS",
    "OAUTH_TOKEN_STORE_PATH",
    "WEIBO_APP_KEY",
    "WEIBO_APP_SECRET",
    "WEIBO_OAUTH_REDIRECT_URI",
    "WEIBO_OAUTH_SCOPE",
    "WEIBO_OAUTH_AUTHORIZE_URL",
    "WEIBO_OAUTH_TOKEN_URL",
    "WEIBO_OAUTH_REFRESH_URL",
    "WEIBO_OAUTH_CLIENT_ID_FIELD",
    "WEIBO_OAUTH_CLIENT_SECRET_FIELD",
    "XHS_APP_KEY",
    "XHS_APP_SECRET",
    "XHS_OAUTH_REDIRECT_URI",
    "XHS_OAUTH_SCOPE",
    "XHS_OAUTH_AUTHORIZE_URL",
    "XHS_OAUTH_TOKEN_URL",
    "XHS_OAUTH_REFRESH_URL",
    "XHS_OAUTH_CLIENT_ID_FIELD",
    "XHS_OAUTH_CLIENT_SECRET_FIELD",
    "XHS_PUBLISH_ENDPOINT",
    "XHS_API_TOKEN",
    "WEIBO_PUBLISH_ENDPOINT",
    "WEIBO_API_TOKEN",
    "DOUYIN_PUBLISH_ENDPOINT",
    "DOUYIN_API_TOKEN",
]

PROJECT_ROOT = Path(r"G:\AI\project")
DEFAULT_SOURCE = PROJECT_ROOT / "publish.env"
DEFAULT_TARGETS = [
    PROJECT_ROOT / "ai_influencer_studio" / ".env",
    PROJECT_ROOT / "gpt_web_workflow_studio" / ".env",
]


def parse_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip()
    return env


def upsert_env(path: Path, updates: dict[str, str]) -> None:
    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()
    else:
        lines = []
        path.parent.mkdir(parents=True, exist_ok=True)

    key_to_index: dict[str, int] = {}
    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key = stripped.split("=", 1)[0].strip()
        key_to_index[key] = idx

    for key, value in updates.items():
        line = f"{key}={value}"
        if key in key_to_index:
            lines[key_to_index[key]] = line
        else:
            lines.append(line)

    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sync publish env keys to both studio projects.")
    parser.add_argument(
        "--source",
        type=str,
        default=str(DEFAULT_SOURCE),
        help="Source env file that contains publish keys.",
    )
    parser.add_argument(
        "--targets",
        type=str,
        nargs="*",
        default=[str(path) for path in DEFAULT_TARGETS],
        help="Target .env files.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source = Path(args.source)
    targets = [Path(item) for item in args.targets]

    if not source.exists():
        raise FileNotFoundError(
            f"Source file not found: {source}\n"
            f"Please copy {PROJECT_ROOT / 'publish.env.example'} to {source} and fill values first."
        )

    source_env = parse_env(source)
    updates = {key: source_env.get(key, "") for key in PUBLISH_KEYS}

    for target in targets:
        upsert_env(target, updates)
        print(f"Synced publish keys -> {target}")


if __name__ == "__main__":
    main()
