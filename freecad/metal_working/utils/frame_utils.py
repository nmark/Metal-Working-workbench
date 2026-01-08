# -*- coding: utf-8 -*-
import FreeCAD as App
import Part
from FreeCAD import Vector
import traceback # Added for debugging

def normalize(v):
    """Non-destructive normalization."""
    if v.Length < 1e-9:
        return Vector(0,0,1)
    return v * (1.0 / v.Length)

def get_global_shape(obj):
    try:
        sh = obj.Shape.copy()
        # Reset any internally baked placement to bring it back to local space
        if hasattr(obj, "Placement") and obj.Placement:
            sh.Placement = obj.Placement.inverse().multiply(sh.Placement)
            
        # Move to world space using the absolute world placement
        gp = obj.getGlobalPlacement() if hasattr(obj, "getGlobalPlacement") else getattr(obj, "Placement", None)
        if gp:
            sh.transformShape(gp.toMatrix())
        return sh
    except: 
        return obj.Shape.copy()

def get_shape_center(shape):
    """Reliably get a center point for any shape type (handles Compounds)."""
    try:
        if hasattr(shape, "CenterOfMass") and shape.CenterOfMass:
            return shape.CenterOfMass
    except: pass
    
    # Fallback for Compounds or shapes without CoM
    try:
        bb = shape.BoundBox
        return Vector((bb.XMax + bb.XMin)/2.0, (bb.YMax + bb.YMin)/2.0, (bb.ZMax + bb.ZMin)/2.0)
    except:
        return Vector(0,0,0)

def create_frame_container(doc, sketch_name, edge_name):
    """Creates a professional Group container for a frame member."""
    # Robust unique name generation
    base_name = f"Frame_{sketch_name}_{edge_name}"
    count = 1
    final_name = base_name
    while doc.getObject(final_name):
        final_name = f"{base_name}_{count:03d}"
        count += 1
    
    # Import here to avoid circular dependency
    from ..features import frame_features as ff
    container = doc.addObject("App::DocumentObjectGroupPython", final_name)
    
    ff.FrameContainer(container)
    if App.GuiUp:
        ff.FrameContainerView(container.ViewObject)
        
    container.Label = f"Frame: {sketch_name} ({edge_name})"
    return container

def get_frame_container(obj):
    """Finds the Frame group container for a given feature."""
    if not obj: return None
    if obj.TypeId == "App::Part" or \
       obj.isDerivedFrom("App::DocumentObjectGroup") or \
       obj.TypeId == "App::DocumentObjectGroupPython":
        return obj
    
    if hasattr(obj, "InList"):
        for p in obj.InList:
            if p.TypeId == "App::Part" or \
               p.isDerivedFrom("App::DocumentObjectGroup") or \
               p.TypeId == "App::DocumentObjectGroupPython":
                return p
    return None

def get_frame_head(frame_obj):
    """
    Finds the 'active' (visible) head of a frame feature chain.
    If frame_obj is a container, finds the last feature.
    If frame_obj is a feature, returns it or its container's head.
    """
    if not frame_obj: return None
    
    # If it's a container (Part or GroupPython), find the last child with a Shape
    is_container = frame_obj.TypeId == "App::Part" or \
                   frame_obj.isDerivedFrom("App::DocumentObjectGroup") or \
                   frame_obj.TypeId == "App::DocumentObjectGroupPython"
                   
    if is_container:
        children = frame_obj.OutList
        # Filter for features that are visible or have Shape and are in the container
        shapes = [c for c in children if hasattr(c, "Shape")]
        if shapes:
            # Simple heuristic: last one added is the head
            return shapes[-1]
        return None
    
    # If it's a single feature, try to find its container
    container = get_frame_container(frame_obj)
    if container:
        return get_frame_head(container)
                
    return frame_obj

def is_valid_frame_selection(obj):
    """
    Recursively checks if an object is a valid frame member.
    Valid = Has 'DirLink', is 'Part::Extrusion', or is a feature wrapping a valid Base.
    """
    if not obj: return False
    
    # 1. Check for Direct Properties
    has_dirlink = hasattr(obj, "DirLink")
    if not has_dirlink and hasattr(obj, "getPropertyByName"):
        try: has_dirlink = obj.getPropertyByName("DirLink") is not None
        except: has_dirlink = False
    
    if has_dirlink: return True
    if obj.TypeId == "Part::Extrusion": return True
    
    # 2. Check for Base (Recursive wrapper check)
    if hasattr(obj, "Base") and obj.Base:
        return is_valid_frame_selection(obj.Base)
        
    return False

def get_dirlink_edge(beam, global_coord=True):
    """
    Finds the original sketch edge for a beam, walking up the Base chain if needed.
    """
    try:
        # 1. Retrieve the DirLink property
        dirlink = getattr(beam, "DirLink", None)
        if not dirlink and hasattr(beam, "getPropertyByName"):
            try:
                dirlink = beam.getPropertyByName("DirLink")
            except:
                dirlink = None
            
        if not dirlink:
            # Recursive search: if this object doesn't have DirLink, check its Base
            base = getattr(beam, "Base", None)
            if base:
                return get_dirlink_edge(base, global_coord)
            return None
        
        # 2. Parse the format
        # Case A: PropertyLinkSub format -> [(sketch_obj, ("EdgeN",))] or [(sketch_obj, "EdgeN")]
        if isinstance(dirlink, list) and len(dirlink) > 0 and isinstance(dirlink[0], (list, tuple)) and len(dirlink[0]) == 2:
            sketch_obj, edge_input = dirlink[0]
        # Case B: Standard Extrusion format -> [sketch_obj, ["EdgeN"]] or [sketch_obj, "EdgeN"]
        elif isinstance(dirlink, (list, tuple)) and len(dirlink) == 2:
            sketch_obj, edge_input = dirlink
        else:
            # Try walking up the Base anyway
            base = getattr(beam, "Base", None)
            if base:
                return get_dirlink_edge(base, global_coord)
            return None

        # 3. Extract the edge
        if isinstance(edge_input, (list, tuple)):
            edge_names = edge_input
        else:
            edge_names = [edge_input]

        if sketch_obj and hasattr(sketch_obj, "Shape"):
            for ename in edge_names:
                try:
                    if isinstance(ename, (list, tuple)) and len(ename) > 0:
                        ename = ename[0]
                    
                    if not isinstance(ename, str): continue
                    
                    edge = sketch_obj.Shape.getElement(ename)
                    if edge:
                         gp = sketch_obj.getGlobalPlacement() if hasattr(sketch_obj, "getGlobalPlacement") else getattr(sketch_obj, "Placement", None)
                         if global_coord and gp:
                             edge = edge.copy()
                             if hasattr(sketch_obj, "Placement") and sketch_obj.Placement:
                                 edge.Placement = sketch_obj.Placement.inverse().multiply(edge.Placement)
                             edge.transformShape(gp.toMatrix())
                         return edge
                except:
                    print(f"[DEBUG] Failed to extract edge {ename} from {sketch_obj.Name}")
                    continue
    except Exception as e:
        print(f"[DEBUG] get_dirlink_edge failed for {beam.Name}: {e}")
        traceback.print_exc()
        pass
    return None

def create_placed_sketch(doc, base_sketch, edge_obj, edge_name, ref_up=None):
    """
    Copies a sketch and places it normal to the start of an edge.
    If ref_up is provided, it attempts to align the sketch's local Y with ref_up.
    Otherwise, it defaults to Global Z (or Global Y if edge is vertical).
    Returns (sketch_copy, actual_up_vector).
    """
    try:
        edge = edge_obj.Shape.getElement(edge_name)
        sketch_copy = doc.copyObject(base_sketch)
        sketch_copy.Label = f"{base_sketch.Label}_{edge_name}"

        p0 = edge.Curve.value(edge.FirstParameter)
        p1 = edge.Curve.value(edge.LastParameter)
        z_axis = (p1 - p0).normalize()
        
        # Consistent orientation logic (similar to Inventor)
        if ref_up is None:
            # Default reference: Global Z, or Global Y if edge is vertical
            if abs(z_axis.z) > 0.99:
                ref_up = App.Vector(0, 1, 0)
            else:
                ref_up = App.Vector(0, 0, 1)
        
        # Calculate local Coordinate System
        try:
            x_axis = ref_up.cross(z_axis).normalize()
            y_axis = z_axis.cross(x_axis).normalize()
        except:
             # Fallback if ref_up is parallel to z_axis
             if abs(z_axis.z) < 0.9:
                 x_axis = App.Vector(0, 0, 1).cross(z_axis).normalize()
             else:
                 x_axis = App.Vector(0, 1, 0).cross(z_axis).normalize()
             y_axis = z_axis.cross(x_axis).normalize()

        # Create placement matrix
        mat = App.Matrix()
        mat.setCol(0, x_axis)
        mat.setCol(1, y_axis)
        mat.setCol(2, z_axis)
        mat.setCol(3, p0)
        
        sketch_copy.Placement = App.Placement(mat)
        
        return sketch_copy, y_axis
    except Exception as e:
        print(f"[DEBUG] create_placed_sketch failed: {e}")
        return None, None

def extrude_sketch_along_edge(doc, sketch, edge_obj, edge_name):
    """
    Creates a Part::Extrusion of a sketch along an edge (referenced as DirLink).
    """
    try:
        ext = doc.addObject("Part::Extrusion", f"{sketch.Name}_Extrude")
        ext.Base = sketch
        ext.DirMode = "Edge"
        ext.DirLink = (edge_obj, [edge_name])
        ext.LengthFwd = 0.0
        ext.LengthRev = 0.0
        ext.Solid = True
        ext.TaperAngle = 0.0
        ext.TaperAngleRev = 0.0
        
        sketch.ViewObject.Visibility = False
        return ext
    except Exception as e:
        print(f"[DEBUG] extrude_sketch_along_edge failed: {e}")
        return None

def get_beam_width(beam, direction):
    """Heuristic for beam width along a normal."""
    try:
        sh = get_global_shape(beam)
        bb = sh.BoundBox
        # Simple approximation: size of bounding box along projection
        proj = Vector(abs(direction.x), abs(direction.y), abs(direction.z))
        size = (bb.XLength * proj.x) + (bb.YLength * proj.y) + (bb.ZLength * proj.z)
        return size
    except:
        return 20.0 # Default

def get_edge_direction(edge, intersection_point, com):
    """Returns a normal vector pointing AWAY from the joint toward the beam bulk."""
    try:
        # Use vertexes of the skeleton edge to determine direction
        p1 = edge.Vertexes[0].Point
        p2 = edge.Vertexes[1].Point
        v = (p2 - p1).normalize()
        
        # Heuristic: Which vertex is FURTHER from the intersection? 
        # That's the direction of the bulk.
        d1 = (p1 - intersection_point).Length
        d2 = (p2 - intersection_point).Length
        
        # Vector points from intersection towards the far vertex
        bulk_dir = (p2 - intersection_point).normalize() if d2 > d1 else (p1 - intersection_point).normalize()
        
        # Align skeleton unit vector with bulk direction
        if v.dot(bulk_dir) < 0:
            return v * -1
        return v
    except:
        return Vector(0,0,1)

def compute_intersection_point(edge1, edge2):
    """Finds the closest point between two line segments (simplified)."""
    try:
        # For frames, we often intersect at vertexes
        pts1 = [edge1.Vertexes[0].Point, edge1.Vertexes[1].Point]
        pts2 = [edge2.Vertexes[0].Point, edge2.Vertexes[1].Point]
        
        min_dist = 1e12
        best_p = pts1[0]
        for p1 in pts1:
            for p2 in pts2:
                d = (p2 - p1).Length
                if d < min_dist:
                    min_dist = d
                    best_p = p1
        return best_p
    except:
        return Vector(0,0,0)

def compute_miter_plane_normal(edge1, edge2, intersection_point, beam1, beam2, cut_type="Bisect"):
    """Calculates the normal of the miter cut plane."""
    com1 = get_shape_center(get_global_shape(beam1))
    com2 = get_shape_center(get_global_shape(beam2))
    
    d1 = get_edge_direction(edge1, intersection_point, com1)
    d2 = get_edge_direction(edge2, intersection_point, com2)

    # Parallel Case
    if (d1 - d2).Length < 1e-4 or (d1 + d2).Length < 1e-4:
        sep = normalize(com2 - com1)
        ortho = d1.cross(sep)
        if ortho.Length < 1e-6:
            if abs(d1.z) < 0.9: return normalize(d1.cross(Vector(0,0,1)))
            return normalize(d1.cross(Vector(0,1,0)))
        return normalize(ortho)

    if cut_type == "Full Miter":
        w1 = get_beam_width(beam1, d1)
        w2 = get_beam_width(beam2, d2)
        v = (d1 * w2) - (d2 * w1)
        if v.Length < 1e-9: return normalize(d1 - d2)
        return normalize(v)
    
    return normalize(d1 - d2)

def create_cut_plane(intersection_point, normal, size=100000.0):
    normal = normalize(normal)
    u = normalize(normal.cross(Vector(0,0,1))) if abs(normal.z) < 0.9 else normalize(normal.cross(Vector(0,1,0)))
    v = normal.cross(u)
    half = size/2
    p1 = intersection_point + (u * half) + (v * half)
    p2 = intersection_point - (u * half) + (v * half)
    p3 = intersection_point - (u * half) - (v * half)
    p4 = intersection_point + (u * half) - (v * half)
    wire = Part.makePolygon([p1,p2,p3,p4,p1])
    return Part.Face(wire)

def extend_shape_for_trim(shape, point, direction, distance=1000.0):
    """Extends a shape along a direction to ensure valid cut."""
    try:
        all_faces = []
        max_align = -1.0
        
        for i, face in enumerate(shape.Faces):
            n = face.normalAt(0,0)
            c = face.CenterOfMass
            alignment = abs(n.dot(direction))
            d = (c - point).Length
            all_faces.append((d, face, alignment, i))
            if alignment > max_align:
                max_align = alignment
        
        candidates = [f for f in all_faces if f[2] > (max_align - 0.05)]
        candidates.sort(key=lambda x: x[0])
        
        if candidates:
            best_d, target_face, best_align, f_idx = candidates[0]
            ext_vec = direction * (-distance)
            ext_solid = target_face.extrude(ext_vec)
            res = shape.fuse(ext_solid)
            if hasattr(res, "removeSplitter"):
                res = res.removeSplitter()
            return res
    except:
        pass
    return shape

def cut_beams_along_dirlink(beam1, beam2, params, visualize_plane=False):
    """Parametric miter cut between two beams."""
    try:
        sh1 = get_global_shape(beam1)
        sh2 = get_global_shape(beam2)
        
        edge1 = get_dirlink_edge(beam1, global_coord=True)
        edge2 = get_dirlink_edge(beam2, global_coord=True)
        
        if not edge1 or not edge2:
            return sh1, sh2
            
        p_int = compute_intersection_point(edge1, edge2)
        normal = compute_miter_plane_normal(edge1, edge2, p_int, beam1, beam2, params["cut_type"])
        
        gap = params["gap"]
        off_type = params["offset_type"]
        offsets = [gap*0.5, -gap*0.5] if off_type == "Symmetric" else ([0, -gap] if off_type == "Flipped" else [gap, 0])
        if gap <= 0: offsets = [0, 0]

        # Process Beam 1
        d1 = get_edge_direction(edge1, p_int, get_shape_center(sh1))
        ext1 = extend_shape_for_trim(sh1, p_int, d1, 5000.0)
        p1 = p_int + (normal * offsets[0])
        cut1 = create_cut_plane(p1, normal)
        res1 = ext1.common(cut1.makeHalfSpace(get_shape_center(sh1)))
        if res1.isNull() or res1.Volume < 1.0:
            res1 = ext1.common(cut1.makeHalfSpace(p1 - (get_shape_center(sh1) - p1)))
        
        # Remove splitter lines from beam 1
        if res1 and hasattr(res1, "removeSplitter"):
            res1 = res1.removeSplitter()

        # Process Beam 2
        d2 = get_edge_direction(edge2, p_int, get_shape_center(sh2))
        ext2 = extend_shape_for_trim(sh2, p_int, d2, 5000.0)
        p2 = p_int + (normal * offsets[1])
        cut2 = create_cut_plane(p2, normal)
        res2 = ext2.common(cut2.makeHalfSpace(get_shape_center(sh2)))
        if res2.isNull() or res2.Volume < 1.0:
            res2 = ext2.common(cut2.makeHalfSpace(p2 - (get_shape_center(sh2) - p2)))
        
        # Remove splitter lines from beam 2
        if res2 and hasattr(res2, "removeSplitter"):
            res2 = res2.removeSplitter()

        return res1, res2
    except:
        return None, None

def compute_corner_joint_geometry(beam1, beam2, off1, off2):
    """Parametric corner joint logic."""
    try:
        sh1 = get_global_shape(beam1)
        sh2 = get_global_shape(beam2)
        
        edge1 = get_dirlink_edge(beam1, global_coord=True)
        edge2 = get_dirlink_edge(beam2, global_coord=True)
        
        if not edge1 or not edge2: return sh1, sh2
            
        p_int = compute_intersection_point(edge1, edge2)
        com1 = get_shape_center(sh1)
        com2 = get_shape_center(sh2)
        
        away1 = get_edge_direction(edge1, p_int, com1)
        away2 = get_edge_direction(edge2, p_int, com2)
        tow1 = away1 * -1
        tow2 = away2 * -1
        
        # 1. Slave (Inner trim)
        best_f2 = None
        min_dot2 = 1e12
        for face in sh1.Faces:
            n = face.normalAt(0,0)
            if abs(n.dot(away1)) < 0.3:
                dot = n.dot(tow2)
                if dot < min_dot2:
                    min_dot2 = dot
                    best_f2 = face
                    
        res2 = sh2
        if best_f2:
            n2 = best_f2.normalAt(0,0).normalize()
            c2 = best_f2.CenterOfMass
            offset_p2 = c2 - (n2 * off2)
            sh2_ext = extend_shape_for_trim(sh2, p_int, away2, 10000.0)
            cut2 = create_cut_plane(offset_p2, n2)
            res2 = sh2_ext.common(cut2.makeHalfSpace(com2))
            if res2.isNull() or res2.Volume < 1.0:
                 res2 = sh2_ext.common(cut2.makeHalfSpace(offset_p2 - (com2 - offset_p2)))

        # 2. Master (Flush trim)
        best_f1 = None
        max_dot1 = -1e12
        for face in sh2.Faces:
            n = face.normalAt(0,0)
            if abs(n.dot(away2)) < 0.3:
                dot = n.dot(tow1)
                if dot > max_dot1:
                    max_dot1 = dot
                    best_f1 = face
                    
        res1 = sh1
        if best_f1:
            n1 = best_f1.normalAt(0,0).normalize()
            c1 = best_f1.CenterOfMass
            offset_p1 = c1 + (n1 * off1)
            sh1_ext = extend_shape_for_trim(sh1, p_int, away1, 10000.0)
            cut1 = create_cut_plane(offset_p1, n1)
            res1 = sh1_ext.common(cut1.makeHalfSpace(com1))
            if res1.isNull() or res1.Volume < 1.0:
                 res1 = sh1_ext.common(cut1.makeHalfSpace(offset_p1 - (com1 - offset_p1)))

        return res1, res2
    except:
        return None, None
