"""外部服务（Discord、PKHeX）、日志、main.toml、设备、截图、文字比对和全部的错误类型。"""

from .device import (
    Botbase,
    CaptureCard,
    Controller,
    Device,
    ImageSource,
    Memory,
    SerialPad,
    Switch,
)
from .discord import Discord
from .errors import (
    CancelledError,
    DeviceOpenError,
    EnvError,
    FlowError,
    GameNotRunningError,
    MachineBusyError,
    MissingDeviceError,
    RunFileError,
    SaveBlockNotFoundError,
    SaveBlockWriteError,
    ScreenError,
    ScreenMismatchError,
    SwitchesError,
    WaitTimeoutError,
)
from .log import Log
from .log_window import LogWindow
from .machine_lock import MachineLock
from .pkhex import Gender, ParsedPokemon, Pkhex
from .run_file import RunFile
from .screenshot import Screenshot
from .template import Template
from .text_matcher import TextMatcher

__all__ = [
    "Botbase",
    "CancelledError",
    "CaptureCard",
    "Controller",
    "Device",
    "DeviceOpenError",
    "Discord",
    "EnvError",
    "FlowError",
    "GameNotRunningError",
    "Gender",
    "ImageSource",
    "Log",
    "LogWindow",
    "MachineBusyError",
    "MachineLock",
    "Memory",
    "MissingDeviceError",
    "ParsedPokemon",
    "Pkhex",
    "RunFile",
    "RunFileError",
    "SaveBlockNotFoundError",
    "SaveBlockWriteError",
    "ScreenError",
    "ScreenMismatchError",
    "Screenshot",
    "SerialPad",
    "Switch",
    "SwitchesError",
    "Template",
    "TextMatcher",
    "WaitTimeoutError",
]
