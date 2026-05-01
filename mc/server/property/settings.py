import logging
from typing import Dict, Any, Optional, Callable, TypeVar, Generic
from pathlib import Path

LOGGER = logging.getLogger(__name__)
T = TypeVar('T')
V = TypeVar('V')


class Settings(Generic[T]):
    def __init__(self, properties: Dict[str, str]):
        self.properties = properties.copy()

    @staticmethod
    def load_from_file(file_path: Path) -> Dict[str, str]:
        if not file_path.exists():
            return {}
        try:
            with file_path.open('r', encoding='utf-8') as f:
                content = f.read()
                properties = {}
                for line in content.splitlines():
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        properties[key.strip()] = value.strip()
                return properties
        except UnicodeDecodeError:
            LOGGER.info(f"Failed to load properties as UTF-8 from {file_path}, trying latin-1")
            try:
                with file_path.open('r', encoding='latin-1') as f:
                    content = f.read()
                    properties = {}
                    for line in content.splitlines():
                        line = line.strip()
                        if line and not line.startswith('#') and '=' in line:
                            key, value = line.split('=', 1)
                            properties[key.strip()] = value.strip()
                    return properties
            except Exception as e:
                LOGGER.error(f"Failed to load properties as latin-1 from {file_path}", exc_info=e)
                return {}
        except Exception as e:
            LOGGER.error(f"Failed to load properties from {file_path}", exc_info=e)
            return {}

    def store(self, output_path: Path):
        try:
            with output_path.open('w', encoding='utf-8') as f:
                f.write("# Minecraft server properties\n")
                for key, value in self.properties.items():
                    f.write(f"{key}={value}\n")
        except Exception as e:
            LOGGER.error(f"Failed to store properties to {output_path}", exc_info=e)

    @staticmethod
    def _wrap_number_deserializer(inner: Callable[[str], V]) -> Callable[[str], Optional[V]]:
        def wrapper(s: str) -> Optional[V]:
            try:
                return inner(s)
            except (ValueError, TypeError):
                return None

        return wrapper

    @staticmethod
    def _dispatch_number_or_string(int_deserializer: Callable[[int], Optional[V]],
                                   string_deserializer: Callable[[str], Optional[V]]) -> Callable[[str], Optional[V]]:
        def wrapper(s: str) -> Optional[V]:
            try:
                return int_deserializer(int(s))
            except (ValueError, TypeError):
                return string_deserializer(s)

        return wrapper

    def _get_string_raw(self, key: str) -> Optional[str]:
        return self.properties.get(key)

    def get_legacy(self, key: str, deserializer: Callable[[str], V]) -> Optional[V]:
        value = self._get_string_raw(key)
        if value is None:
            return None
        self.properties.pop(key, None)
        return deserializer(value)

    def get(self, key: str, deserializer: Callable[[str], Optional[V]],
            serializer: Callable[[V], str], default_value: V) -> V:
        value = self._get_string_raw(key)
        result = deserializer(value) if value is not None else None
        if result is None:
            result = default_value
        self.properties[key] = serializer(result)
        return result

    def get_mutable(self, key: str, deserializer: Callable[[str], Optional[V]],
                    serializer: Callable[[V], str], default_value: V) -> 'MutableValue[V]':
        value = self._get_string_raw(key)
        result = deserializer(value) if value is not None else None
        if result is None:
            result = default_value
        self.properties[key] = serializer(result)
        return MutableValue(self, key, result, serializer)

    def get_with_validator(self, key: str, deserializer: Callable[[str], Optional[V]],
                           validator: Callable[[V], V], serializer: Callable[[V], str],
                           default_value: V) -> V:
        return self.get(
            key,
            lambda s: validator(deserializer(s)) if deserializer(s) is not None else None,
            serializer,
            default_value
        )

    def get_simple(self, key: str, deserializer: Callable[[str], V], default_value: V) -> V:
        return self.get(key, deserializer, str, default_value)

    def get_mutable_simple(self, key: str, deserializer: Callable[[str], V], default_value: V) -> 'MutableValue[V]':
        return self.get_mutable(key, deserializer, str, default_value)

    def get_string(self, key: str, default_value: str) -> str:
        return self.get(key, lambda x: x, lambda x: x, default_value)

    def get_legacy_string(self, key: str) -> Optional[str]:
        return self.get_legacy(key, lambda x: x)

    def get_int(self, key: str, default_value: int) -> int:
        return self.get(key, self._wrap_number_deserializer(int), str, default_value)

    def get_mutable_int(self, key: str, default_value: int) -> 'MutableValue[int]':
        return self.get_mutable(key, self._wrap_number_deserializer(int), str, default_value)

    def get_mutable_string(self, key: str, default_value: str) -> 'MutableValue[str]':
        return self.get_mutable(key, lambda x: x, lambda x: x, default_value)

    def get_int_with_validator(self, key: str, validator: Callable[[int], int], default_value: int) -> int:
        return self.get_with_validator(
            key,
            self._wrap_number_deserializer(int),
            validator,
            str,
            default_value
        )

    def get_long(self, key: str, default_value: int) -> int:
        return self.get(key, self._wrap_number_deserializer(int), str, default_value)

    def get_boolean(self, key: str, default_value: bool) -> bool:
        return self.get(key, self._parse_boolean, self._serialize_boolean, default_value)

    def get_mutable_boolean(self, key: str, default_value: bool) -> 'MutableValue[bool]':
        return self.get_mutable(key, self._parse_boolean, self._serialize_boolean, default_value)

    def get_legacy_boolean(self, key: str) -> Optional[bool]:
        return self.get_legacy(key, self._parse_boolean)

    def _parse_boolean(self, s: str) -> Optional[bool]:
        if s.lower() in ('true', 'yes', '1'):
            return True
        elif s.lower() in ('false', 'no', '0'):
            return False
        return None

    def _serialize_boolean(self, b: bool) -> str:
        return 'true' if b else 'false'

    def clone_properties(self) -> Dict[str, str]:
        return self.properties.copy()

    def reload(self, registry_access: Any, properties: Dict[str, str]) -> T:
        raise NotImplementedError("Subclasses must implement reload method")


class MutableValue(Generic[V]):
    def __init__(self, settings: Settings, key: str, value: V, serializer: Callable[[V], str]):
        self.settings = settings
        self.key = key
        self.value = value
        self.serializer = serializer

    def get(self) -> V:
        return self.value

    def update(self, registry_access: Any, new_value: V) -> Any:
        properties = self.settings.clone_properties()
        properties[self.key] = self.serializer(new_value)
        return self.settings.reload(registry_access, properties)
