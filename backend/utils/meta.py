import json
from pathlib import Path

def load_meta(video_dir: Path) -> dict:
    with open(video_dir / "meta.json", "r") as f:
        return json.load(f)

def save_meta(video_dir: Path, meta: dict):
    with open(video_dir / "meta.json", "w") as f:
        json.dump(meta, f, indent=2)
