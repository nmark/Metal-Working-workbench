import os
import FreeCAD as App
import FreeCADGui as Gui
translate = App.Qt.translate

from ..ExtrudeSketch import ExtrudeSketchPanel

ICONPATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "resources/icons"
)
# ================================================================
# Command
# ================================================================
class CmdExtrudeSketch:
    """Command to extrude a sketch along a selected edge"""

    def GetResources(self):
        return {
            "Pixmap": os.path.join(ICONPATH, "metal_beam.svg"),
            "MenuText": translate("Workbench", "Extrude Sketch Along Edge"),
            "ToolTip": translate("Workbench", "Select a sketch and an edge to extrude"),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        Gui.Control.showDialog(ExtrudeSketchPanel())