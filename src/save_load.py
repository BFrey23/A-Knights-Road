# save_load.py
import json
from pathlib import Path
from typing import Dict, Any, Optional
from player import Player

DEFAULT_SAVE_NAME = "save.json"

def _resolve_save_path(base_dir: Optional[str] = None) -> Path:
    if base_dir:
        return Path(base_dir) / DEFAULT_SAVE_NAME
    return Path(DEFAULT_SAVE_NAME)

def save_game(player: Player, location: str, base_dir: Optional[str] = None) -> str:
    save_file = _resolve_save_path(base_dir)
    data: Dict[str, Any] = {"player": player.to_dict(), "location": location}
    save_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return f"Game saved to {save_file.name}."

def load_game(base_dir: Optional[str] = None) -> Dict[str, Any]:
    save_file = _resolve_save_path(base_dir)
    if not save_file.exists():
        raise FileNotFoundError(f"{save_file.name} not found.")
    data = json.loads(save_file.read_text(encoding="utf-8"))
    return {"player": Player.from_dict(data["player"]), "location": data.get("location")}
