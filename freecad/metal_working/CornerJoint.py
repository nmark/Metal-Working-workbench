import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide6 import QtCore, QtWidgets
from .utils import frame_utils as fu

def normalize(v): return fu.normalize(v)
def get_dirlink_edge(beam, global_coord=True): return fu.get_dirlink_edge(beam, global_coord)

class CornerJointTaskPanel:
    def __init__(self):
        self.form = QtWidgets.QWidget()
        self.layout = QtWidgets.QVBoxLayout(self.form)

        # Beams Selection
        self.selGrp = QtWidgets.QGroupBox("Select Two Frame Members")
        sel_layout = QtWidgets.QVBoxLayout()
        
        # Beam 1 (Yellow)
        b1_layout = QtWidgets.QHBoxLayout()
        b1_layout.addWidget(QtWidgets.QLabel("Beam 1 (Yellow):"))
        self.beam1Edit = QtWidgets.QLineEdit()
        self.beam1Edit.setReadOnly(True)
        b1_layout.addWidget(self.beam1Edit)
        sel_layout.addLayout(b1_layout)

        # Beam 2 (Blue)
        b2_layout = QtWidgets.QHBoxLayout()
        b2_layout.addWidget(QtWidgets.QLabel("Beam 2 (Blue):"))
        self.beam2Edit = QtWidgets.QLineEdit()
        self.beam2Edit.setReadOnly(True)
        b2_layout.addWidget(self.beam2Edit)
        sel_layout.addLayout(b2_layout)

        self.btnSelectBeams = QtWidgets.QPushButton("Select Beams")
        self.btnSelectBeams.setCheckable(True)
        self.btnSelectBeams.clicked.connect(self.toggle_selection)
        sel_layout.addWidget(self.btnSelectBeams)

        self.btnFlip = QtWidgets.QPushButton("Flip Beams")
        self.btnFlip.clicked.connect(self.flip_beams)
        sel_layout.addWidget(self.btnFlip)

        self.selGrp.setLayout(sel_layout)
        self.layout.addWidget(self.selGrp)

        # Offsets
        off_layout = QtWidgets.QFormLayout()
        self.off1Spin = QtWidgets.QDoubleSpinBox()
        self.off1Spin.setRange(-500, 500)
        self.off1Spin.setSuffix(" mm")
        self.off1Spin.valueChanged.connect(self.update_preview)
        off_layout.addRow("Offset 1 (Yellow):", self.off1Spin)

        self.off2Spin = QtWidgets.QDoubleSpinBox()
        self.off2Spin.setRange(-500, 500)
        self.off2Spin.setSuffix(" mm")
        self.off2Spin.valueChanged.connect(self.update_preview)
        off_layout.addRow("Offset 2 (Blue):", self.off2Spin)
        
        self.layout.addLayout(off_layout)

        self.selected_frames = []
        self.original_vis = {}
        self.preview_objs = []
        
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.poll_selection)
        self.timer.start(400)

    def toggle_selection(self):
        if self.btnSelectBeams.isChecked():
            self.btnSelectBeams.setText("Selecting...")
        else:
            self.btnSelectBeams.setText("Select Beams")

    def flip_beams(self):
        if len(self.selected_frames) == 2:
            self.selected_frames = [self.selected_frames[1], self.selected_frames[0]]
            self.update_ui_text()
            self.update_preview()

    def update_ui_text(self):
        if len(self.selected_frames) >= 1:
            self.beam1Edit.setText(self.selected_frames[0].Name)
        else:
            self.beam1Edit.setText("")
        
        if len(self.selected_frames) >= 2:
            self.beam2Edit.setText(self.selected_frames[1].Name)
        else:
            self.beam2Edit.setText("")

    def cleanup_previews(self):
        for obj in App.ActiveDocument.Objects:
            if obj.Name.startswith("CornerPreview"):
                try: App.ActiveDocument.removeObject(obj.Name)
                except: pass
        self.preview_objs = []

    def poll_selection(self):
        try:
            if not App.ActiveDocument: return
            if not self.btnSelectBeams.isChecked(): return

            sel_list = Gui.Selection.getSelectionEx()
            curr_frames = []
            for sel in sel_list:
                o = sel.Object
                if fu.is_valid_frame_selection(o):
                    curr_frames.append(o)
                    if len(curr_frames) == 2: break
            
            if set(curr_frames) != set(self.selected_frames):
                # Restore visibility of old selection
                for o in self.selected_frames:
                    if o not in curr_frames:
                        if o.Name in self.original_vis:
                            try: o.ViewObject.Visibility = self.original_vis[o.Name]
                            except: pass
                
                # Hide new selection
                for o in curr_frames:
                    if o not in self.selected_frames:
                        self.original_vis[o.Name] = o.ViewObject.Visibility
                        o.ViewObject.Visibility = False
                
                self.selected_frames = curr_frames
                self.update_ui_text()
                
                if len(curr_frames) == 2:
                    # Stop selecting once we have two, but allow manual Flip
                    self.btnSelectBeams.setChecked(False)
                    self.btnSelectBeams.setText("Select Beams")
                
                self.update_preview()
        except RuntimeError:
            if self.timer.isActive():
                self.timer.stop()

    def update_preview(self):
        self.cleanup_previews()
        if len(self.selected_frames) < 2:
            App.ActiveDocument.recompute()
            return

        try:
            # Geometry logic will reside in frame_utils
            res1, res2 = fu.compute_corner_joint_geometry(
                self.selected_frames[0], 
                self.selected_frames[1], 
                self.off1Spin.value(), 
                self.off2Spin.value()
            )

            if res1:
                p1 = App.ActiveDocument.addObject("Part::Feature", "CornerPreview_1")
                p1.Shape = res1
                p1.ViewObject.ShapeColor = (1.0, 1.0, 0.0) # Yellow
                p1.ViewObject.Transparency = 70
                self.preview_objs.append(p1)
            
            if res2:
                p2 = App.ActiveDocument.addObject("Part::Feature", "CornerPreview_2")
                p2.Shape = res2
                p2.ViewObject.ShapeColor = (0.2, 0.4, 1.0) # Blue
                p2.ViewObject.Transparency = 70
                self.preview_objs.append(p2)

        except Exception as e:
            print(f"[DEBUG] Corner joint preview failed: {e}")

        App.ActiveDocument.recompute()

    def accept(self):
        if self.timer.isActive(): self.timer.stop()
        if len(self.selected_frames) != 2:
            return

        doc = App.ActiveDocument
        b1, b2 = self.selected_frames
        off1 = self.off1Spin.value()
        off2 = self.off2Spin.value()

        from .features import frame_features as ff
        ff.create_corner_joint_feature(doc, b1, b2, off1, off2)

        self.cleanup_previews()
        doc.recompute()
        Gui.Control.closeDialog()

    def reject(self):
        if self.timer.isActive(): self.timer.stop()
        self.cleanup_previews()
        for o in self.selected_frames:
            if o.Name in self.original_vis:
                try: o.ViewObject.Visibility = self.original_vis[o.Name]
                except: pass
        Gui.Control.closeDialog()

def open_corner_joint_dialog():
    panel = CornerJointTaskPanel()
    Gui.Control.showDialog(panel)
