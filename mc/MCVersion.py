import json
import uuid
import logging
from typing import Dict, Any
from dataclasses import dataclass

LOGGER = logging.getLogger(__name__)


@dataclass
class SaveVersion:
    world_version: int
    series_id: str


@dataclass
class GameVersion:
    id: str
    name: str
    world_version: SaveVersion
    protocol_version: int
    resource_version: int
    stable: bool


class MinecraftVersion:
    LOGGER = LOGGER

    @staticmethod
    def _create_current():
        return GameVersion(
            uuid.uuid4().hex,
            "1.21.8",
            SaveVersion(4440, "main"),
            0,
            64,
            True
        )

    CURRENT = _create_current()

    @staticmethod
    def _from_json(json_obj: Dict[str, Any]):
        pack_version = json_obj.get("pack_version", {})
        return GameVersion(
            json_obj["id"],
            json_obj["name"],
            SaveVersion(
                json_obj["world_version"],
                json_obj.get("series_id", "main")
            ),
            json_obj["protocol_version"],
            pack_version["resource"],
            json_obj.get("stable", False)
        )

    @staticmethod
    def create():
        try:
            import importlib.resources
            try:
                with importlib.resources.open_text("", "version.json") as f:
                    json_data = json.load(f)
                    return MinecraftVersion._from_json(json_data)
            except FileNotFoundError:
                MinecraftVersion.LOGGER.warning("Missing version information!")
                return MinecraftVersion.CURRENT
        except Exception as e:
            raise RuntimeError("Game version information is corrupt") from e
