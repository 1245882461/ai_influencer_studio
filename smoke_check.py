from __future__ import annotations

import json
import py_compile
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PROJECTS = {
    "ai_influencer_studio": {
        "required_files": [
            "app.py",
            "publish_cli.py",
            "README.md",
            "requirements.txt",
            ".env.example",
            "schemas/content_schema.py",
            "services/character_loader.py",
            "services/package_exporter.py",
            "services/publish_service.py",
            "services/review_service.py",
            "services/llm_service.py",
            "services/image_service.py",
            "services/prompt_builder.py",
        ],
        "source_globs": ["*.py", "schemas/*.py", "services/*.py"],
        "package_files": [
            "meta.json",
            "xhs_title_options.txt",
            "xhs_body.txt",
            "weibo_body.txt",
            "douyin_script.txt",
            "hashtags.txt",
            "image_prompt_cn.txt",
            "image_prompt_en.txt",
            "negative_prompt.txt",
            "ai_disclaimer.txt",
            "review_result.json",
            "publish_status.json",
        ],
    },
    "gpt_web_workflow_studio": {
        "required_files": [
            "app.py",
            "publish_cli.py",
            "README.md",
            "requirements.txt",
            ".env.example",
            "schemas/content_schema.py",
            "services/character_loader.py",
            "services/package_exporter.py",
            "services/parser_service.py",
            "services/prompt_pack_builder.py",
            "services/publish_service.py",
            "services/review_service.py",
        ],
        "source_globs": ["*.py", "schemas/*.py", "services/*.py"],
        "package_files": [
            "meta.json",
            "xhs_title_options.txt",
            "xhs_body.txt",
            "weibo_body.txt",
            "douyin_script.txt",
            "hashtags.txt",
            "image_prompt_cn.txt",
            "image_prompt_en.txt",
            "negative_prompt.txt",
            "ai_disclaimer.txt",
            "web_raw_response.txt",
            "review_result.json",
            "publish_status.json",
        ],
    },
}
CHARACTER_JSON_FILES = ["profile.json", "identity.json", "prompts.json"]


@dataclass
class CheckResult:
    level: str
    scope: str
    message: str


def ok(scope: str, message: str) -> CheckResult:
    return CheckResult("OK", scope, message)


def warn(scope: str, message: str) -> CheckResult:
    return CheckResult("WARN", scope, message)


def fail(scope: str, message: str) -> CheckResult:
    return CheckResult("FAIL", scope, message)


def check_project(project_name: str, config: dict) -> list[CheckResult]:
    project_dir = ROOT / project_name
    results: list[CheckResult] = []
    if not project_dir.exists():
        return [fail(project_name, f"missing project directory: {project_dir}")]

    for relative in config["required_files"]:
        path = project_dir / relative
        results.append(ok(project_name, f"found {relative}") if path.exists() else fail(project_name, f"missing {relative}"))

    results.extend(check_python_sources(project_name, project_dir, config["source_globs"]))
    results.extend(check_characters(project_name, project_dir))
    results.extend(check_latest_package(project_name, project_dir, config["package_files"]))
    results.append(check_venv_python(project_name, project_dir))
    return results


def check_python_sources(project_name: str, project_dir: Path, globs: list[str]) -> list[CheckResult]:
    results: list[CheckResult] = []
    source_files: list[Path] = []
    for pattern in globs:
        source_files.extend(project_dir.glob(pattern))

    for path in sorted(set(source_files)):
        relative = path.relative_to(project_dir)
        try:
            py_compile.compile(str(path), doraise=True)
            results.append(ok(project_name, f"syntax ok: {relative}"))
        except py_compile.PyCompileError as exc:
            results.append(fail(project_name, f"syntax failed: {relative}: {exc.msg}"))
    return results


def check_characters(project_name: str, project_dir: Path) -> list[CheckResult]:
    characters_dir = project_dir / "data" / "characters"
    if not characters_dir.exists():
        return [fail(project_name, "missing data/characters")]

    character_dirs = [path for path in characters_dir.iterdir() if path.is_dir()]
    if not character_dirs:
        return [fail(project_name, "no character directories found")]

    results: list[CheckResult] = [ok(project_name, f"characters found: {len(character_dirs)}")]
    for character_dir in sorted(character_dirs):
        scope = f"{project_name}:{character_dir.name}"
        for file_name in CHARACTER_JSON_FILES:
            path = character_dir / file_name
            if not path.exists():
                results.append(fail(scope, f"missing {file_name}"))
                continue
            try:
                json.loads(path.read_text(encoding="utf-8"))
                results.append(ok(scope, f"json ok: {file_name}"))
            except json.JSONDecodeError as exc:
                results.append(fail(scope, f"json invalid: {file_name}: {exc}"))

        base_images = character_dir / "base_images"
        image_count = len([path for path in base_images.glob("*") if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}])
        if image_count >= 3:
            results.append(ok(scope, f"reference images: {image_count}"))
        else:
            results.append(warn(scope, f"reference images low: {image_count}"))
    return results


def check_latest_package(project_name: str, project_dir: Path, required_files: list[str]) -> list[CheckResult]:
    packages_dir = project_dir / "packages"
    if not packages_dir.exists():
        return [warn(project_name, "packages directory missing")]

    package_dirs = sorted([path for path in packages_dir.iterdir() if path.is_dir()], reverse=True)
    if not package_dirs:
        return [warn(project_name, "no exported packages found")]

    latest = package_dirs[0]
    results = [ok(project_name, f"latest package: {latest.name}")]
    for file_name in required_files:
        path = latest / file_name
        results.append(ok(project_name, f"package has {file_name}") if path.exists() else fail(project_name, f"latest package missing {file_name}"))
    return results


def check_venv_python(project_name: str, project_dir: Path) -> CheckResult:
    python_path = project_dir / ".venv" / "Scripts" / "python.exe"
    if not python_path.exists():
        return warn(project_name, "venv python missing")

    try:
        completed = subprocess.run(
            [str(python_path), "--version"],
            cwd=str(project_dir),
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
    except Exception as exc:
        return warn(project_name, f"venv python could not start: {exc}")

    output = (completed.stdout or completed.stderr).strip()
    if completed.returncode == 0:
        return ok(project_name, f"venv python starts: {output}")
    return warn(project_name, f"venv python failed: {output or 'no output'}")


def print_results(results: list[CheckResult]) -> int:
    severity_order = {"FAIL": 0, "WARN": 1, "OK": 2}
    for result in sorted(results, key=lambda item: (severity_order[item.level], item.scope, item.message)):
        print(f"[{result.level}] {result.scope} - {result.message}")

    fail_count = sum(1 for item in results if item.level == "FAIL")
    warn_count = sum(1 for item in results if item.level == "WARN")
    ok_count = sum(1 for item in results if item.level == "OK")
    print(f"\nSummary: {ok_count} ok, {warn_count} warnings, {fail_count} failures")
    return 1 if fail_count else 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    results: list[CheckResult] = []
    for project_name, config in PROJECTS.items():
        results.extend(check_project(project_name, config))

    publish_example = ROOT / "publish.env.example"
    sync_script = ROOT / "sync_publish_env.py"
    results.append(ok("root", "found publish.env.example") if publish_example.exists() else fail("root", "missing publish.env.example"))
    results.append(ok("root", "found sync_publish_env.py") if sync_script.exists() else fail("root", "missing sync_publish_env.py"))
    return print_results(results)


if __name__ == "__main__":
    raise SystemExit(main())