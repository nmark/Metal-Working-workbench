import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide6 import QtCore, QtWidgets
from .utils import frame_utils as fu

def normalize(v): return fu.normalize(v)
def get_edge_direction(edge, intersection_point, beam_com=None): return fu.get_edge_direction(edge, intersection_point, beam_com)
def create_cut_plane(intersection_point, normal, size=50000.0): return fu.create_cut_plane(intersection_point, normal, size)
def get_dirlink_edge(beam, global_coord=True): return fu.get_dirlink_edge(beam, global_coord)
def extend_shape_for_trim(shape, point, direction, distance=5000.0): return fu.extend_shape_for_trim(shape, point, direction, distance)

class TrimExtendTaskPanel:
    def __init__(self):
        self.form = QtWidgets.QWidget()
        self.layout = QtWidgets.QVBoxLayout(self.form)

        # Frames Selection
        self.framesGrp = QtWidgets.QGroupBox("Frame Members")
        f_layout = QtWidgets.QVBoxLayout()
        self.framesEdit = QtWidgets.QTextEdit()
        self.framesEdit.setReadOnly(True)
        self.framesEdit.setFixedHeight(60)
        self.btnSelectFrames = QtWidgets.QPushButton("Select Frames")
        self.btnSelectFrames.setCheckable(True)
        self.btnSelectFrames.clicked.connect(self.toggle_frame_selection)
        f_layout.addWidget(self.framesEdit)
        f_layout.addWidget(self.btnSelectFrames)
        self.framesGrp.setLayout(f_layout)
        self.layout.addWidget(self.framesGrp)

        # Face Selection
        self.faceGrp = QtWidgets.QGroupBox("Cutting Face / Plane")
        face_layout = QtWidgets.QVBoxLayout()
        self.faceEdit = QtWidgets.QLineEdit()
        self.faceEdit.setReadOnly(True)
        self.btnSelectFace = QtWidgets.QPushButton("Select Face")
        self.btnSelectFace.setCheckable(True)
        self.btnSelectFace.clicked.connect(self.toggle_face_selection)
        face_layout.addWidget(self.faceEdit)
        face_layout.addWidget(self.btnSelectFace)
        self.faceGrp.setLayout(face_layout)
        self.layout.addWidget(self.faceGrp)

        # Offset
        off_layout = QtWidgets.QFormLayout()
        self.offsetSpin = QtWidgets.QDoubleSpinBox()
        self.offsetSpin.setRange(-500, 500)
        self.offsetSpin.setSuffix(" mm")
        self.offsetSpin.valueChanged.connect(self.update_preview)
        off_layout.addRow("Offset:", self.offsetSpin)
        self.layout.addLayout(off_layout)

        self.selected_frames = []
        self.selected_face_obj = None
        self.selected_face_name = ""
        self.original_vis = {}
        self.preview_objs = []
        self._last_state = None

        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.poll_selection)
        self.timer.start(400)

    def toggle_frame_selection(self):
        if self.btnSelectFrames.isChecked():
            self.btnSelectFrames.setText("Selecting...")
            self.btnSelectFace.setChecked(False)
            self.btnSelectFace.setText("Select Face")
        else:
            self.btnSelectFrames.setText("Select Frames")

    def toggle_face_selection(self):
        if self.btnSelectFace.isChecked():
            self.btnSelectFace.setText("Selecting...")
            self.btnSelectFrames.setChecked(False)
            self.btnSelectFrames.setText("Select Frames")
        else:
            self.btnSelectFace.setText("Select Face")

    def cleanup_previews(self):
        for obj in App.ActiveDocument.Objects:
            if obj.Name.startswith("TrimPreview") or obj.Name.startswith("TrimBeam"):
                try: App.ActiveDocument.removeObject(obj.Name)
                except: pass
        self.preview_objs = []

    def poll_selection(self):
        try:
            if not App.ActiveDocument: return
            
            sel_list = Gui.Selection.getSelectionEx()
            
            if self.btnSelectFrames.isChecked():
                # Robustly allow any object with a 'DirLink' property
                curr_frames = []
                for sel in sel_list:
                    o = sel.Object
                    if fu.is_valid_frame_selection(o):
                        curr_frames.append(o)
                
                if curr_frames != self.selected_frames:
                    # Update visibility
                    new_set = set(curr_frames)
                    old_set = set(self.selected_frames)
                    for o in old_set - new_set:
                        if o.Name in self.original_vis:
                            try: o.ViewObject.Visibility = self.original_vis[o.Name]
                            except: pass
                    for o in new_set - old_set:
                        try:
                            self.original_vis[o.Name] = o.ViewObject.Visibility
                            o.ViewObject.Visibility = False
                        except: pass
                    
                    self.selected_frames = curr_frames
                    self.framesEdit.setText(", ".join(o.Name for o in curr_frames))
                    self.update_preview()

            elif self.btnSelectFace.isChecked():
                if sel_list:
                    sel = sel_list[0]
                    if sel.HasSubObjects and sel.SubObjects:
                        face = sel.SubObjects[0]
                        if isinstance(face, Part.Face):
                            # Filter out selected frames
                            if sel.Object in self.selected_frames:
                                return
                            
                            self.selected_face_obj = sel.Object
                            self.selected_face_name = sel.SubElementNames[0]
                            self.faceEdit.setText(f"{sel.Object.Name}:{self.selected_face_name}")
                            # Auto-stop after selection
                            self.btnSelectFace.setChecked(False)
                            self.btnSelectFace.setText("Select Face")
                            self.update_preview()
        except RuntimeError:
            if self.timer.isActive():
                self.timer.stop()

    def update_preview(self):
        self.cleanup_previews()

        if not self.selected_frames or not self.selected_face_obj:
            App.ActiveDocument.recompute()
            return

        try:
            # Transform to Global world space
            face_shape = self.selected_face_obj.Shape.getElement(self.selected_face_name)
            
            # Reset face to local (raw) coordinates before applying world matrix
            if hasattr(self.selected_face_obj, "Placement") and self.selected_face_obj.Placement:
                face_shape.Placement = self.selected_face_obj.Placement.inverse().multiply(face_shape.Placement)
                
            c = face_shape.CenterOfMass
            n = face_shape.normalAt(0,0)
            
            # Transform to Global world space using absolute world placement
            gp = self.selected_face_obj.getGlobalPlacement() if hasattr(self.selected_face_obj, "getGlobalPlacement") else getattr(self.selected_face_obj, "Placement", None)
            if gp:
                c = gp.multVec(c)
                n = gp.Rotation.multVec(n)
            
            print(f"[DEBUG] Trim preview face: center={c}, normal={n}")
            offset_p = c + (n * self.offsetSpin.value())
            
            # Show cutting plane preview (Yellow)
            preview_plane = App.ActiveDocument.addObject("Part::Feature", "TrimPreviewPlane")
            preview_plane.Shape = create_cut_plane(offset_p, n, size=80000)
            preview_plane.ViewObject.ShapeColor = (1.0, 1.0, 0.0)
            preview_plane.ViewObject.Transparency = 85
            self.preview_objs.append(preview_plane)

            # 2. Process Frames in Global Coordinates
            for i, beam in enumerate(self.selected_frames):
                # Get global shape
                global_shape = fu.get_global_shape(beam)
                edge = get_dirlink_edge(beam, global_coord=True)
                
                # Heuristic for "Keep" side: The side with the Original Center of Mass
                global_com = fu.get_shape_center(global_shape)
                direction = get_edge_direction(edge, offset_p, global_com) if edge else normalize(global_com - offset_p)
                
                # Extend then cut
                ext_shape = extend_shape_for_trim(global_shape, offset_p, direction, 10000.0) 
                
                # We want to keep the side that contains the ORIGINAL Center of Mass
                # Using global_com is the most robust way to define the "keep" side
                far_p = global_com
                
                cut_face = create_cut_plane(offset_p, n, size=120000)
                hs = cut_face.makeHalfSpace(far_p)
                result = ext_shape.common(hs)
                
                if result.isNull() or result.Volume < 1e-3:
                     # Fallback: keep the side NOT containing global_com (unlikely but safe)
                     hs_rev = cut_face.makeHalfSpace(offset_p - (global_com - offset_p))
                     result = ext_shape.common(hs_rev)

                if not result.isNull():
                    # Remove splitter lines from preview
                    if hasattr(result, "removeSplitter"):
                        result = result.removeSplitter()
                    
                    o = App.ActiveDocument.addObject("Part::Feature", f"TrimBeamPreview_{i}")
                    o.Shape = result
                    o.ViewObject.ShapeColor = (0.2, 0.4, 1.0) # Solid Blue variant
                    o.ViewObject.Transparency = 70
                    self.preview_objs.append(o)

        except Exception as e:
            print(f"[DEBUG] Trim preview failed: {e}")

        App.ActiveDocument.recompute()

    def accept(self):
        if self.timer.isActive(): self.timer.stop()
        if not self.selected_frames or not self.selected_face_obj:
            return

        doc = App.ActiveDocument
        offset = self.offsetSpin.value()

        from .features import frame_features as ff
        for beam in self.selected_frames:
            ff.create_trim_extend_feature(doc, beam, self.selected_face_obj, self.selected_face_name, offset)

        self.cleanup_previews()
        doc.recompute()
        Gui.Control.closeDialog()

    def reject(self):
        if self.timer.isActive(): self.timer.stop()
        self.cleanup_previews()
        for o in self.selected_frames:
            if o.Name in self.original_vis:
                o.ViewObject.Visibility = self.original_vis[o.Name]
        Gui.Control.closeDialog()

def open_trim_extend_dialog():
    panel = TrimExtendTaskPanel()
    Gui.Control.showDialog(panel)
