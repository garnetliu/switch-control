"""设备出错。"""


class DeviceCheckError(RuntimeError):
    """设备检查没通过，报错开头写明是哪一类：取图、按键、内存。"""
