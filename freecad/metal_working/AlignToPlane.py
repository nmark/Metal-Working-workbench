import FreeCAD as App
import FreeCADGui as Gui
import Part

class AlignToPlaneCommand:
    """
    Select 1 Face from a Frame Member (ExtrudeFeature), then 1 Target Face.
    The Command calculates the offset required to make them planar/aligned.
    """
    def GetResources(self):
        return {
            'Pixmap': 'Part_Mirror', # Placeholder, looks like reflection/alignment
            'MenuText': 'Align to Plane',
            'ToolTip': 'Align a frame face to a target plane (adjusts offsets)'
        }

    def Activated(self):
        self.doc = App.ActiveDocument
        if not self.doc: return
        
        sel = Gui.Selection.getSelectionEx()
        
        # We need exactly 2 selections: Source Face, Target Face
        # Or Source Object (face subobj), Target Object (face subobj)
        
        # Validating selection
        if len(sel) != 2:
            App.Console.PrintMessage("Selection Error: Select [1] Frame Face and [2] Target Plane/Face.\n")
            return
            
        # 1. Source (Frame Member Face)
        sel1 = sel[0]
        if not sel1.HasSubObjects or not sel1.SubElementNames[0].startswith("Face"):
             App.Console.PrintMessage("Selection Error: First selection must be a Face on the Frame Member.\n")
             return
        
        face1_name = sel1.SubElementNames[0]
        obj1 = sel1.Object
        
        # Find the ExtrudeFeature root (using helper from ChangeAlignment or duplicated logic)
        target_feat = self.find_extrude_feature(obj1)
        if not target_feat:
             App.Console.PrintMessage("Selection Error: First object is not a Frame Member (ExtrudeFeature) or dependent.\n")
             return

        # 2. Target (Reference Plane)
        sel2 = sel[1]
        if not sel2.HasSubObjects or not sel2.SubElementNames[0].startswith("Face"):
             # Also allow selecting a DatumPlane object directly without subname?
             # For now require Face
             App.Console.PrintMessage("Selection Error: Second selection must be a Target Face.\n")
             return
             
        face2_name = sel2.SubElementNames[0]
        obj2 = sel2.Object
        
        # Calculate Alignment
        self.align_frame(target_feat, obj1, face1_name, obj2, face2_name)

    def find_extrude_feature(self, obj, visited=None):
        if visited is None: visited = set()
        if obj in visited: return None
        visited.add(obj)
        if hasattr(obj, "Alignment"): return obj
        if hasattr(obj, "Base") and obj.Base:
            res = self.find_extrude_feature(obj.Base, visited)
            if res: return res
        return None

    def align_frame(self, ext_feat, shape_obj, face1_name, target_obj, face2_name):
        try:
            # 1. Get Geometry
            face1 = shape_obj.Shape.getElement(face1_name)
            face2 = target_obj.Shape.getElement(face2_name)
            
            # 2. Calculate Distance Vector (Global)
            # Center of Face1 -> Nearest Point on Plane defined by Face2
            c1 = face1.CenterOfMass
            
            # Target Plane Definition
            if hasattr(face2.Surface, "Axis"): # Plane
                p2 = face2.Surface.Position
                n2 = face2.Surface.Axis
            else:
                # Approximate planar surface at center
                p2 = face2.CenterOfMass
                u, v = face2.Surface.parameter(p2)
                n2 = face2.normalAt(u, v)
                
            # Vector P2 -> C1
            vec_p2_c1 = c1 - p2
            # Signed distance: How far C1 is from Plane along Normal
            dist_signed = vec_p2_c1.dot(n2)
            
            shortest_move_vec = n2 * (-1.0 * dist_signed)
            
            # 3. Retrieve Path Axes (Frenet Frame) same as ExtrudeFeature.execute
            # This defines the orientation of the Sketch Plane in Global Space
            path_link = ext_feat.Path
            if not path_link: return
            
            path_obj = path_link[0]
            sub = path_link[1]
            if isinstance(sub, (list, tuple)): edge_name = sub[0]
            else: edge_name = sub
            
            edge = path_obj.Shape.getElement(edge_name)
            
            # Apply Global Placement of Path Object
            gp_path = path_obj.getGlobalPlacement() if hasattr(path_obj, "getGlobalPlacement") else getattr(path_obj, "Placement", None)
            if gp_path:
                edge = edge.copy()
                if hasattr(path_obj, "Placement") and path_obj.Placement:
                     edge.Placement = path_obj.Placement.inverse().multiply(edge.Placement)
                edge.transformShape(gp_path.toMatrix())
            
            p0 = edge.Curve.value(edge.FirstParameter)
            p1 = edge.Curve.value(edge.LastParameter)
            z_axis = (p1 - p0).normalize() # Extrusion Direction
            
            # Orientation Logic (RefUp)
            ref_up = ext_feat.RefUp if hasattr(ext_feat, "RefUp") else App.Vector(0,0,1)
            # Default fallback logic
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
            
            a = x_axis.dot(n2)
            b = y_axis.dot(n2)
            denom = a*a + b*b
            
            if denom < 1e-9:
                App.Console.PrintMessage("Parallel: Cannot align perpendicular to extrusion direction.\n")
                return
            
            k = -dist_signed / denom
            
            delta_h = k * a
            delta_v = k * b
            
            App.Console.PrintMessage(f"Aligning: dH={delta_h:.2f}, dV={delta_v:.2f}\n")
            
            # Apply
            self.doc.openTransaction("Align to Plane")
            ext_feat.OffsetHorizontal = ext_feat.OffsetHorizontal.Value + delta_h
            ext_feat.OffsetVertical = ext_feat.OffsetVertical.Value + delta_v
            self.doc.commitTransaction()
            self.doc.recompute()
            
        except Exception as e:
            App.Console.PrintError(f"Alignment Error: {e}\n")
