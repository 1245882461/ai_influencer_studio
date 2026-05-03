import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from services.publish_service import auto_publish_from_package, list_export_packages


def resolve_package_path(package_dir: str | None) -> Path:
    if package_dir:
        return Path(package_dir)

    packages = list_export_packages()
    if not packages:
        raise FileNotFoundError("No exported packages found under packages/")
    return packages[0]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Auto publish content package to xhs/weibo/douyin.")
    parser.add_argument(
        "--package-dir",
        type=str,
        default=None,
        help="Absolute package directory path. Defaults to latest package.",
    )
    parser.add_argument(
        "--dry-run",
        type=str,
        default=None,
        help="Override dry-run mode. true/false",
    )
    return parser.parse_args()


def to_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes", "on"}:
        return True
    if normalized in {"false", "0", "no", "off"}:
        return False
    raise ValueError("--dry-run must be true or false")


def main() -> None:
    load_dotenv()
    args = parse_args()
    package_path = resolve_package_path(args.package_dir)
    dry_run = to_bool(args.dry_run)
    result = auto_publish_from_package(package_path, dry_run_override=dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
