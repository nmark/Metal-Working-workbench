import os
import FreeCAD as App
import FreeCADGui as Gui

translate = App.Qt.translate

ICONPATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "resources/icons"
)

class CmdTrimExtend:
    """Command to trim or extend beams to a face or plane"""

    def GetResources(self):
        return {
            "Pixmap": os.path.join(ICONPATH, "trim_extend.svg"),
            "MenuText": translate("Workbench", "Trim/Extend"),
            "ToolTip": translate("Workbench", "Trim or extend frame members to a selected face or plane"),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        from ..TrimExtend import open_trim_extend_dialog
        open_trim_extend_dialog()
        App.Console.PrintMessage("Trim/Extend command activated\n")
