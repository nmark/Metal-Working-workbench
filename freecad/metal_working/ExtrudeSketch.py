# -*- coding: utf-8 -*-
# CmdExtrudeSketchAlongEdge.py
# Select a sketch + multiple edges, copy sketch, extrude each copy along one edge

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide6 import QtCore, QtWidgets
from .utils import frame_utils as fu

# ================================================================
# Task Panel
# ================================================================
class ExtrudeSketchPanel:
    def __init__(self):
        self.form = QtWidgets.QWidget()
        self.layout = QtWidgets.QFormLayout(self.form)

        # --- Sketch selection ---
        self.sketchEdit = QtWidgets.QLineEdit()
        self.sketchEdit.setReadOnly(True)
        self.btnSelectSketch = QtWidgets.QPushButton("Select Sketch")
        self.btnSelectSketch.setCheckable(True)
        self.btnSelectSketch.clicked.connect(self.toggle_sketch_selection)

        hl1 = QtWidgets.QHBoxLayout()
        hl1.addWidget(self.sketchEdit)
        hl1.addWidget(self.btnSelectSketch)
        self.layout.addRow("Sketch", hl1)

        # --- Edges selection ---
        self.edgesEdit = QtWidgets.QLineEdit()
        self.edgesEdit.setReadOnly(True)
        self.btnSelectEdges = QtWidgets.QPushButton("Select Edges")
        self.btnSelectEdges.setCheckable(True)
        self.btnSelectEdges.clicked.connect(self.toggle_edges_selection)

        hl2 = QtWidgets.QHBoxLayout()
        hl2.addWidget(self.edgesEdit)
        hl2.addWidget(self.btnSelectEdges)
        self.layout.addRow("Edges", hl2)

        # --- Alignment UI ---
        from .alignment_widget import AlignmentWidget
        self.alignWidget = AlignmentWidget()
        self.alignWidget.alignmentChanged.connect(self.on_param_changed)
        self.layout.addRow("Alignment", self.alignWidget)

        # Rotation
        self.rotSpin = QtWidgets.QDoubleSpinBox()
        self.rotSpin.setRange(-360.0, 360.0)
        self.rotSpin.setSingleStep(5.0)
        self.rotSpin.setSuffix("°")
        self.rotSpin.setValue(0.0)
        self.rotSpin.setToolTip("Rotation of profile around anchor")
        self.rotSpin.valueChanged.connect(self.on_param_changed)
        self.layout.addRow("Rotation", self.rotSpin)

        # Offsets
        self.offHSpin = QtWidgets.QDoubleSpinBox()
        self.offHSpin.setRange(-10000.0, 10000.0)
        self.offHSpin.setSingleStep(1.0)
        self.offHSpin.setSuffix(" mm")
        self.offHSpin.setValue(0.0)
        self.offHSpin.setToolTip("Horizontal Offset (mm)")
        self.offHSpin.valueChanged.connect(self.on_param_changed)
        self.layout.addRow("Offset Width", self.offHSpin)

        self.offVSpin = QtWidgets.QDoubleSpinBox()
        self.offVSpin.setRange(-10000.0, 10000.0)
        self.offVSpin.setSingleStep(1.0)
        self.offVSpin.setSuffix(" mm")
        self.offVSpin.setValue(0.0)
        self.offVSpin.setToolTip("Vertical Offset (mm)")
        self.offVSpin.valueChanged.connect(self.on_param_changed)
        self.layout.addRow("Offset Height", self.offVSpin)

        # --- State ---
        self.selectedSketch = None
        self.selectedEdges = []   # list of (obj, "EdgeX")
        self.preview_objs = []
        self._last_state = None

        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.poll_selection)
        self.timer.start(400)

    def on_param_changed(self, val=None):
        self.update_preview()

    def get_alignment_params(self):
        return {
            "align": self.alignWidget.get_alignment(),
            "rot": self.rotSpin.value(),
            "offH": self.offHSpin.value(),
            "offV": self.offVSpin.value()
        }

    def toggle_sketch_selection(self):
        if self.btnSelectSketch.isChecked():
            self.btnSelectSketch.setText("Selecting...")
            self.btnSelectEdges.setChecked(False)
            self.btnSelectEdges.setText("Select Edges")
        else:
            self.btnSelectSketch.setText("Select Sketch")

    def toggle_edges_selection(self):
        if self.btnSelectEdges.isChecked():
            self.btnSelectEdges.setText("Selecting...")
            self.btnSelectSketch.setChecked(False)
            self.btnSelectSketch.setText("Select Sketch")
        else:
            self.btnSelectEdges.setText("Select Edges")

    def cleanup_previews(self):
        doc = App.ActiveDocument
        if not doc: return
        # Reliable cleanup: find all objects with ExtrudePreview prefix
        for obj in doc.Objects:
            if obj.Name.startswith("ExtrudePreview"):
                try: doc.removeObject(obj.Name)
                except: pass
        self.preview_objs = []

    def poll_selection(self):
        try:
            if not App.ActiveDocument: return
            
            sel_list = Gui.Selection.getSelectionEx()
            state_changed = False
            
            if self.btnSelectSketch.isChecked():
                if sel_list:
                    obj = sel_list[0].Object
                    if obj.TypeId == "Sketcher::SketchObject":
                        if self.selectedSketch != obj:
                            self.selectedSketch = obj
                            self.sketchEdit.setText(obj.Name)
                            state_changed = True
                        self.btnSelectSketch.setChecked(False)
                        self.btnSelectSketch.setText("Select Sketch")

            elif self.btnSelectEdges.isChecked():
                # Accumulate edges
                current_edges = []
                for sel in sel_list:
                    if sel.HasSubObjects:
                        for sub in sel.SubElementNames:
                            if sub.startswith("Edge"):
                                current_edges.append((sel.Object, sub))
                
                if current_edges != self.selectedEdges:
                    self.selectedEdges = current_edges
                    labels = [f"{o.Name}.{e}" for o, e in current_edges]
                    self.edgesEdit.setText(", ".join(labels))
                    state_changed = True
            
            if state_changed:
                self.update_preview()
        except RuntimeError:
            if self.timer.isActive():
                self.timer.stop()

    def update_preview(self):
        self.cleanup_previews()
        if not self.selectedSketch or not self.selectedEdges:
            App.ActiveDocument.recompute()
            return
        
        import math # Local import to avoid top-level dep if needed

        doc = App.ActiveDocument
        baseSketch = self.selectedSketch
        params = self.get_alignment_params()
        ref_up = None

        try:
            # Prepare Sketch Shape (Solid)
            sketch_raw = baseSketch.Shape.copy()
            if sketch_raw.ShapeType == 'Wire':
                sketch_raw = Part.Face(sketch_raw)
            elif hasattr(sketch_raw, "Wires") and len(sketch_raw.Wires) > 0:
                sketch_raw = Part.Face(sketch_raw.Wires[0])
            
            # --- Apply Alignment Transform (Local) ---
            bbox = sketch_raw.BoundBox
            align_mode = params["align"]
            anchor_x, anchor_y = 0.0, 0.0
            
            if "Left" in align_mode: anchor_x = bbox.XMin
            elif "Right" in align_mode: anchor_x = bbox.XMax
            else: anchor_x = (bbox.XMin + bbox.XMax) * 0.5
            
            if "Top" in align_mode: anchor_y = bbox.YMax
            elif "Bottom" in align_mode: anchor_y = bbox.YMin
            else: anchor_y = (bbox.YMin + bbox.YMax) * 0.5
            
            anchor_pt = App.Vector(anchor_x, anchor_y, 0)
            
            # 1. Center
            t1 = App.Matrix()
            t1.move(-anchor_pt)
            # 2. Rotate
            t2 = App.Matrix()
            t2.rotateZ(math.radians(params["rot"]))
            # 3. Offset
            t3 = App.Matrix()
            t3.move(App.Vector(params["offH"], params["offV"], 0))
            
            local_mat = t3.multiply(t2).multiply(t1)
            sketch_transformed = sketch_raw.transformGeometry(local_mat)
            

            for i, (edgeObj, edgeName) in enumerate(self.selectedEdges):
                edge = edgeObj.Shape.getElement(edgeName)
                p0 = edge.Curve.value(edge.FirstParameter)
                p1 = edge.Curve.value(edge.LastParameter)
                z_axis = (p1 - p0).normalize()
                
                t_ref_up = ref_up
                if t_ref_up is None:
                    if abs(z_axis.z) > 0.99: t_ref_up = App.Vector(0, 1, 0)
                    else: t_ref_up = App.Vector(0, 0, 1)
                
                try:
                    x_axis = t_ref_up.cross(z_axis).normalize()
                    y_axis = z_axis.cross(x_axis).normalize()
                except:
                    if abs(z_axis.z) < 0.9: x_axis = App.Vector(0, 0, 1).cross(z_axis).normalize()
                    else: x_axis = App.Vector(0, 1, 0).cross(z_axis).normalize()
                    y_axis = z_axis.cross(x_axis).normalize()

                if ref_up is None: ref_up = y_axis

                # Place
                sketch_final = sketch_transformed.copy()
                mat = App.Matrix()
                mat.setCol(0, x_axis)
                mat.setCol(1, y_axis)
                mat.setCol(2, z_axis)
                mat.setCol(3, p0)
                sketch_final.Placement = App.Placement(mat)
                
                length = (p1 - p0).Length
                preview_shape = sketch_final.extrude(z_axis * length)
                
                o = doc.addObject("Part::Feature", f"ExtrudePreview_{i}")
                o.Shape = preview_shape
                o.ViewObject.ShapeColor = (1.0, 1.0, 0.0) 
                o.ViewObject.Transparency = 70
                self.preview_objs.append(o)
                
        except Exception as e:
            print(f"[DEBUG] Extrude preview failed: {e}")

        # Final recompute to refresh view
        doc.recompute()

    def accept(self):
        if self.timer.isActive(): self.timer.stop()
        self.cleanup_previews()
        if not self.selectedSketch:
            App.Console.PrintMessage("No sketch selected\n")
            return

        if not self.selectedEdges:
            App.Console.PrintMessage("No edges selected\n")
            return

        doc = App.ActiveDocument
        baseSketch = self.selectedSketch
        params = self.get_alignment_params()

        for edgeObj, edgeName in self.selectedEdges:
            # Create the frame container
            container = fu.create_frame_container(doc, baseSketch.Name, edgeName)
            
            # Use new FeaturePython factory
            from .features import frame_features as ff
            ext = ff.create_extrude_feature(doc, baseSketch, edgeObj, edgeName)
            
            if ext:
                # Apply Parameters
                ext.Alignment = params["align"]
                ext.ProfileRotation = params["rot"]
                ext.OffsetHorizontal = params["offH"]
                ext.OffsetVertical = params["offV"]
                
                container.addObject(ext)
                baseSketch.ViewObject.Visibility = False
            
            doc.recompute()

        doc.recompute(None, True, True)
        App.Console.PrintMessage("[ExtrudeSketch] Extrusions created\n")
        Gui.Control.closeDialog()

    def reject(self):
        if self.timer.isActive(): self.timer.stop()
        self.cleanup_previews()
        Gui.Control.closeDialog()

def open_extrude_dialog():
    panel = ExtrudeSketchPanel()
    Gui.Control.showDialog(panel)

