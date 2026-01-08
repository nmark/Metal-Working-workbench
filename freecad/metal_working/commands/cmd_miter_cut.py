import os
import FreeCAD as App
import FreeCADGui as Gui
translate = App.Qt.translate

from ..MiterCut import MiterCutTaskPanel

ICONPATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "resources/icons"
)
# ================================================================
# Command
# ================================================================
class CmdMiterCut:
    """Command to miter cut between two profiles"""

    def GetResources(self):
        return {
            "Pixmap": os.path.join(ICONPATH, "miter_cut.svg"),
            "MenuText": translate("Workbench", "Miter cut"),
            "ToolTip": translate("Workbench", "Select two profiles to create a miter cut between them"),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        from ..MiterCut import open_miter_dialog
        open_miter_dialog()
        App.Console.PrintMessage("Miter Cut command activated\n")