# -*- coding: utf-8 -*-
# MiterCut_TaskPanel.py

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide6 import QtCore, QtWidgets
from FreeCAD import Vector

# -----------------------------
# Utility Functions
# -----------------------------
from .utils import frame_utils as fu

# -----------------------------
# Utility Functions (Delegated to frame_utils)
# -----------------------------
def normalize(v): return fu.normalize(v)
def get_global_shape(beam): return fu.get_global_shape(beam)
def get_dirlink_edge(beam, global_coord=True): return fu.get_dirlink_edge(beam, global_coord)
def get_edge_direction(edge, intersection_point, beam_com=None): return fu.get_edge_direction(edge, intersection_point, beam_com)
def compute_intersection_point(edge1, edge2): return fu.compute_intersection_point(edge1, edge2)
def compute_miter_plane_normal(edge1, edge2, intersection_point, beam1, beam2, cut_type="Bisect"): 
    return fu.compute_miter_plane_normal(edge1, edge2, intersection_point, beam1, beam2, cut_type)
def create_cut_plane(intersection_point, normal, size=50000.0): return fu.create_cut_plane(intersection_point, normal, size)
def extend_shape_at_point(shape, point, direction, distance=500.0): return fu.extend_shape_at_point(shape, point, direction, distance)
def split_beam_with_plane(beam, intersection_point, normal): return fu.split_beam_with_plane(beam, intersection_point, normal)
def cut_beams_along_dirlink(beam1, beam2, params, visualize_plane=True): return fu.cut_beams_along_dirlink(beam1, beam2, params, visualize_plane)


# -----------------------------
# Task Panel
# -----------------------------
class MiterCutTaskPanel:
    def __init__(self):
        self.form = QtWidgets.QWidget()
        self.layout = QtWidgets.QVBoxLayout(self.form)

        # Selected Beams
        form_layout = QtWidgets.QFormLayout()
        self.beamsEdit = QtWidgets.QLineEdit()
        self.beamsEdit.setReadOnly(True)
        self.btnSelectBeams = QtWidgets.QPushButton("Select Beams")
        self.btnSelectBeams.setCheckable(True)
        self.btnSelectBeams.clicked.connect(self.toggle_beam_selection)
        
        hl = QtWidgets.QHBoxLayout()
        hl.addWidget(self.beamsEdit)
        hl.addWidget(self.btnSelectBeams)
        form_layout.addRow("Beams:", hl)
        self.layout.addLayout(form_layout)

        # Cut Type Group
        self.cutGroup = QtWidgets.QGroupBox("Cut Type")
        cut_vbox = QtWidgets.QVBoxLayout()
        self.rbBisect = QtWidgets.QRadioButton("Bisect (Standard)")
        self.rbFullMiter = QtWidgets.QRadioButton("Full Miter (Flush Corners)")
        self.rbBisect.setChecked(True)
        cut_vbox.addWidget(self.rbBisect)
        cut_vbox.addWidget(self.rbFullMiter)
        self.cutGroup.setLayout(cut_vbox)
        self.layout.addWidget(self.cutGroup)

        # Offset Type Group
        self.offsetGroup = QtWidgets.QGroupBox("Gap Offset Strategy")
        off_vbox = QtWidgets.QVBoxLayout()
        self.rbOffDefault = QtWidgets.QRadioButton("Default (One Side)")
        self.rbOffFlipped = QtWidgets.QRadioButton("Flipped (Other Side)")
        self.rbOffSymmetric = QtWidgets.QRadioButton("Symmetric (Both Sides)")
        self.rbOffDefault.setChecked(True)
        off_vbox.addWidget(self.rbOffDefault)
        off_vbox.addWidget(self.rbOffFlipped)
        off_vbox.addWidget(self.rbOffSymmetric)
        self.offsetGroup.setLayout(off_vbox)
        self.layout.addWidget(self.offsetGroup)

        # Gap Setting
        gap_form = QtWidgets.QFormLayout()
        self.gapSpin = QtWidgets.QDoubleSpinBox()
        self.gapSpin.setRange(0, 500)
        self.gapSpin.setSuffix(" mm")
        gap_form.addRow("Gap Distance:", self.gapSpin)
        self.layout.addLayout(gap_form)

        # Connect signals
        self.rbBisect.toggled.connect(self.update_preview)
        self.rbFullMiter.toggled.connect(self.update_preview)
        self.rbOffDefault.toggled.connect(self.update_preview)
        self.rbOffFlipped.toggled.connect(self.update_preview)
        self.rbOffSymmetric.toggled.connect(self.update_preview)
        self.gapSpin.valueChanged.connect(self.update_preview)

        self.selected_beams = []
        self.original_vis = {} # Store original visibility
        self.preview_objs = []
        self._last_state = None

        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.poll_selection)
        self.timer.start(400)

    def toggle_beam_selection(self):
        if self.btnSelectBeams.isChecked():
            self.btnSelectBeams.setText("Selecting...")
        else:
            self.btnSelectBeams.setText("Select Beams")

    def get_params(self):
        return {
            "cut_type": "Full Miter" if self.rbFullMiter.isChecked() else "Bisect",
            "offset_type": "Symmetric" if self.rbOffSymmetric.isChecked() else ("Flipped" if self.rbOffFlipped.isChecked() else "Default"),
            "gap": self.gapSpin.value()
        }

    def cleanup_previews(self):
        # Reliable cleanup: find all objects with Preview prefix in case tracking failed
        for obj in App.ActiveDocument.Objects:
            if obj.Name.startswith("Preview") or obj.Name.startswith("GapPlane") or obj.Name.startswith("CutPlane"):
                try:
                    App.ActiveDocument.removeObject(obj.Name)
                except:
                    pass
        self.preview_objs = []

    def poll_selection(self):
        try:
            if not App.ActiveDocument: return
            if not self.btnSelectBeams.isChecked(): return
            
            sel = Gui.Selection.getSelection()
            
            # Robustly allow any object with a 'DirLink' property
            beams = []
            for o in sel:
                if fu.is_valid_frame_selection(o):
                    beams.append(o)
            
            if beams != self.selected_beams:
                # Update visibility
                new_set = set(beams)
                old_set = set(self.selected_beams)
                for b in old_set - new_set:
                    if b.Name in self.original_vis:
                        try: b.ViewObject.Visibility = self.original_vis[b.Name]
                        except: pass
                for b in new_set - old_set:
                    try:
                        self.original_vis[b.Name] = b.ViewObject.Visibility
                        b.ViewObject.Visibility = False
                    except: pass
                
                self.selected_beams = beams
                self.beamsEdit.setText(", ".join(o.Name for o in beams))
                
                if len(beams) == 2:
                    self.btnSelectBeams.setChecked(False)
                    self.btnSelectBeams.setText("Select Beams")

                self.update_preview()
            
            # Monitor other state changes for preview update
            current_state = (tuple(self.selected_beams), self.rbOffFlipped.isChecked(), self.rbOffSymmetric.isChecked(), 
                             self.rbBisect.isChecked(), self.gapSpin.value())
            if current_state != self._last_state:
                self.update_preview()
                self._last_state = current_state

        except RuntimeError:
            # This can happen if FreeCAD is closing or objects are deleted while polling
            if self.timer.isActive():
                self.timer.stop()
            # Attempt to restore visibility for any beams that were selected before the error
            for b in self.selected_beams:
                if b.Name in self.original_vis:
                    try: b.ViewObject.Visibility = self.original_vis[b.Name]
                    except: pass
            self.selected_beams = beams
            self.beamsEdit.setText(", ".join(o.Name for o in beams))
            
            if len(beams) == 2:
                self.btnSelectBeams.setChecked(False)
                self.btnSelectBeams.setText("Select Beams")

            self.update_preview()
            self._last_state = state

    def update_preview(self):
        self.cleanup_previews()

        if len(self.selected_beams) != 2:
            App.ActiveDocument.recompute() # Refresh view after cleanup
            return

        b1, b2 = self.selected_beams
        params = self.get_params()

        # -----------------------------
        # 1. Plane Preview
        # -----------------------------
        edge1, edge2 = get_dirlink_edge(b1), get_dirlink_edge(b2)
        
        # DEBUG
        print(f"[DEBUG] Selection: beam1={b1.Name}, beam2={b2.Name}")
        print(f"[DEBUG] Edges: edge1={'FOUND' if edge1 else 'NONE'}, edge2={'FOUND' if edge2 else 'NONE'}")

        if edge1 and edge2:
            intersection_point = compute_intersection_point(edge1, edge2)
            normal = compute_miter_plane_normal(edge1, edge2, intersection_point, b1, b2, params["cut_type"])
            print(f"[DEBUG] Miter preview: intersection={intersection_point}, normal={normal}")
            
            gap = params["gap"]
            off_type = params["offset_type"]
            offsets = [gap*0.5, -gap*0.5] if off_type == "Symmetric" else ([0, -gap] if off_type == "Flipped" else [gap, 0])
            if gap <= 0: offsets = [0]

            for i, off in enumerate(offsets):
                p = intersection_point + (normal * off)
                o = App.ActiveDocument.addObject("Part::Feature", f"PreviewPlane{i}")
                o.Shape = create_cut_plane(p, normal)
                o.ViewObject.Transparency = 80
                o.ViewObject.ShapeColor = (1.0, 0.4, 0.4)
                self.preview_objs.append(o)

        # -----------------------------
        # 2. Shape Preview (Solid)
        # -----------------------------
        try:
            split1, split2 = cut_beams_along_dirlink(b1, b2, params, visualize_plane=False)
            
            c_yellow = (1.0, 1.0, 0.0)
            c_blue = (0.0, 0.0, 1.0)
            
            if params["offset_type"] == "Flipped":
                col1, col2 = c_blue, c_yellow
            else:
                col1, col2 = c_yellow, c_blue

            if split1:
                o1 = App.ActiveDocument.addObject("Part::Feature", "PreviewShape1")
                o1.Shape = split1
                o1.ViewObject.Transparency = 70
                o1.ViewObject.ShapeColor = col1
                self.preview_objs.append(o1)
            if split2:
                o2 = App.ActiveDocument.addObject("Part::Feature", "PreviewShape2")
                o2.Shape = split2
                o2.ViewObject.Transparency = 70
                o2.ViewObject.ShapeColor = col2
                self.preview_objs.append(o2)
        except Exception as e:
            print(f"[DEBUG] Shape preview failed: {e}")

        App.ActiveDocument.recompute()

    def accept(self):
        if self.timer.isActive(): self.timer.stop()
        if len(self.selected_beams) != 2:
            return

        params = self.get_params()
        beam1, beam2 = self.selected_beams
        
        from .features import frame_features as ff
        doc = App.ActiveDocument
        
        ff.create_miter_feature(doc, beam1, beam2, params)

        self.cleanup_previews()
        doc.recompute()
        Gui.Control.closeDialog()

    def reject(self):
        """Called when Cancelled"""
        if self.timer.isActive(): self.timer.stop()
        self.cleanup_previews()
        # Restore visibility
        for b in self.selected_beams:
            if b.Name in self.original_vis:
                try: # Object might have been deleted manually
                    b.ViewObject.Visibility = self.original_vis[b.Name]
                except: pass
        
        App.ActiveDocument.recompute()
        Gui.Control.closeDialog()

    def onClose(self):
        """Called when TaskPanel closed by X"""
        self.reject()

# -----------------------------
# Launch Task Panel (Safe entry)
# -----------------------------
def open_miter_dialog():
    panel = MiterCutTaskPanel()
    Gui.Control.showDialog(panel)
    return panel

if __name__ == "__main__":
    # For debugging/standalone run
    open_miter_dialog()
