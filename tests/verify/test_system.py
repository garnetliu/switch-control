"""control_switch.verify.system：Switch 系统画面判断用的区域。"""

from control_switch.verify.system import HOME_HINT


def test_home_hint_is_a_ratio_rect() -> None:
    """HOME_HINT 是 ((左, 上), (右, 下))，数值都在 0 到 1 之间，左小于右、上小于下。"""
    (left, top), (right, bottom) = HOME_HINT
    assert 0 <= left < right <= 1
    assert 0 <= top < bottom <= 1
