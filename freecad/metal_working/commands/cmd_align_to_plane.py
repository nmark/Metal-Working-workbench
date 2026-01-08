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
class CmdAlignToPlane:
    """Command to align frame face to a target plane"""

    def GetResources(self):
        return {
            "Pixmap": os.path.join(ICONPATH, "align_to_plane.svg"),
            "MenuText": translate("Workbench", "Align to Plane"),
            "ToolTip": translate("Workbench", "Align a frame face to a target plane by adjusting offsets"),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        from ..AlignToPlane import AlignToPlaneCommand
        cmd = AlignToPlaneCommand()
        cmd.Activated()
