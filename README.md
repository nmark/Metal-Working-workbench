# MetalWorking Workbench for FreeCAD

A professional FreeCAD workbench for designing metal frame structures with parametric features for extrusion, joints, and alignment.

![Workbench Logo](./docs/screenshots/workbench_logo.png)
<!-- TODO: Add workbench logo screenshot -->

## Features

### 🔧 Core Tools

#### Extrude Sketch Along Path
Create metal frame members by extruding a profile sketch along selected edges with full alignment control.

![Extrude Sketch Tool](./docs/screenshots/extrude_sketch.png)
<!-- TODO: Add screenshot showing the Extrude Sketch dialog and a sample extrusion -->

**Features:**
- Multi-edge selection for batch extrusion
- 9-point alignment grid (Top Left, Center, Bottom Right, etc.)
- Profile rotation control
- Horizontal and vertical offset adjustments
- Live preview with yellow transparency

#### Miter Cut
Create precise miter joints between two frame members with configurable gap and offset strategies.

![Miter Cut Tool](./docs/screenshots/miter_cut.png)
<!-- TODO: Add screenshot showing two beams with a miter cut joint -->

**Features:**
- Bisect or Full Miter cut types
- Gap control with symmetric, flipped, or default offset
- Automatic geometry cleanup with `removeSplitter()`
- Parametric updates when source geometry changes

#### Trim/Extend
Trim or extend frame members to a target face or plane with offset control.

![Trim Extend Tool](./docs/screenshots/trim_extend.png)
<!-- TODO: Add screenshot showing a beam being trimmed to a plane -->

**Features:**
- Multi-beam selection
- Face or plane target selection
- Offset distance control
- Automatic extension for proper cutting
- Smart face detection for optimal results

#### Corner Joint
Create L-shaped corner joints with master/slave relationship for clean intersections.

![Corner Joint Tool](./docs/screenshots/corner_joint.png)
<!-- TODO: Add screenshot showing an L-shaped corner joint -->

**Features:**
- Two-beam selection
- Offset control for each member
- Master beam passes through, slave beam butts against it
- Automatic face selection for optimal joint geometry

### 🎯 Alignment Tools

#### Change Alignment
Modify alignment properties of existing frame members interactively.

![Change Alignment Tool](./docs/screenshots/change_alignment.png)
<!-- TODO: Add screenshot showing the Change Alignment dialog -->

**Features:**
- 9-point alignment grid
- Rotation control (-360° to +360°)
- Horizontal and vertical offset adjustments
- Auto-apply for instant feedback
- Works on selected features or entire groups

#### Align to Plane
Automatically align a frame face to a target plane by calculating required offsets.

![Align to Plane Tool](./docs/screenshots/align_to_plane.png)
<!-- TODO: Add screenshot showing before/after alignment to a plane -->

**Features:**
- Select source face on frame member
- Select target face or plane
- Automatic offset calculation using Frenet frame mathematics
- Adjusts `OffsetHorizontal` and `OffsetVertical` properties

## Installation

### Method 1: FreeCAD Addon Manager (Recommended)
1. Open FreeCAD
2. Go to **Tools → Addon Manager**
3. Search for "MetalWorking"
4. Click **Install**
5. Restart FreeCAD

### Method 2: Manual Installation
1. Download or clone this repository
2. Copy the `freecad/metal_working` folder to your FreeCAD `Mod` directory:
   - **Windows**: `C:\Users\<username>\AppData\Roaming\FreeCAD\Mod\`
   - **Linux**: `~/.FreeCAD/Mod/`
   - **macOS**: `~/Library/Application Support/FreeCAD/Mod/`
3. Restart FreeCAD

## Usage

### Getting Started

1. **Activate the Workbench**
   - Select "MetalWorking" from the workbench dropdown menu
   
   ![Workbench Selection](./docs/screenshots/workbench_selection.png)
   <!-- TODO: Add screenshot showing workbench selection dropdown -->

2. **Create a Profile Sketch**
   - Use the Sketcher workbench to create your frame profile (e.g., rectangle, I-beam, tube)
   
   ![Profile Sketch](./docs/screenshots/profile_sketch.png)
   <!-- TODO: Add screenshot showing a sample profile sketch -->

3. **Create a Path Sketch**
   - Create a sketch with edges defining the frame member paths
   
   ![Path Sketch](./docs/screenshots/path_sketch.png)
   <!-- TODO: Add screenshot showing a path sketch with multiple edges -->

4. **Extrude Along Path**
   - Click the **Extrude Sketch** tool
   - Select your profile sketch
   - Select one or more path edges
   - Adjust alignment, rotation, and offsets as needed
   - Click **OK**

### Example Workflow: Simple Frame

![Complete Frame Example](./docs/screenshots/complete_frame.png)
<!-- TODO: Add screenshot showing a complete frame structure -->

1. Create a rectangular profile sketch (e.g., 40mm × 40mm)
2. Create a path sketch with 4 edges forming a rectangle
3. Use **Extrude Sketch** to create all 4 frame members
4. Use **Corner Joint** to connect the corners
5. Adjust alignment as needed with **Change Alignment**

## Toolbars

### Tools Toolbar
- **Extrude Sketch**: Create frame members along paths
- **Miter Cut**: Create miter joints between members
- **Trim/Extend**: Trim or extend members to faces
- **Corner Joint**: Create L-shaped corner joints

### Alignment Toolbar
- **Change Alignment**: Modify alignment of existing members
- **Align to Plane**: Auto-align face to target plane

## Technical Details

### Parametric Features
All features are fully parametric using FreeCAD's `FeaturePython` framework:
- **ExtrudeFeature**: Base frame member with alignment properties
- **MiterFeature**: Parametric miter joint
- **TrimExtendFeature**: Parametric trim/extend operation
- **CornerJointFeature**: Parametric corner joint

### Properties
Each `ExtrudeFeature` includes:
- `Profile`: Link to profile sketch
- `Path`: Link to path edge (DirLink)
- `RefUp`: Reference up vector for orientation
- `Alignment`: 9-point anchor selection
- `ProfileRotation`: Rotation angle around anchor
- `OffsetHorizontal`: Horizontal offset in mm
- `OffsetVertical`: Vertical offset in mm

### Coordinate Systems
The workbench uses Frenet frames for proper orientation:
- **Z-axis**: Along extrusion direction (path edge)
- **X-axis**: Horizontal (from `RefUp` cross Z)
- **Y-axis**: Vertical (Z cross X)

## Requirements

- FreeCAD 1.0 or later
- Python 3.8+
- PySide6 (included with FreeCAD)

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

This workbench is not released under any license.

## Support

- **Issues**: Report bugs or request features on [GitHub Issues](https://github.com/yourusername/MetalWorking/issues)
- **Forum**: Discuss on the [FreeCAD Forum](https://forum.freecadweb.org/)

## Changelog

### Version 1.0.0 (Current)
- ✅ Extrude Sketch with 9-point alignment
- ✅ Miter Cut with gap control
- ✅ Trim/Extend to faces
- ✅ Corner Joint creation
- ✅ Change Alignment tool
- ✅ Align to Plane tool
- ✅ Parametric feature updates
- ✅ 3D icon set with blue/yellow theme


