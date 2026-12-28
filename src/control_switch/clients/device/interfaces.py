"""设备的三个接口：取图、按键、读写内存，和 switches.toml 里每一项可以写的值。具体用什么硬件实现，由 clients/device 下的其他模块决定。"""

from typing import ClassVar, Literal, Protocol, get_args

from control_switch.types import Button, Picture, Side

# switches.toml 里每一项可以写的值，第一个是不写时的默认值
ScreenKind = Literal["botbase", "capture"]
ControllerKind = Literal["botbase", "serial"]
MemoryKind = Literal["botbase", "none"]
ConnectionKind = Literal["wifi", "usb"]


def check_button(button: str) -> None:
    """按键名不在 Button 里抛 ValueError。每种手柄的实现在发按键之前都调它，写错名字时反应一样。"""
    if button not in get_args(Button):
        raise ValueError(f"不认识的按键名：{button}")


def check_side(side: str) -> None:
    """摇杆名不在 Side 里抛 ValueError。"""
    if side not in get_args(Side):
        raise ValueError(f"side 只能是 LEFT 或 RIGHT，现在是 {side}")


class ImageSource(Protocol):
    """取图。"""

    def grab(self) -> Picture:
        """截一张当前画面：JPEG 字节，或者 BGR 数组。"""
        ...

    def close(self) -> None: ...


class Controller(Protocol):
    """按键和摇杆。实现它的类要显式继承，STICK_MAX 从这里继承下来。

    按键名、摇杆名只能是 types 里 Button、Side 列出的那些；十字键（DUP 等）和普通按键一样可以 click、press、release。
    传进来的名字不在里面时（没经过类型检查的调用），所有实现都抛 ValueError。
    """

    # 摇杆坐标的范围是 -STICK_MAX 到 STICK_MAX
    STICK_MAX: ClassVar[int] = 0x7FFF

    def click(self, button: Button, delay: float = 0.15) -> None:
        """按一下按键（按下再松开），然后等 delay 秒。"""
        ...

    def stick(self, side: Side, x: int, y: int, hold: float) -> None:
        """把摇杆推到 (x, y)，保持 hold 秒，再回中。"""
        ...

    def press(self, button: Button) -> None:
        """按住按键，直到 release。"""
        ...

    def release(self, button: Button) -> None:
        """松开按键。"""
        ...

    def press_stick(self, side: Side, x: int, y: int) -> None:
        """把摇杆推到 (x, y) 并一直保持，直到 release_stick。"""
        ...

    def release_stick(self, side: Side) -> None:
        """摇杆回中。"""
        ...

    def close(self) -> None: ...


class Memory(Protocol):
    """读写游戏内存。"""

    def title_id(self) -> str:
        """当前前台游戏的 Title ID，16 位十六进制文本；没有游戏在运行时返回空字符串。"""
        ...

    def peek(self, offset: int, size: int) -> bytes:
        """读游戏 heap 上 offset 处的 size 个字节。"""
        ...

    def poke(self, offset: int, data: bytes) -> None:
        """把 data 写到游戏 heap 上 offset 处（和 peek 同一个基址）。"""
        ...

    def pointer_all(self, jumps: list[int]) -> int:
        """按指针链算出绝对地址，不读数据。"""
        ...

    def peek_absolute(self, address: int, size: int) -> bytes:
        """读绝对地址 address 处的 size 个字节。"""
        ...

    def poke_absolute(self, address: int, data: bytes) -> None:
        """把 data 写到绝对地址 address。"""
        ...

    def close(self) -> None: ...
