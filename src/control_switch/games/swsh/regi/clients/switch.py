"""RegiSwitch：神柱刷闪的一台机器。"""

from control_switch.clients import Switch


class RegiSwitch(Switch):
    """神柱刷闪的一台机器，带着只有这台自己用的数据。"""

    # 这次运行遇到了几次神柱
    encounters: int = 0
