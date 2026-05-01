from typing import Any, List, Dict, Optional, TypeVar, Generic
from pathlib import Path
import sys

T = TypeVar('T')


class ArgumentConversionException(Exception):
    def __init__(self, value: str, target_type: type, message: str = ""):
        self.value = value
        self.target_type = target_type
        self.message = message
        super().__init__(f"Cannot convert '{value}' to {target_type.__name__}: {message}")


class ValueConverter(Generic[T]):
    def convert(self, value: str) -> T:
        raise NotImplementedError

    def validate(self, value: str) -> bool:
        raise NotImplementedError


class IntegerConverter(ValueConverter[int]):
    def convert(self, value: str) -> int:
        try:
            return int(value)
        except ValueError:
            raise ArgumentConversionException(value, int, "Not a valid integer")

    def validate(self, value: str) -> bool:
        try:
            int(value)
            return True
        except ValueError:
            return False


class PathConverter(ValueConverter[Path]):
    def convert(self, value: str) -> Path:
        return Path(value)

    def validate(self, value: str) -> bool:
        try:
            Path(value)
            return True
        except:
            return False


class StringConverter(ValueConverter[str]):
    def convert(self, value: str) -> str:
        return value

    def validate(self, value: str) -> bool:
        return True


class PathProperties:
    def __init__(self, *args):
        self.properties = args


class OptionSpec(Generic[T]):
    def __init__(self, name: str, accepts_arg: bool = False):
        self.short = False
        self.aliases = None
        self.name = name
        self.accepts_arg = accepts_arg
        self.description = ""
        self.required = False
        self.default_values: List[T] = []
        self.value_converter: Optional[ValueConverter[T]] = None
        self.is_help = False
        self.aliases: List[str] = []
        self.without_option_char = False

    def withRequiredArg(self) -> 'OptionSpec[T]':
        self.accepts_arg = True
        return self

    def withOptionalArg(self) -> 'OptionSpec[T]':
        self.accepts_arg = True
        return self

    def describedAs(self, description: str) -> 'OptionSpec[T]':
        self.description = description
        return self

    def ofType(self, type_class: type) -> 'OptionSpec[T]':
        if type_class == int:
            self.value_converter = IntegerConverter()
        elif type_class == str:
            self.value_converter = StringConverter()
        elif type_class == Path:
            self.value_converter = PathConverter()
        return self

    def withValuesConvertedBy(self, converter: ValueConverter[T]) -> 'OptionSpec[T]':
        self.value_converter = converter
        return self

    def defaultsTo(self, *defaults: T) -> 'OptionSpec[T]':
        self.default_values = list(defaults)
        return self

    def requiredIf(self, required: bool = True) -> 'OptionSpec[T]':
        self.required = required
        return self

    def forHelp(self) -> 'OptionSpec[T]':
        self.is_help = True
        return self

    def withoutArgChar(self) -> 'OptionSpec[T]':
        self.without_option_char = True
        return self

    def allowShort(self):
        self.short = True

class OptionParser:
    def __init__(self):
        self._option_specs: Dict[str, OptionSpec] = {}
        self._short_options: Dict[str, str] = {}
        self._recognized_options: Dict[str, OptionSpec] = {}
        self._parsed_options: Dict[str, List[Any]] = {}
        self._non_options: List[str] = []
        self._errors: List[str] = []

    def accepts(self, option: str, *aliases: str) -> OptionSpec:
        spec = OptionSpec(option)
        self._recognized_options[option] = spec

        for alias in aliases:
            self._recognized_options[alias] = spec
            spec.aliases.append(alias)

        if len(option) == 1:
            self._short_options[option] = option
        else:
            for alias in aliases:
                self._short_options[alias] = option

        return spec

    def acceptsAll(self, options: List[str], description: str = "") -> OptionSpec:
        if not options:
            raise ValueError("Options list cannot be empty")

        spec = OptionSpec(options[0])
        spec.description = description

        for option in options:
            self._recognized_options[option] = spec
            if option != options[0]:
                spec.aliases.append(option)

        return spec

    def nonOptions(self) -> OptionSpec[str]:
        spec = OptionSpec[str]("nonOptions")
        spec.accepts_arg = True
        return spec

    def _parse_single_token(self, token: str, tokens: List[str], index: int) -> int:
        if token.startswith("--"):
            option_name = token[2:]
            if option_name in self._recognized_options:
                spec = self._recognized_options[option_name]
                return self._process_option(spec, option_name, tokens, index)
            else:
                return self._handle_non_option(token, tokens, index)
        elif token.startswith("-"):
            if len(token) > 1 and (token[1] in self._short_options):
                option_name = self._short_options[token[1:]]
                spec = self._recognized_options[option_name]
                return self._process_option(spec, option_name, tokens, index)
            else:
                return self._handle_non_option(token, tokens, index)

        else:
            return self._handle_non_option(token, tokens, index)

    def _handle_non_option(self, token: str, tokens: List[str], index: int) -> int:
        for name, spec in self._recognized_options.items():
            if spec.without_option_char and spec.name == token:
                return self._process_option(spec, name, tokens, index)
        else:
            self._non_options.append(token)
            return index + 1

    def _process_option(self, spec: OptionSpec, option_name: str, tokens: List[str], index: int) -> int:
        if spec.accepts_arg and index + 1 < len(tokens) and not tokens[index + 1].startswith("-"):
            arg_value = tokens[index + 1]
            if spec.value_converter:
                try:
                    converted = spec.value_converter.convert(arg_value)
                    self._add_option_value(option_name, converted)
                except ArgumentConversionException as e:
                    self._errors.append(str(e))
            else:
                self._add_option_value(option_name, arg_value)
            return index + 2
        else:
            self._add_option_value(option_name, True)
            return index + 1

    def _add_option_value(self, option_name: str, value: Any):
        if option_name not in self._parsed_options:
            self._parsed_options[option_name] = []
        self._parsed_options[option_name].append(value)

    def parse(self, args: Optional[List[str]] = None) -> 'OptionSet':
        if args is None:
            args = sys.argv[1:]

        self._parsed_options.clear()
        self._non_options.clear()
        self._errors.clear()

        i = 0
        while i < len(args):
            i = self._parse_single_token(args[i], args, i)

        for name, spec in self._recognized_options.items():
            if spec.required and name not in self._parsed_options:
                self._errors.append(f"Required option '--{name}' not provided")

        return OptionSet(self._recognized_options, self._parsed_options, self._non_options, self._errors)

    def printHelp(self, out_stream=None):
        if out_stream is None:
            out_stream = sys.stdout

        out_stream.write("Usage: python pymcx.py [options] [non-options]\n")
        out_stream.write("\nOptions:\n")

        seen_options = set()
        for name, spec in self._recognized_options.items():
            if spec.is_help:
                continue

            if name in seen_options:
                continue

            seen_options.add(name)
            for alias in spec.aliases if spec.aliases else []:
                seen_options.add(alias)

            option_names = []
            if len(name) > 1:
                option_names.append(f"--{name}")
            else:
                option_names.append(f"-{name}")

            for alias in spec.aliases:
                option_names.append(f"-{alias}")

            option_str = ", ".join(option_names)

            if spec.accepts_arg:
                option_str += f" <arg>"

            if spec.default_values:
                default_strs = [str(d) for d in spec.default_values]
                default_str = ", ".join(default_strs)
                if spec.description:
                    out_stream.write(f"  {option_str:30} {spec.description} (default: {default_str})\n")
                else:
                    out_stream.write(f"  {option_str:30} (default: {default_str})\n")
            else:
                if spec.description:
                    out_stream.write(f"  {option_str:30} {spec.description}\n")
                else:
                    out_stream.write(f"  {option_str}\n")

        help_specs = [(name, spec) for name, spec in self._recognized_options.items() if spec.is_help]
        if help_specs:
            name, spec = help_specs[0]
            option_names = []
            if len(name) > 1:
                option_names.append(f"--{name}")
            else:
                option_names.append(f"-{name}")

            for alias in spec.aliases:
                option_names.append(f"-{alias}")

            option_str = ", ".join(option_names)
            out_stream.write(f"  {option_str:30} Display this help message\n")

        out_stream.write("\nExamples:\n")
        out_stream.write("  python pymcx.py --nogui --port 25565\n")
        out_stream.write("  python pymcx.py -h\n")
        out_stream.write("  python pymcx.py --initSettings --bonusChest\n")


class OptionSet:
    def __init__(self, recognized_options: Dict[str, OptionSpec],
                 parsed_options: Dict[str, List[Any]],
                 non_options: List[str],
                 errors: List[str]):
        self._recognized_options = recognized_options
        self._parsed_options = parsed_options
        self._non_options = non_options
        self._errors = errors

    def has(self, option: str | OptionSpec[Any]) -> bool:
        if isinstance(option, OptionSpec):
            option = option.name
        if option in self._parsed_options:
            return True
        if option in self._recognized_options:
            spec = self._recognized_options[option]
            for alias in [option] + spec.aliases:
                if alias in self._parsed_options:
                    return True
        return False

    def valueOf(self, option_spec: OptionSpec[T]) -> Optional[T]:
        names = [option_spec.name] + option_spec.aliases
        for name in names:
            if name in self._parsed_options and self._parsed_options[name]:
                return self._parsed_options[name][0]
        if option_spec.default_values:
            return option_spec.default_values[0]
        return None

    def valuesOf(self, option_spec: OptionSpec[T]) -> List[T]:
        names = [option_spec.name] + option_spec.aliases
        result = []
        for name in names:
            if name in self._parsed_options:
                result.extend(self._parsed_options[name])
        if not result and option_spec.default_values:
            return option_spec.default_values
        return result

    def nonOptionArguments(self) -> List[str]:
        return self._non_options

    def hasOptions(self) -> bool:
        return bool(self._parsed_options)

    def hasErrors(self) -> bool:
        return bool(self._errors)

    def errorMessages(self) -> List[str]:
        return self._errors
