import FreeCAD as App
import FreeCADGui as Gui
from PySide6 import QtCore, QtWidgets
from .alignment_widget import AlignmentWidget

class ChangeAlignmentPanel:
    def __init__(self, selected_objects):
        self.selected_objects = selected_objects
        self.form = QtWidgets.QWidget()
        self.layout = QtWidgets.QFormLayout(self.form)
        
        # --- Alignment ---
        self.alignWidget = AlignmentWidget()
        self.alignWidget.alignmentChanged.connect(self.on_param_changed)
        self.layout.addRow("Alignment", self.alignWidget)
        
        # --- Rotation ---
        self.rotSpin = QtWidgets.QDoubleSpinBox()
        self.rotSpin.setRange(-360.0, 360.0)
        self.rotSpin.setSingleStep(5.0)
        self.rotSpin.setSuffix("°")
        self.rotSpin.setToolTip("Rotation around anchor")
        self.rotSpin.valueChanged.connect(self.on_param_changed)
        self.layout.addRow("Rotation", self.rotSpin)
        
        # --- Offsets ---
        self.offHSpin = QtWidgets.QDoubleSpinBox()
        self.offHSpin.setRange(-10000.0, 10000.0)
        self.offHSpin.setSingleStep(1.0)
        self.offHSpin.setSuffix(" mm")
        self.offHSpin.setToolTip("Horizontal Offset")
        self.offHSpin.valueChanged.connect(self.on_param_changed)
        self.layout.addRow("Offset Width", self.offHSpin)
        
        self.offVSpin = QtWidgets.QDoubleSpinBox()
        self.offVSpin.setRange(-10000.0, 10000.0)
        self.offVSpin.setSingleStep(1.0)
        self.offVSpin.setSuffix(" mm")
        self.offVSpin.setToolTip("Vertical Offset")
        self.offVSpin.valueChanged.connect(self.on_param_changed)
        self.layout.addRow("Offset Height", self.offVSpin)
        
        # --- Init Values from First Object ---
        if self.selected_objects:
            obj = self.selected_objects[0]
            if hasattr(obj, "Alignment"):
                self.alignWidget.set_alignment(obj.Alignment)
            if hasattr(obj, "ProfileRotation"):
                self.rotSpin.setValue(obj.ProfileRotation.Value)
            if hasattr(obj, "OffsetHorizontal"):
                self.offHSpin.setValue(obj.OffsetHorizontal.Value)
            if hasattr(obj, "OffsetVertical"):
                self.offVSpin.setValue(obj.OffsetVertical.Value)

    def on_param_changed(self, val=None):
        # Optional: Auto-apply or Preview?
        # For simplicity, let's auto-apply if performance allows, 
        # or just wait for OK. Given ExtrudeFeature is fast, let's try auto-apply for interactivity.
        self.apply()

    def apply(self):
        doc = App.ActiveDocument
        doc.openTransaction("Change Alignment")
        try:
            align = self.alignWidget.get_alignment()
            rot = self.rotSpin.value()
            offH = self.offHSpin.value()
            offV = self.offVSpin.value()
            
            for obj in self.selected_objects:
                if hasattr(obj, "Alignment"): obj.Alignment = align
                if hasattr(obj, "ProfileRotation"): obj.ProfileRotation = rot
                if hasattr(obj, "OffsetHorizontal"): obj.OffsetHorizontal = offH
                if hasattr(obj, "OffsetVertical"): obj.OffsetVertical = offV
            
            doc.commitTransaction()
            doc.recompute()
        except:
            doc.abortTransaction()

    def accept(self):
        self.apply()
        Gui.Control.closeDialog()

    def reject(self):
        Gui.Control.closeDialog()

class ChangeAlignmentCommand:
    """Command to change alignment of existing frame members."""
    def GetResources(self):
        return {
            'Pixmap': 'change_alignment', 
            'MenuText': 'Change Alignment',
            'ToolTip': 'Change alignment of selected frame members'
        }

    def Activated(self):
        sel = Gui.Selection.getSelection()
        valid_objs = []
        
        def find_extrude_feature(obj, visited=None):
            if visited is None: visited = set()
            if obj in visited: return None
            visited.add(obj)
            
            # Check if this object IS an ExtrudeFeature (or has Alignment prop)
            if hasattr(obj, "Alignment"):
                return obj
            
            # Check dependencies (Base) - standard for Frame features
            if hasattr(obj, "Base") and obj.Base:
                res = find_extrude_feature(obj.Base, visited)
                if res: return res
                
            return None

        for o in sel:
            # 1. Direct or Upstream Link
            res = find_extrude_feature(o)
            if res:
                valid_objs.append(res)
            
            # 2. Container Selection (App::Part / Group)
            elif o.isDerivedFrom("App::Part") or o.isDerivedFrom("App::DocumentObjectGroup"):
                for child in o.Group:
                    res = find_extrude_feature(child)
                    if res: valid_objs.append(res)
        
        # Remove duplicates
        valid_objs = list(set(valid_objs))
        
        if not valid_objs:
            App.Console.PrintMessage("Select Frame Members (ExtrudeFeature) or dependent features (Miter/Trim).\n")
            return
            
        panel = ChangeAlignmentPanel(valid_objs)
        Gui.Control.showDialog(panel)

    def IsActive(self):
        return not Gui.Selection.getSelection() == []
