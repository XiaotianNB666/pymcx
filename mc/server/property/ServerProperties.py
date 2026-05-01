import re
import json
import uuid
import time
import random
import hashlib
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
from enum import Enum
from mc.server.property.settings import Settings
from utils import logger
from utils.decorators import not_implemented


class Difficulty(Enum):
    PEACEFUL = 0
    EASY = 1
    NORMAL = 2
    HARD = 3

    @classmethod
    def by_id(cls, id_val: int) -> 'Difficulty':
        for difficulty in cls:
            if difficulty.value == id_val:
                return difficulty
        return cls.EASY

    @classmethod
    def by_name(cls, name: str) -> 'Difficulty':
        name_upper = name.upper()
        for difficulty in cls:
            if difficulty.name == name_upper:
                return difficulty
        return cls.EASY

    def get_serialized_name(self) -> str:
        return self.name.lower()


class GameType(Enum):
    SURVIVAL = 0
    CREATIVE = 1
    ADVENTURE = 2
    SPECTATOR = 3

    @classmethod
    def by_id(cls, id_val: int) -> 'GameType':
        for gametype in cls:
            if gametype.value == id_val:
                return gametype
        return cls.SURVIVAL

    @classmethod
    def by_name(cls, name: str) -> 'GameType':
        name_upper = name.upper()
        for gametype in cls:
            if gametype.name == name_upper:
                return gametype
        return cls.SURVIVAL

    def get_name(self) -> str:
        return self.name.lower()


class PermissionLevel(Enum):
    GUEST = 0
    MEMBER = 1
    OPERATOR = 2
    CUSTOM = 3

    @classmethod
    def by_id(cls, id_val: int) -> 'PermissionLevel':
        for level in cls:
            if level.value == id_val:
                return level
        return cls.MEMBER


class LevelBasedPermissionSet:
    OWNER = None
    GAMEMASTER = None

    def __init__(self, level: PermissionLevel):
        self.level = level

    @classmethod
    def for_level(cls, permission_level: PermissionLevel) -> 'LevelBasedPermissionSet':
        return cls(permission_level)


class WorldOptions:
    @not_implemented
    def __init__(self, seed: int, generate_structures: bool, bonus_chest: bool):
        self.seed = seed
        self.generate_structures = generate_structures
        self.bonus_chest = bonus_chest

    @staticmethod
    def parse_seed(seed_str: str) -> Optional[int]:
        if not seed_str:
            return None
        try:
            return int(seed_str)
        except ValueError:
            try:
                return int(seed_str, 16)
            except ValueError:
                return None

    @staticmethod
    def random_seed() -> int:
        return random.randint(-9223372036854775808, 9223372036854775807)


class DataPackConfig:
    def __init__(self, enabled: List[str], disabled: List[str]):
        self.enabled = enabled
        self.disabled = disabled


class WorldDataConfiguration:
    DEFAULT = None


class WorldDimensionData:
    LEGACY_PRESET_NAMES = {
        "default": "minecraft:normal",
        "largebiomes": "minecraft:large_biomes"
    }

    def __init__(self, generator_settings: Dict, level_type: str):
        self.generator_settings = generator_settings
        self.level_type = level_type

    def create(self, registries):
        default_preset = "minecraft:normal"

        if self.level_type in self.LEGACY_PRESET_NAMES:
            preset_key = self.LEGACY_PRESET_NAMES[self.level_type]
        else:
            preset_key = self.level_type

        if preset_key == "minecraft:flat":
            pass

        return {}


class DedicatedServerProperties(Settings):
    SHA1 = re.compile(r'^[a-fA-F0-9]{40}$')

    @staticmethod
    def comma_splitter(s: str) -> List[str]:
        return [x.strip() for x in s.split(',') if x.strip()]

    def __init__(self, properties: Dict[str, str]):
        super().__init__(properties)

        self.online_mode = self.get_boolean("online-mode", True)
        self.prevent_proxy_connections = self.get_boolean("prevent-proxy-connections", False)
        self.server_ip = self.get_string("server-ip", "")
        self.allow_flight = self.get_mutable_boolean("allow-flight", False)
        self.motd = self.get_mutable_string("motd", "A Minecraft Server")
        self.code_of_conduct = self.get_boolean("enable-code-of-conduct", False)
        self.bug_report_link = self.get_string("bug-report-link", "")
        self.force_gamemode = self.get_mutable_boolean("force-gamemode", False)
        self.enforce_whitelist = self.get_mutable_boolean("enforce-whitelist", False)

        def dispatch_number_or_string(by_id: Callable[[int], Any], by_name: Callable[[str], Any]) -> Callable[
            [str], Any]:
            def dispatcher(value: str) -> Any:
                try:
                    num = int(value)
                    return by_id(num)
                except ValueError:
                    return by_name(value)

            return dispatcher

        difficulty_deserializer = dispatch_number_or_string(Difficulty.by_id, Difficulty.by_name)
        gamemode_deserializer = dispatch_number_or_string(GameType.by_id, GameType.by_name)

        def difficulty_serializer(diff: Difficulty) -> str:
            return diff.get_serialized_name()

        def gamemode_serializer(gm: GameType) -> str:
            return gm.get_name()

        self.difficulty = self.get_mutable("difficulty", difficulty_deserializer, difficulty_serializer,
                                           Difficulty.EASY)
        self.game_mode = self.get_mutable("gamemode", gamemode_deserializer, gamemode_serializer, GameType.SURVIVAL)

        self.level_name = self.get_string("level-name", "world")
        self.server_port = self.get_int("server-port", 25565)
        self.management_server_enabled = self.get_boolean("management-server-enabled", False)
        self.management_server_host = self.get_string("management-server-host", "localhost")
        self.management_server_port = self.get_int("management-server-port", 0)
        self.management_server_secret = self.get_string("management-server-secret", self._generate_secret_key())
        self.management_server_tls_enabled = self.get_boolean("management-server-tls-enabled", True)
        self.management_server_tls_keystore = self.get_string("management-server-tls-keystore", "")
        self.management_server_tls_keystore_password = self.get_string("management-server-tls-keystore-password", "")
        self.management_server_allowed_origins = self.get_string("management-server-allowed-origins", "")
        self.announce_player_achievements = self.get_legacy_boolean("announce-player-achievements")
        self.enable_query = self.get_boolean("enable-query", False)
        self.query_port = self.get_int("query.port", 25565)
        self.enable_rcon = self.get_boolean("enable-rcon", False)
        self.rcon_port = self.get_int("rcon.port", 25575)
        self.rcon_password = self.get_string("rcon.password", "")
        self.hardcore = self.get_boolean("hardcore", False)
        self.use_native_transport = self.get_boolean("use-native-transport", True)
        self.spawn_protection = self.get_mutable_int("spawn-protection", 16)

        self.op_permissions = self.get_mutable("op-permission-level",
                                               self.deserialize_permission,
                                               self.serialize_permission,
                                               LevelBasedPermissionSet.OWNER)
        self.function_permissions = self.get("function-permission-level",
                                             self.deserialize_permission,
                                             self.serialize_permission,
                                             LevelBasedPermissionSet.GAMEMASTER)

        self.max_tick_time = self.get_int("max-tick-time", 60000)
        self.max_chained_neighbor_updates = self.get_int("max-chained-neighbor-updates", 1000000)
        self.rate_limit_packets_per_second = self.get_int("rate-limit", 0)
        self.view_distance = self.get_mutable_int("view-distance", 10)
        self.simulation_distance = self.get_mutable_int("simulation-distance", 10)
        self.max_players = self.get_mutable_int("max-players", 20)
        self.network_compression_threshold = self.get_int("network-compression-threshold", 256)
        self.broadcast_rcon_to_ops = self.get_boolean("broadcast-rcon-to-ops", True)
        self.broadcast_console_to_ops = self.get_boolean("broadcast-console-to-ops", True)

        def clamp_world_size(v: int) -> int:
            return max(1, min(v, 29999984))

        self.max_world_size = self.get_int_with_validator("max-world-size", clamp_world_size, 29999984)
        self.sync_chunk_writes = self.get_boolean("sync-chunk-writes", True)
        self.region_file_compression = self.get_string("region-file-compression", "deflate")
        self.enable_jmx_monitoring = self.get_boolean("enable-jmx-monitoring", False)
        self.enable_status = self.get_mutable_boolean("enable-status", True)
        self.hide_online_players = self.get_mutable_boolean("hide-online-players", False)

        def clamp_broadcast_range(v: int) -> int:
            return max(10, min(v, 1000))

        self.entity_broadcast_range_percentage = self.get_mutable_int_with_validator(
            "entity-broadcast-range-percentage", clamp_broadcast_range, 100
        )
        self.text_filtering_config = self.get_string("text-filtering-config", "")
        self.text_filtering_version = self.get_int("text-filtering-version", 0)
        self.player_idle_timeout = self.get_mutable_int("player-idle-timeout", 0)
        self.status_heartbeat_interval = self.get_mutable_int("status-heartbeat-interval", 0)
        self.white_list = self.get_mutable_boolean("white-list", False)
        self.enforce_secure_profile = self.get_boolean("enforce-secure-profile", True)
        self.log_ips = self.get_boolean("log-ips", True)
        self.pause_when_empty_seconds = self.get_mutable_int("pause-when-empty-seconds", 60)
        self.accepts_transfers = self.get_mutable_boolean("accepts-transfers", False)

        level_seed = self.get_string("level-seed", "")
        generate_structures = self.get_boolean("generate-structures", True)
        seed = WorldOptions.parse_seed(level_seed) or WorldOptions.random_seed()
        self.world_options = WorldOptions(seed, generate_structures, False)

        generator_settings_json = self.get_string("generator-settings", "{}")
        try:
            generator_settings = json.loads(generator_settings_json)
        except json.JSONDecodeError:
            generator_settings = {}

        level_type = self.get_string("level-type", "default").lower()
        self.world_dimension_data = WorldDimensionData(generator_settings, level_type)

        resource_pack_id = self.get_string("resource-pack-id", "")
        resource_pack = self.get_string("resource-pack", "")
        resource_pack_sha1 = self.get_string("resource-pack-sha1", "")
        resource_pack_hash = self.get_legacy_string("resource-pack-hash")
        require_resource_pack = self.get_boolean("require-resource-pack", False)
        resource_pack_prompt = self.get_string("resource-pack-prompt", "")

        self.server_resource_pack_info = self.get_server_pack_info(
            resource_pack_id, resource_pack, resource_pack_sha1,
            resource_pack_hash, require_resource_pack, resource_pack_prompt
        )

        initial_enabled_packs = self.get_string("initial-enabled-packs", "vanilla")
        initial_disabled_packs = self.get_string("initial-disabled-packs", "")
        self.initial_data_pack_configuration = self.get_datapack_config(
            initial_enabled_packs, initial_disabled_packs
        )

    def get_mutable_int_with_validator(self, key: str, validator: Callable[[int], int], default_value: int):
        return self.get_mutable(
            key,
            self._wrap_number_deserializer(int),
            str,
            validator(default_value)
        )

    @staticmethod
    def from_file(file_path: Path) -> 'DedicatedServerProperties':
        return DedicatedServerProperties(Settings.load_from_file(file_path))

    def reload(self, registry_access: Any, properties: Dict[str, str]) -> 'DedicatedServerProperties':
        return DedicatedServerProperties(properties)

    @staticmethod
    def _generate_secret_key() -> str:
        return hashlib.sha256(str(time.time()).encode()).hexdigest()[:32]

    @staticmethod
    def get_server_pack_info(pack_id: str, url: str, sha1: str, legacy_hash: Optional[str],
                             require_pack: bool, prompt: str) -> Optional[Dict]:
        if not url:
            return None

        if sha1:
            hash_value = sha1
            if legacy_hash:
                logger.warning(
                    "resource-pack-hash is deprecated and found along side resource-pack-sha1. resource-pack-hash will be ignored.")
        elif legacy_hash:
            logger.warning("resource-pack-hash is deprecated. Please use resource-pack-sha1 instead.")
            hash_value = legacy_hash
        else:
            hash_value = ""

        if not hash_value:
            logger.warning(
                "You specified a resource pack without providing a sha1 hash. Pack will be updated on the client only if you change the name of the pack.")
        elif not DedicatedServerProperties.SHA1.match(hash_value):
            logger.warning("Invalid sha1 for resource-pack-sha1")

        parsed_id = None
        if not pack_id:
            parsed_id = uuid.uuid5(uuid.NAMESPACE_URL, url)
            logger.warning(f"resource-pack-id missing, using default of {parsed_id}")
        else:
            try:
                parsed_id = uuid.UUID(pack_id)
            except ValueError:
                logger.warning(f"Failed to parse '{pack_id}' into UUID")
                return None

        return {
            'id': parsed_id,
            'url': url,
            'hash': hash_value,
            'required': require_pack,
            'prompt': prompt
        }

    @staticmethod
    def get_datapack_config(enabled_packs: str, disabled_packs: str) -> DataPackConfig:
        enabled = DedicatedServerProperties.comma_splitter(enabled_packs)
        disabled = DedicatedServerProperties.comma_splitter(disabled_packs)
        return DataPackConfig(enabled, disabled)

    @staticmethod
    def deserialize_permission(value: str) -> Optional[LevelBasedPermissionSet]:
        try:
            permission_level = PermissionLevel.by_id(int(value))
            return LevelBasedPermissionSet.for_level(permission_level)
        except (ValueError, KeyError):
            return None

    @staticmethod
    def serialize_permission(permission: LevelBasedPermissionSet) -> str:
        return str(permission.level.value)

    def create_dimensions(self, registries: Any):
        return self.world_dimension_data.create(registries)


LevelBasedPermissionSet.OWNER = LevelBasedPermissionSet(PermissionLevel.OPERATOR)
LevelBasedPermissionSet.GAMEMASTER = LevelBasedPermissionSet(PermissionLevel.CUSTOM)
WorldDataConfiguration.DEFAULT = DataPackConfig(["vanilla"], [])
