"""RegiConfig：神柱刷闪的配置。"""

from control_switch.config import BaseConfig


class RegiConfig(BaseConfig):
    """神柱刷闪的配置。"""

    # 每次把神柱出场时截到的图都存下来，用来核对闪光有没有认错。核对完改成 False，不然图会一直变多
    save_appearance = True
