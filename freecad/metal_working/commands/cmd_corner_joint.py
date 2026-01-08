import os
import FreeCAD as App
import FreeCADGui as Gui

translate = App.Qt.translate

ICONPATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "resources/icons"
)

class CmdCornerJoint:
    """Command to create a corner joint between two frame members"""

    def GetResources(self):
        return {
            "Pixmap": os.path.join(ICONPATH, "corner_joint.svg"),
            "MenuText": translate("Workbench", "Corner Joint"),
            "ToolTip": translate("Workbench", "Create a corner joint between two selected frame members"),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        from ..CornerJoint import open_corner_joint_dialog
        open_corner_joint_dialog()
        App.Console.PrintMessage("Corner Joint command activated\n")
