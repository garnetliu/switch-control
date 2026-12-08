"""control_switch.device.base：Screen、Controller、Memory 三个接口。

接口是普通的 Protocol（不能用 isinstance 判断），符不符合由 pyright 检查：
Botbase 显式继承三个接口；tests/conftest.py 的假设备没有继承，这里查它们有没有接口里的每个公开方法、
方法的参数名和接口一样（Devices 里放进假设备时 pyright 也会检查类型）。
"""

import inspect
from collections.abc import Callable
from typing import Any

from control_switch.device.base import Controller, Memory, Screen
from control_switch.device.botbase import Botbase

ConnectionFactory = Callable[..., Any]


def public_methods(protocol: type) -> list[str]:
    """接口里定义的公开方法名。"""
    return [
        name
        for name, value in vars(protocol).items()
        if callable(value) and not name.startswith("_")
    ]


def assert_has_methods(instance: object, protocol: type) -> None:
    """instance 有 protocol 里的每个公开方法，参数名（去掉 self）和接口里的一样。"""
    for name in public_methods(protocol):
        method = getattr(instance, name)
        assert callable(method), f"没有方法 {name}"
        expected = list(inspect.signature(getattr(protocol, name)).parameters)[1:]
        assert list(inspect.signature(method).parameters) == expected, f"{name} 的参数名不一样"


def test_botbase_inherits_screen_controller_and_memory() -> None:
    """Botbase 显式继承了 Screen、Controller、Memory 三个接口。"""
    assert {Screen, Controller, Memory} <= set(Botbase.__mro__)


def test_botbase_instance_has_every_method_of_the_three_interfaces(
    make_connection: ConnectionFactory,
) -> None:
    """Botbase 的实例有 Screen、Controller、Memory 里的每个方法，参数名一样。"""
    botbase = Botbase(make_connection())
    for protocol in (Screen, Controller, Memory):
        assert_has_methods(botbase, protocol)


def test_fake_screen_has_every_method_of_screen(make_screen: Callable[..., Any]) -> None:
    """tests/conftest.py 的假 Screen 有 Screen 里的每个方法，参数名一样。"""
    assert_has_methods(make_screen([b"x"]), Screen)


def test_fake_controller_has_every_method_of_controller(controller: Any) -> None:
    """tests/conftest.py 的假 Controller 有 Controller 里的每个方法，参数名一样。"""
    assert_has_methods(controller, Controller)


def test_fake_memory_has_every_method_of_memory(make_memory: Callable[..., Any]) -> None:
    """tests/conftest.py 的假 Memory 有 Memory 里的每个方法，参数名一样。"""
    assert_has_methods(make_memory(), Memory)
