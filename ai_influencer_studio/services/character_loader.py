import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
CHARACTERS_DIR = BASE_DIR / "data" / "characters"
REFERENCE_IMAGE_SPECS = [
    {"key": "portrait_front", "file_name": "头像正面.png", "label": "头像正面", "group": "头像基准"},
    {"key": "front_half_body_a", "file_name": "正面半身1.png", "label": "正面半身1", "group": "半身基准"},
    {"key": "front_half_body_b", "file_name": "正面半身2.png", "label": "正面半身2", "group": "半身基准"},
    {"key": "left_45", "file_name": "左45度.png", "label": "左45度", "group": "角度基准"},
    {"key": "right_45", "file_name": "右45度.png", "label": "右45度", "group": "角度基准"},
    {"key": "study_scene_a", "file_name": "工作学习图1.png", "label": "工作学习图1", "group": "工作学习"},
    {"key": "study_scene_b", "file_name": "工作学习图2.png", "label": "工作学习图2", "group": "工作学习"},
    {"key": "daily_scene_a", "file_name": "日常生活图1.png", "label": "日常生活图1", "group": "日常生活"},
    {"key": "daily_scene_b", "file_name": "日常生活图2.png", "label": "日常生活图2", "group": "日常生活"},
    {"key": "cover_mood", "file_name": "封面氛围图.png", "label": "封面氛围图", "group": "封面氛围"},
]


def read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def list_characters() -> list[dict]:
    if not CHARACTERS_DIR.exists():
        return []

    characters: list[dict] = []
    for character_dir in sorted(path for path in CHARACTERS_DIR.iterdir() if path.is_dir()):
        profile_path = character_dir / "profile.json"
        prompts_path = character_dir / "prompts.json"
        if not profile_path.exists() or not prompts_path.exists():
            continue

        profile = read_json(profile_path)
        label = f"{profile.get('character_id', character_dir.name)}_{profile.get('name', character_dir.name)}"
        characters.append(
            {
                "label": label,
                "directory_name": character_dir.name,
                "profile_path": str(profile_path),
                "prompts_path": str(prompts_path),
            }
        )
    return characters


def load_character(directory_name: str) -> tuple[dict, dict]:
    character_dir = CHARACTERS_DIR / directory_name
    profile_path = character_dir / "profile.json"
    prompts_path = character_dir / "prompts.json"
    identity_path = character_dir / "identity.json"

    if not profile_path.exists():
        raise FileNotFoundError(f"未找到角色资料：{profile_path}")
    if not prompts_path.exists():
        raise FileNotFoundError(f"未找到角色提示词：{prompts_path}")

    profile = read_json(profile_path)
    if identity_path.exists():
        profile["identity"] = read_json(identity_path)
    profile["reference_gallery"] = load_reference_gallery(directory_name)

    return profile, read_json(prompts_path)


def load_reference_gallery(directory_name: str) -> dict:
    base_images_dir = CHARACTERS_DIR / directory_name / "base_images"
    items: list[dict] = []
    ready_count = 0

    for spec in REFERENCE_IMAGE_SPECS:
        image_path = base_images_dir / spec["file_name"]
        exists = image_path.exists()
        if exists:
            ready_count += 1
        items.append(
            {
                "key": spec["key"],
                "label": spec["label"],
                "group": spec["group"],
                "file_name": spec["file_name"],
                "exists": exists,
                "path": str(image_path),
            }
        )

    return {
        "base_images_dir": str(base_images_dir),
        "ready_count": ready_count,
        "total_count": len(REFERENCE_IMAGE_SPECS),
        "items": items,
    }
