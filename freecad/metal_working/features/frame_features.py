# -*- coding: utf-8 -*-
import os
import traceback
import FreeCAD as App
import Part
import math
from ..utils import frame_utils as fu

ICONPATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "resources/icons"
)

# ================================================================
# View Providers
# ================================================================

class FrameContainerView:
    """ViewProvider for the Frame Container with custom icon."""
    def __init__(self, vobj):
        vobj.Proxy = self
        
    def getIcon(self, *args):
        return os.path.join(ICONPATH, "frame_group.svg")

class JointViewProvider:
    """Generic ViewProvider for joint features."""
    def __init__(self, vobj, icon_name):
        vobj.Proxy = self
        self.icon_name = icon_name

    def getIcon(self, *args):
        return os.path.join(ICONPATH, self.icon_name)

    def __getstate__(self):
        return self.icon_name

    def __setstate__(self, state):
        self.icon_name = state

# ================================================================
# Document Object Classes
# ================================================================

class FrameContainer:
    """Proxy for a frame member group."""
    def __init__(self, obj):
        obj.Proxy = self
        
    def execute(self, obj):
        pass

    def onDocumentRestored(self, obj):
        obj.Proxy = self

class MiterFeature:
    """Parametric Miter Cut feature."""
    def __init__(self, obj):
        obj.addProperty("App::PropertyLink", "Base", "Joint", "The frame member feature being modified")
        obj.addProperty("App::PropertyLink", "OtherMember", "Joint", "The other member in the joint")
        obj.addProperty("App::PropertyEnumeration", "CutType", "Joint", "Miter type").CutType = ["Bisect", "Full Miter"]
        obj.addProperty("App::PropertyDistance", "Gap", "Joint", "Clearance gap").Gap = 0.0
        obj.addProperty("App::PropertyEnumeration", "OffsetStrategy", "Joint", "Gap location").OffsetStrategy = ["Default", "Flipped", "Symmetric"]
        obj.Proxy = self

    def execute(self, obj):
        if not obj.Base or not obj.OtherMember:
            if obj.Base: obj.Shape = obj.Base.Shape
            return

        try:
            params = {
                "cut_type": obj.CutType,
                "offset_type": obj.OffsetStrategy,
                "gap": obj.Gap.Value
            }
            
            s1, s2 = fu.cut_beams_along_dirlink(obj.Base, obj.OtherMember, params, visualize_plane=False)
            
            # Identify which shape belongs to Base
            c_orig = fu.get_shape_center(obj.Base.Shape)
            d1 = (fu.get_shape_center(s1) - c_orig).Length if s1 else 1e12
            d2 = (fu.get_shape_center(s2) - c_orig).Length if s2 else 1e12
            
            world_shape = s1 if d1 < d2 else s2
            
            if world_shape and hasattr(world_shape, "removeSplitter"):
                world_shape = world_shape.removeSplitter()
            
            # CRITICAL: Transform from World space back to Local object space
            # This prevents "Double Transformation" shifted results
            gp = obj.getGlobalPlacement() if hasattr(obj, "getGlobalPlacement") else getattr(obj, "Placement", App.Placement())
            obj.Shape = world_shape.transformShape(gp.inverse().toMatrix())
                
        except Exception as e:
            print(f"[DEBUG] MiterFeature.execute failed: {e}")
            traceback.print_exc()
            if obj.Base: obj.Shape = obj.Base.Shape

    def onDocumentRestored(self, obj):
        obj.Proxy = self

class TrimExtendFeature:
    """Parametric Trim/Extend feature."""
    def __init__(self, obj):
        obj.addProperty("App::PropertyLink", "Base", "Joint", "The frame member feature being modified")
        obj.addProperty("App::PropertyLinkSub", "TargetFace", "Joint", "The face or plane to trim against")
        obj.addProperty("App::PropertyDistance", "Offset", "Joint", "Additional gap or extension").Offset = 0.0
        obj.Proxy = self

    def execute(self, obj):
        if not obj.Base or not obj.TargetFace:
            if obj.Base: obj.Shape = obj.Base.Shape
            return
        
        try:
            # 1. Resolve Global Face geometry
            target_obj, (face_name,) = obj.TargetFace
            face_shape = target_obj.Shape.getElement(face_name)
            
            # Reset face to local (raw) coordinates
            if hasattr(target_obj, "Placement") and target_obj.Placement:
                face_shape.Placement = target_obj.Placement.inverse().multiply(face_shape.Placement)
                
            c = face_shape.CenterOfMass
            n = face_shape.normalAt(0,0)
            
            # Transform to Global world space
            gp_target = target_obj.getGlobalPlacement() if hasattr(target_obj, "getGlobalPlacement") else getattr(target_obj, "Placement", None)
            if gp_target:
                c = gp_target.multVec(c)
                n = gp_target.Rotation.multVec(n)
            
            offset_p = c + (n * obj.Offset.Value)
            
            # 2. Process Beam in Global Coordinates
            global_shape = fu.get_global_shape(obj.Base)
            edge = fu.get_dirlink_edge(obj.Base, global_coord=True)
            global_com = fu.get_shape_center(global_shape)
            
            direction = fu.get_edge_direction(edge, offset_p, global_com) if edge else fu.normalize(global_com - offset_p)
            
            ext_shape = fu.extend_shape_for_trim(global_shape, offset_p, direction, 10000.0) 
            cut_face = fu.create_cut_plane(offset_p, n, size=120000)
            hs = cut_face.makeHalfSpace(global_com)
            result = ext_shape.common(hs)
            
            if result.isNull() or result.Volume < 1e-3:
                 hs_rev = cut_face.makeHalfSpace(offset_p - (global_com - offset_p))
                 result = ext_shape.common(hs_rev)

            world_shape = result if not result.isNull() else global_shape
            
            # Remove splitter lines from the trim/extend operation
            if world_shape and hasattr(world_shape, "removeSplitter"):
                world_shape = world_shape.removeSplitter()
            
            # CRITICAL: Transform from World space back to Local object space
            gp_obj = obj.getGlobalPlacement() if hasattr(obj, "getGlobalPlacement") else getattr(obj, "Placement", App.Placement())
            obj.Shape = world_shape.transformShape(gp_obj.inverse().toMatrix())

        except Exception as e:
            print(f"[DEBUG] TrimExtendFeature.execute failed: {e}")
            traceback.print_exc()
            if obj.Base: obj.Shape = obj.Base.Shape

    def onDocumentRestored(self, obj):
        obj.Proxy = self

class CornerJointFeature:
    """Parametric Corner Joint feature."""
    def __init__(self, obj):
        obj.addProperty("App::PropertyLink", "Base", "Joint", "The frame member feature being modified")
        obj.addProperty("App::PropertyLink", "OtherMember", "Joint", "The other member in the joint")
        obj.addProperty("App::PropertyDistance", "Offset", "Joint", "Gap offset").Offset = 0.0
        obj.addProperty("App::PropertyBool", "IsMaster", "Joint", "True if this member goes through").IsMaster = True
        obj.Proxy = self

    def execute(self, obj):
        if not obj.Base or not obj.OtherMember:
            if obj.Base: obj.Shape = obj.Base.Shape
            return
            
        try:
            if obj.IsMaster:
                b1, b2 = obj.Base, obj.OtherMember
                o1, o2 = obj.Offset.Value, 0.0
            else:
                b1, b2 = obj.OtherMember, obj.Base
                o1, o2 = 0.0, obj.Offset.Value
            
            res1, res2 = fu.compute_corner_joint_geometry(b1, b2, o1, o2)
            
            world_shape = res1 if obj.IsMaster else res2
            
            # CRITICAL: Transform from World space back to Local object space
            gp = obj.getGlobalPlacement() if hasattr(obj, "getGlobalPlacement") else getattr(obj, "Placement", App.Placement())
            obj.Shape = world_shape.transformShape(gp.inverse().toMatrix())
                
        except Exception as e:
            print(f"[DEBUG] CornerJointFeature.execute failed: {e}")
            traceback.print_exc()
            if obj.Base: obj.Shape = obj.Base.Shape

class ExtrudeFeature:
    """Parametric Extrusion (Frame Member) feature."""
    def __init__(self, obj):
        obj.addProperty("App::PropertyLink", "Profile", "Base", "The profile sketch")
        obj.addProperty("App::PropertyLinkSub", "Path", "Base", "The path edge (DirLink)")
        obj.addProperty("App::PropertyVector", "RefUp", "Base", "Up vector for orientation").RefUp = App.Vector(0,0,1)
        # Add legacy DirLink property for compatibility with get_dirlink_edge lookup
        if not hasattr(obj, "DirLink"):
            obj.addProperty("App::PropertyLinkSub", "DirLink", "Base", "Legacy path link")
            
        # Alignment Properties
        obj.addProperty("App::PropertyEnumeration", "Alignment", "Appearance", "Profile Alignment Anchor")
        obj.Alignment = ["Top Left", "Top Center", "Top Right", 
                         "Middle Left", "Center", "Middle Right", 
                         "Bottom Left", "Bottom Center", "Bottom Right"]
        obj.Alignment = "Center" # Default
        
        obj.addProperty("App::PropertyAngle", "ProfileRotation", "Appearance", "Rotation of profile").ProfileRotation = 0.0
        obj.addProperty("App::PropertyDistance", "OffsetHorizontal", "Appearance", "Horizontal Offset").OffsetHorizontal = 0.0
        obj.addProperty("App::PropertyDistance", "OffsetVertical", "Appearance", "Vertical Offset").OffsetVertical = 0.0
        
        obj.Proxy = self

    def execute(self, obj):
        if not obj.Profile or not obj.Path:
            return
            
        try:
            # Sync DirLink with Path for legacy tools
            if obj.DirLink != obj.Path:
                obj.DirLink = obj.Path

            # 1. Resolve Path Geometry
            path_val = obj.Path
            if not path_val: return
            
            path_obj = path_val[0]
            sub = path_val[1]
            if isinstance(sub, (list, tuple)):
                edge_name = sub[0]
            else:
                edge_name = sub
                
            edge = path_obj.Shape.getElement(edge_name)
            
            # Map edge to global if needed
            gp_path = path_obj.getGlobalPlacement() if hasattr(path_obj, "getGlobalPlacement") else getattr(path_obj, "Placement", None)
            if gp_path:
                edge = edge.copy()
                if hasattr(path_obj, "Placement") and path_obj.Placement:
                     edge.Placement = path_obj.Placement.inverse().multiply(edge.Placement)
                edge.transformShape(gp_path.toMatrix())
                
            p0 = edge.Curve.value(edge.FirstParameter)
            p1 = edge.Curve.value(edge.LastParameter)
            z_axis = (p1 - p0).normalize()
            length = (p1 - p0).Length
            
            # 2. Orientation Logic
            ref_up = obj.RefUp
            # If default, use smart fallback
            if ref_up.Length < 1e-5 or (abs(ref_up.x) < 1e-5 and abs(ref_up.y) < 1e-5 and abs(ref_up.z - 1) < 1e-5):
                 if abs(z_axis.z) > 0.99: ref_up = App.Vector(0, 1, 0)
                 else: ref_up = App.Vector(0, 0, 1)

            try:
                x_axis = ref_up.cross(z_axis).normalize()
                y_axis = z_axis.cross(x_axis).normalize()
            except:
                if abs(z_axis.z) < 0.9: x_axis = App.Vector(0, 0, 1).cross(z_axis).normalize()
                else: x_axis = App.Vector(0, 1, 0).cross(z_axis).normalize()
                y_axis = z_axis.cross(x_axis).normalize()
                
            # 3. Create Basic Shape (SOLID)
            sketch_shape = obj.Profile.Shape.copy()
            if sketch_shape.ShapeType == 'Wire':
                 sketch_shape = Part.Face(sketch_shape) 
            elif hasattr(sketch_shape, "Wires") and len(sketch_shape.Wires) > 0:
                 sketch_shape = Part.Face(sketch_shape.Wires[0])

            # 4. Apply Alignment & Offset Transforms (in Sketch Local Space)
            # Calculate Bounding Box
            bbox = sketch_shape.BoundBox
            
            # Identify Anchor Point
            align_mode = obj.Alignment
            anchor_x, anchor_y = 0.0, 0.0
            
            # X Calculation
            if "Left" in align_mode: anchor_x = bbox.XMin
            elif "Right" in align_mode: anchor_x = bbox.XMax
            else: anchor_x = (bbox.XMin + bbox.XMax) * 0.5 # Center/Middle
            
            # Y Calculation
            if "Top" in align_mode: anchor_y = bbox.YMax
            elif "Bottom" in align_mode: anchor_y = bbox.YMin
            else: anchor_y = (bbox.YMin + bbox.YMax) * 0.5 # Middle/Center
            
            anchor_pt = App.Vector(anchor_x, anchor_y, 0)
            
            # Transform Steps:
            # A. Translate so Anchor is at Origin (0,0,0)
            t1 = App.Matrix()
            t1.move(-anchor_pt)
            
            # B. Rotate around Origin
            t2 = App.Matrix()
            t2.rotateZ(math.radians(obj.ProfileRotation.Value))
            
            # C. Apply User Offsets (Horizontal, Vertical)
            t3 = App.Matrix()
            t3.move(App.Vector(obj.OffsetHorizontal.Value, obj.OffsetVertical.Value, 0))
            
            # Combine Local Transforms: Offset * Rotate * Center
            local_mat = t3.multiply(t2).multiply(t1)
            sketch_shape = sketch_shape.transformGeometry(local_mat)

            # 5. Place on Path (Frenet Frame)
            mat = App.Matrix()
            mat.setCol(0, x_axis)
            mat.setCol(1, y_axis)
            mat.setCol(2, z_axis)
            mat.setCol(3, p0)
            sketch_shape.Placement = App.Placement(mat)
            
            # Extrude
            world_shape = sketch_shape.extrude(z_axis * length)
            
            # 6. Map to Local
            gp_obj = obj.getGlobalPlacement() if hasattr(obj, "getGlobalPlacement") else getattr(obj, "Placement", App.Placement())
            obj.Shape = world_shape.transformShape(gp_obj.inverse().toMatrix())
            
        except Exception as e:
            print(f"[DEBUG] ExtrudeFeature.execute failed: {e}")
            traceback.print_exc()

    def onDocumentRestored(self, obj):
        obj.Proxy = self

# ================================================================
# Factory Functions
# ================================================================

def create_extrude_feature(doc, sketch, edge_obj, edge_name):
    """Factory function for ExtrudeFeature."""
    # Unique name
    base_name = f"{sketch.Name}_Frame"
    feat = doc.addObject("Part::FeaturePython", base_name)
    ExtrudeFeature(feat)
    
    feat.Profile = sketch
    feat.Path = (edge_obj, [edge_name])
    feat.DirLink = (edge_obj, [edge_name]) # Init alias
    
    if App.GuiUp:
        JointViewProvider(feat.ViewObject, "metal_beam.svg")
        
    return feat

def create_trim_extend_feature(doc, beam, target_obj, face_name, offset):
    """Factory function for trim/extend features."""
    head = fu.get_frame_head(beam)
    if not head: return None
    
    feat = doc.addObject("Part::FeaturePython", f"{head.Name}_Trim")
    TrimExtendFeature(feat)
    feat.Base = head
    feat.TargetFace = (target_obj, [face_name])
    feat.Offset = offset
    
    if App.GuiUp:
        JointViewProvider(feat.ViewObject, "trim_extend.svg")
    
    # Parenting
    container = fu.get_frame_container(head)
    if container:
        container.addObject(feat)
        if App.GuiUp:
            head.ViewObject.Visibility = False
            feat.ViewObject.Visibility = True
            
    return feat

def create_miter_feature(doc, beam1, beam2, params):
    """Factory function for miter features."""
    head1 = fu.get_frame_head(beam1)
    head2 = fu.get_frame_head(beam2)
    if not head1 or not head2: return None
    
    feat1 = doc.addObject("Part::FeaturePython", f"{head1.Name}_Miter")
    MiterFeature(feat1)
    feat1.Base = head1
    feat1.OtherMember = head2
    feat1.CutType = params["cut_type"]
    feat1.Gap = params["gap"]
    feat1.OffsetStrategy = params["offset_type"]
    
    feat2 = doc.addObject("Part::FeaturePython", f"{head2.Name}_Miter")
    MiterFeature(feat2)
    feat2.Base = head2
    feat2.OtherMember = head1
    feat2.CutType = params["cut_type"]
    feat2.Gap = params["gap"]
    feat2.OffsetStrategy = params["offset_type"]
    
    if App.GuiUp:
        JointViewProvider(feat1.ViewObject, "miter_cut.svg")
        JointViewProvider(feat2.ViewObject, "miter_cut.svg")
    
    # Parenting
    for f, h in [(feat1, head1), (feat2, head2)]:
        container = fu.get_frame_container(h)
        if container:
            container.addObject(f)
            if App.GuiUp:
                h.ViewObject.Visibility = False
                f.ViewObject.Visibility = True
            
    return feat1, feat2

def create_corner_joint_feature(doc, beam1, beam2, off1, off2):
    """Factory function for corner joint features."""
    head1 = fu.get_frame_head(beam1)
    head2 = fu.get_frame_head(beam2)
    if not head1 or not head2: return None
    
    # Beam 1 (Master)
    feat1 = doc.addObject("Part::FeaturePython", f"{head1.Name}_Corner")
    CornerJointFeature(feat1)
    feat1.Base = head1
    feat1.OtherMember = head2
    feat1.Offset = off1
    feat1.IsMaster = True
    
    # Beam 2 (Slave)
    feat2 = doc.addObject("Part::FeaturePython", f"{head2.Name}_Corner")
    CornerJointFeature(feat2)
    feat2.Base = head2
    feat2.OtherMember = head1
    feat2.Offset = off2
    feat2.IsMaster = False
    
    if App.GuiUp:
        JointViewProvider(feat1.ViewObject, "corner_joint.svg")
        JointViewProvider(feat2.ViewObject, "corner_joint.svg")
    
    # Parenting
    for f, h in [(feat1, head1), (feat2, head2)]:
        container = fu.get_frame_container(h)
        if container:
            container.addObject(f)
            if App.GuiUp:
                h.ViewObject.Visibility = False
                f.ViewObject.Visibility = True
            
    return feat1, feat2

