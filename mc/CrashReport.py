import gc
import traceback
import io
from datetime import datetime
from pathlib import Path
from typing import Optional, List
import logging
from dataclasses import dataclass
from enum import Enum
import threading

from mc.SystemDetails import SystemDetails

LOGGER = logging.getLogger(__name__)

DATE_TIME_FORMATTER = "%Y-%m-%d %H:%M:%S"


class ReportType(Enum):
    MINECRAFT_CRASH_REPORT = "minecraft_crash"

    @staticmethod
    def add_header_and_nugget(builder: io.StringIO, extra_info: List[str]):
        builder.write("---- Minecraft Crash Report ----\n")
        if extra_info:
            for info in extra_info:
                builder.write(f"// {info}\n")
        builder.write("\n")


@dataclass
class CrashReportSection:
    name: str

    def get_stack_trace(self) -> List[traceback.FrameSummary]:
        return traceback.extract_stack()

    def add_stack_trace(self, builder: io.StringIO):
        builder.write(f"--- {self.name} ---\n")
        for frame in self.get_stack_trace():
            builder.write(f"\tat {frame}\n")

    @staticmethod
    def init_stack_trace(ignored_call_count: int) -> int:
        return len(traceback.extract_stack()) - ignored_call_count

    @staticmethod
    def should_generate_stack_trace(element1, element2) -> bool:
        return True


class CrashException(Exception):
    def __init__(self, report: 'CrashReport'):
        self.report = report
        super().__init__("Crash reported")


class CrashReport:
    LOGGER = LOGGER

    def __init__(self, message: str, cause: Exception):
        self.message = message
        self.cause = cause
        self.other_sections: List[CrashReportSection] = []
        self.file: Optional[Path] = None
        self.has_stack_trace = True
        self.stack_trace: Optional[List[traceback.FrameSummary]] = None
        self.system_details_section = SystemDetails()

    def get_message(self) -> str:
        return self.message

    def get_cause(self) -> Exception:
        return self.cause

    def get_stack_trace_string(self) -> str:
        builder = io.StringIO()
        self._add_details(builder)
        return builder.getvalue()

    def _add_details(self, builder: io.StringIO):
        if (self.stack_trace is None or len(self.stack_trace) <= 0) and self.other_sections:
            section_trace = self.other_sections[0].get_stack_trace()
            self.stack_trace = section_trace[:1] if section_trace else []

        if self.stack_trace and len(self.stack_trace) > 0:
            builder.write("-- Head --\n")
            builder.write(f"Thread: {threading.current_thread().name}\n")
            builder.write("Stacktrace:\n")

            for frame in self.stack_trace:
                builder.write(f"\tat {frame}\n")

            builder.write("\n")

        for section in self.other_sections:
            section.add_stack_trace(builder)
            builder.write("\n\n")

        self.system_details_section.write_to(builder)

    def get_cause_as_string(self) -> str:
        cause = self.cause
        if not str(cause):
            if isinstance(cause, AttributeError):
                cause = AttributeError(self.message)
            elif isinstance(cause, RecursionError):
                cause = RecursionError(self.message)
            elif isinstance(cause, MemoryError):
                cause = MemoryError(self.message)

        with io.StringIO() as string_writer:
            traceback.print_exception(type(cause), cause, cause.__traceback__, file=string_writer)
            return string_writer.getvalue()

    def as_string(self, report_type: ReportType, extra_info: List[str] = None) -> str:
        if extra_info is None:
            extra_info = []

        builder = io.StringIO()
        report_type.add_header_and_nugget(builder, extra_info)
        builder.write(f"Time: {datetime.now().strftime(DATE_TIME_FORMATTER)}\n")
        builder.write(f"Description: {self.message}\n\n")
        builder.write(self.get_cause_as_string())
        builder.write("\n\nA detailed walkthrough of the error, its code path and all known details is as follows:\n")
        builder.write("-" * 87)
        builder.write("\n\n")
        self._add_details(builder)
        return builder.getvalue()

    def get_file(self) -> Optional[Path]:
        return self.file

    def write_to_file(self, path: Path, report_type: ReportType, extra_info: List[str] = None) -> bool:
        if extra_info is None:
            extra_info = []

        if self.file is not None:
            return False

        try:
            if path.parent:
                path.parent.mkdir(parents=True, exist_ok=True)

            crash_text = self.as_string(report_type, extra_info)
            path.write_text(crash_text, encoding='utf-8')

            self.file = path
            return True
        except Exception as e:
            self.LOGGER.error(f"Could not save crash report to {path}", exc_info=e)
            return False

    def get_system_details_section(self) -> SystemDetails:
        return self.system_details_section

    def add_element(self, name: str, ignored_stack_trace_call_count: int = 1) -> CrashReportSection:
        section = CrashReportSection(name)

        if self.has_stack_trace:
            i = section.init_stack_trace(ignored_stack_trace_call_count)
            stack_elements = traceback.extract_tb(self.cause.__traceback__)

            element1 = None
            element2 = None
            j = len(stack_elements) - i

            if j < 0:
                self.LOGGER.error(f"Negative index in crash report handler ({len(stack_elements)}/{i})")

            if stack_elements and 0 <= j < len(stack_elements):
                element1 = stack_elements[j]
                if len(stack_elements) + 1 - i < len(stack_elements):
                    element2 = stack_elements[len(stack_elements) + 1 - i]

            self.has_stack_trace = section.should_generate_stack_trace(element1, element2)

            if stack_elements and len(stack_elements) >= i and 0 <= j < len(stack_elements):
                self.stack_trace = stack_elements[:j]
            else:
                self.has_stack_trace = False

        self.other_sections.append(section)
        return section

    @staticmethod
    def create(cause: Exception, title: str) -> 'CrashReport':
        while isinstance(cause, RuntimeError) and cause.__cause__ is not None:
            cause = cause.__cause__

        if isinstance(cause, CrashException):
            return cause.report

        return CrashReport(title, cause)

    @staticmethod
    def init_crash_report():
        CrashMemoryReserve.allocate()
        report = CrashReport("Don't panic!", Exception("Test exception"))
        report.as_string(ReportType.MINECRAFT_CRASH_REPORT)


class CrashMemoryReserve:
    _reserve: Optional[bytearray] = None
    @classmethod
    def allocate(cls):
        if cls._reserve is None:
            cls._reserve = bytearray(1 * 1024 * 1024)  # Reserve 1 MiB of memory

    @classmethod
    def release(cls):
        cls._reserve = None
        gc.collect()
