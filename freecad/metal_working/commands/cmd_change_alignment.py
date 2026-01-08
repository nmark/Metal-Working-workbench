import os
import FreeCAD as App
import FreeCADGui as Gui
translate = App.Qt.translate

ICONPATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "resources/icons"
)

# ================================================================
# Command
# ================================================================
class CmdChangeAlignment:
    """Command to change alignment of existing frame members"""

    def GetResources(self):
        return {
            "Pixmap": os.path.join(ICONPATH, "change_alignment.svg"),
            "MenuText": translate("Workbench", "Change Alignment"),
            "ToolTip": translate("Workbench", "Change alignment properties of selected frame members"),
        }

    def IsActive(self):
        return App.ActiveDocument is not None and len(Gui.Selection.getSelection()) > 0

    def Activated(self):
        from ..ChangeAlignment import ChangeAlignmentCommand
        cmd = ChangeAlignmentCommand()
        cmd.Activated()
