"""全部的错误类型。抛错的地方从这里导入；__main__ 接住全部，脚本只接自己要处理的。"""

from .screenshot import Screenshot


class SwitchesError(ValueError):
    """switches.toml 写错了：缺了要写的项、值不对、有不认识的项。"""


class DeviceOpenError(Exception):
    """设备打不开：采集卡、串口打不开，单片机没回应，botbase 连不上。报错里写明是哪一样、怎么查。"""


class MachineBusyError(RuntimeError):
    """这台机器已经被别的运行占着，报错里写明是被谁占的。"""


class RunFileError(ValueError):
    """这次运行的 main.toml 写错了：没有这个文件、格式不对、没有 script、team 写得不对。"""


class CancelledError(Exception):
    """这次运行被叫停了（别的机器出错、收到终止信号），不是这台机器自己的错。原因在叫停的时候记进日志。"""


class ScreenError(Exception):
    """画面不对。screenshots 是这一次等待（或者看一眼）截到的图，按截的顺序。"""

    def __init__(self, message: str, screenshots: list[Screenshot]) -> None:
        super().__init__(message)
        self.screenshots = screenshots


class WaitTimeoutError(ScreenError, TimeoutError):
    """等了很久画面没有等到。"""


class ScreenMismatchError(ScreenError):
    """现在的画面不是要的那个。"""
