# -*- coding: utf-8 -*-

import os
import FreeCADGui as Gui
import FreeCAD as App

from .commands.cmd_miter_cut import CmdMiterCut
from .commands.cmd_extrude_sketch import CmdExtrudeSketch
from .commands.cmd_trim_extend import CmdTrimExtend
from .commands.cmd_corner_joint import CmdCornerJoint
from .commands.cmd_change_alignment import CmdChangeAlignment
from .commands.cmd_align_to_plane import CmdAlignToPlane


translate = App.Qt.translate
QT_TRANSLATE_NOOP = App.Qt.QT_TRANSLATE_NOOP

ICONPATH = os.path.join(os.path.dirname(__file__), "resources")
ICONSPATH = os.path.join(ICONPATH, "icons")
TRANSLATIONSPATH = os.path.join(ICONPATH, "translations")

Gui.addLanguagePath(TRANSLATIONSPATH)
Gui.addIconPath(ICONSPATH)
Gui.updateLocale()

class MetalWorking(Gui.Workbench):

    MenuText = translate("Workbench", "MetalWorking")
    ToolTip = translate("Workbench", "A simple Metal Working workbench")
    Icon = os.path.join(ICONPATH, "cool.svg")

    def GetClassName(self):
        return "Gui::PythonWorkbench"

    def Initialize(self):
        App.Console.PrintMessage(
            translate("Log", "Switching to MetalWorking\n")
        )
        try:
            Gui.addCommand("Metal_ExtrudeSketch", CmdExtrudeSketch())
            Gui.addCommand("Metal_MiterCut", CmdMiterCut())
            Gui.addCommand("Metal_TrimExtend", CmdTrimExtend())
            Gui.addCommand("Metal_CornerJoint", CmdCornerJoint())
            Gui.addCommand("Metal_ChangeAlignment", CmdChangeAlignment())
            Gui.addCommand("Metal_AlignToPlane", CmdAlignToPlane())
        except Exception as e:
            App.Console.PrintError(str(e) + "\n")
            raise

        self.toolbox = [
            "Metal_ExtrudeSketch",
            "Metal_MiterCut",
            "Metal_TrimExtend",
            "Metal_CornerJoint"
        ]

        self.appendToolbar(
            QT_TRANSLATE_NOOP("Workbench", "Tools"),
            self.toolbox
        )
        self.appendMenu(
            QT_TRANSLATE_NOOP("Workbench", "Tools"),
            self.toolbox
        )
        
        # Alignment Toolbar
        self.alignment_tools = [
            "Metal_ChangeAlignment",
            "Metal_AlignToPlane"
        ]
        self.appendToolbar(
            QT_TRANSLATE_NOOP("Workbench", "Alignment"),
            self.alignment_tools
        )

    def Activated(self):
        App.Console.PrintMessage(
            translate("Log", "Workbench MetalWorking activated.\n")
        )

    def Deactivated(self):
        App.Console.PrintMessage(
            translate("Log", "Workbench MetalWorking deactivated.\n")
        )

Gui.addWorkbench(MetalWorking())
