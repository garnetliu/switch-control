"""关闭软件的确认框和它的几种状态，一个文件一个类。"""

from .close_software_dialog import CloseSoftwareDialog
from .close_software_dialog_close_selected import CloseSoftwareDialogCloseSelected
from .close_software_dialog_gone import CloseSoftwareDialogGone

__all__ = ["CloseSoftwareDialog", "CloseSoftwareDialogCloseSelected", "CloseSoftwareDialogGone"]
