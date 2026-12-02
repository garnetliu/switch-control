from control_switch.actions import read_stable
from control_switch.verify import ImageChecker

from .. import verify
from ..session import IncubatorSession


def read_species(sw: IncubatorSession) -> str:
    """读面板上的种类名，连着几帧一样、不是空的才算。蛋没有种类名，返回「蛋」。

    不读第一行的名字：外国来的宝可梦名字是外文，日文、韩文的认不出来（真机上日文的百变怪读了 60 秒超时）。
    """
    return read_stable(sw, _species, "面板的种类")


def _species(image: ImageChecker) -> str | None:
    species = verify.panel_species(image)
    if species:
        return species
    return "蛋" if verify.panel_name(image).startswith("蛋") else None
