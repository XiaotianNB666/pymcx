import logging
import os
import platform
from io import StringIO
from pathlib import Path
from typing import Dict, Callable

import GPUtil
import cpuinfo
import psutil

LOGGER = logging.getLogger(__name__)

MEBI = 1024 * 1024
GIGA = 1000000000

OPERATING_SYSTEM = f"{platform.system()} {platform.release()} ({platform.machine()})"
PYTHON_VERSION = f"{platform.python_version()}, {platform.python_implementation()}"
PYTHON_INTERPRETER_VERSION = f"{platform.python_implementation()} {platform.python_version()}, {platform.python_compiler()}"


class SystemDetails:
    def __init__(self):
        self.sections: Dict[str, str] = {}
        self._init_base_info()

    def _init_base_info(self):
        self.add_section("Python Version", platform.python_version())
        self.add_section("Python Implementation", platform.python_implementation())
        self.add_section("Operating System", OPERATING_SYSTEM)
        self.add_section("Python Version Detail", PYTHON_VERSION)
        self.add_section("Python Interpreter", PYTHON_INTERPRETER_VERSION)
        self.add_section("Memory", self._get_memory_info())
        self.add_section("CPUs", str(os.cpu_count() or 1))
        self._try_add_group("hardware", self._add_hardware_group)
        self.add_section("Python Flags", self._get_python_flags())

    def add_section(self, name: str, value: str):
        self.sections[name] = value

    def add_section_supplier(self, name: str, value_supplier: Callable[[], str]):
        try:
            self.add_section(name, value_supplier())
        except Exception as e:
            LOGGER.warning("Failed to get system info for %s", name, exc_info=e)
            self.add_section(name, "ERR")

    @staticmethod
    def _get_memory_info() -> str:
        import psutil
        mem = psutil.virtual_memory()
        total_gb = mem.total / (1024 ** 3)
        available_gb = mem.available / (1024 ** 3)
        used_gb = mem.used / (1024 ** 3)
        return f"{mem.used:,} bytes ({used_gb:.2f} GiB) / {mem.total:,} bytes ({total_gb:.2f} GiB) available: {mem.available:,} bytes ({available_gb:.2f} GiB)"

    @staticmethod
    def _get_python_flags() -> str:
        import sys
        flags = []
        if hasattr(sys, 'abiflags'):
            flags.append(sys.abiflags)
        if hasattr(sys, 'dont_write_bytecode') and sys.dont_write_bytecode:
            flags.append("dont_write_bytecode")
        if hasattr(sys, 'hash_randomization') and sys.hash_randomization:
            flags.append("hash_randomization")
        return f"{len(flags)} total; {' '.join(flags)}"

    def _try_add_group(self, name: str, adder: Callable):
        try:
            adder()
        except Exception as e:
            LOGGER.warning("Failed retrieving info for group %s", name, exc_info=e)

    def _add_hardware_group(self):
        self._try_add_group("processor", self._add_processor_group)
        self._try_add_group("graphics", self._add_graphics_card_group)
        self._try_add_group("memory", self._add_global_memory_group)
        self._try_add_group("storage", self._add_storage_group)

    @staticmethod
    def to_mebibytes(bytes_val: int) -> float:
        return bytes_val / MEBI

    def _add_physical_memory_group(self, svmem):
        for i, (bank_label, bank_info) in enumerate(getattr(svmem, '_asdict', lambda: {})().items()):
            if 'size' in str(bank_info).lower():
                string = f"Memory slot #{i} "
                if hasattr(bank_info, 'size'):
                    self.add_section_supplier(f"{string}capacity (MiB)",
                                              lambda b=bank_info: f"{self.to_mebibytes(b.size):.2f}")

    def _add_virtual_memory_group(self, svmem):
        self.add_section_supplier("Virtual memory total (MiB)",
                                  lambda: f"{self.to_mebibytes(svmem.total):.2f}")
        self.add_section_supplier("Virtual memory used (MiB)",
                                  lambda: f"{self.to_mebibytes(svmem.used):.2f}")
        self.add_section_supplier("Virtual memory available (MiB)",
                                  lambda: f"{self.to_mebibytes(svmem.available):.2f}")
        swap = psutil.swap_memory()
        self.add_section_supplier("Swap memory total (MiB)",
                                  lambda: f"{self.to_mebibytes(swap.total):.2f}")
        self.add_section_supplier("Swap memory used (MiB)",
                                  lambda: f"{self.to_mebibytes(swap.used):.2f}")

    def _add_global_memory_group(self):
        try:
            svmem = psutil.virtual_memory()
            self._try_add_group("physical memory", lambda: self._add_physical_memory_group(svmem))
            self._try_add_group("virtual memory", lambda: self._add_virtual_memory_group(svmem))
        except Exception as e:
            LOGGER.warning("Failed to get memory info", exc_info=e)

    def _add_graphics_card_group(self):
        try:
            gpus = GPUtil.getGPUs()
            for i, gpu in enumerate(gpus):
                string = f"Graphics card #{i} "
                self.add_section(f"{string}name", gpu.name)
                self.add_section(f"{string}driver", gpu.driver)
                self.add_section_supplier(f"{string}VRAM (MiB)",
                                          lambda g=gpu: f"{g.memoryTotal:.2f}")
                self.add_section_supplier(f"{string}VRAM used (MiB)",
                                          lambda g=gpu: f"{g.memoryUsed:.2f}")
        except Exception as e:
            LOGGER.warning("Failed to get GPU info", exc_info=e)
            self.add_section("Graphics", "Not available")

    def _add_processor_group(self):
        try:
            info = cpuinfo.get_cpu_info()
            self.add_section("Processor Vendor", info.get('vendor_id_raw', 'Unknown'))
            self.add_section("Processor Name", info.get('brand_raw', 'Unknown'))
            self.add_section("Architecture", info.get('arch_string_raw', 'Unknown'))
            freq_ghz = info.get('hz_actual_friendly', '0').replace(' GHz', '')
            self.add_section("Frequency (GHz)",
                             f"{float(freq_ghz):.2f}" if freq_ghz.replace('.', '').isdigit() else "Unknown")
            self.add_section("Number of physical CPUs", str(psutil.cpu_count(logical=False) or 1))
            self.add_section("Number of logical CPUs", str(psutil.cpu_count(logical=True) or 1))
        except Exception as e:
            LOGGER.warning("Failed to get CPU info", exc_info=e)
            self.add_section("Processor", platform.processor() or "Unknown")

    def _add_storage_group(self):
        self._add_storage_section("tempdir", lambda: os.environ.get('TMPDIR') or os.environ.get('TEMP') or '/tmp')
        self._add_storage_section("homedir", lambda: str(Path.home()))
        self._add_storage_section("cwd", lambda: str(Path.cwd()))

    def _add_storage_section(self, name: str, path_supplier: Callable[[], str]):
        section_name = f"Space in storage for {name} (MiB)"
        try:
            path_str = path_supplier()
            if not path_str:
                self.add_section(section_name, "<path not set>")
                return

            try:
                path_obj = Path(path_str)
                if not path_obj.exists():
                    self.add_section(section_name, "<path does not exist>")
                    return

                usage = psutil.disk_usage(str(path_obj))
                self.add_section(section_name,
                                 f"available: {self.to_mebibytes(usage.free):.2f}, "
                                 f"total: {self.to_mebibytes(usage.total):.2f}")
            except (OSError, PermissionError) as e:
                LOGGER.warning("%s is not accessible: %s", name, e)
                self.add_section(section_name, "<inaccessible>")
        except Exception as e:
            LOGGER.warning("Failed retrieving storage space for %s", name, exc_info=e)
            self.add_section(section_name, "ERR")

    def write_to(self, string_builder: StringIO):
        string_builder.write("-- System Details -- \n")
        string_builder.write("Details:")
        for name, value in self.sections.items():
            string_builder.write("\n\t")
            string_builder.write(name)
            string_builder.write(": ")
            string_builder.write(value)

    def collect(self) -> str:
        return "\n".join(f"{key}: {value}" for key, value in self.sections.items())
