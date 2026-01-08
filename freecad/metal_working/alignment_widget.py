import FreeCAD as App
from PySide6 import QtWidgets, QtCore

class AlignmentWidget(QtWidgets.QWidget):
    """
    A 3x3 grid of radio buttons for selecting anchor point.
    Emits 'alignmentChanged(str)' with values like "Top Left", "Center", etc.
    """
    alignmentChanged = QtCore.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QtWidgets.QGridLayout(self)
        self.layout.setSpacing(2)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.buttons = {}
        self.group = QtWidgets.QButtonGroup(self)
        self.group.setExclusive(True)
        
        # Grid Mapping: (Row, Col) -> Name
        # Row 0: Top, Row 1: Middle, Row 2: Bottom
        # Col 0: Left, Col 1: Center, Col 2: Right
        
        rows = ["Top", "Middle", "Bottom"]
        cols = ["Left", "Center", "Right"]
        
        for r, row_name in enumerate(rows):
            for c, col_name in enumerate(cols):
                if row_name == "Middle" and col_name == "Center":
                    name = "Center"
                else:
                    name = f"{row_name} {col_name}"
                
                btn = QtWidgets.QRadioButton()
                btn.setToolTip(name)
                # Fix size for compactness
                btn.setFixedSize(20, 20) 
                
                self.layout.addWidget(btn, r, c, QtCore.Qt.AlignmentFlag.AlignCenter)
                self.group.addButton(btn)
                self.buttons[name] = btn
                
                # Connect click
                # Using lambda with default arg to capture 'name' correctly
                btn.clicked.connect(lambda checked=False, n=name: self.on_click(n))

        # Default: Center
        self.buttons["Center"].setChecked(True)

    def on_click(self, name):
        self.alignmentChanged.emit(name)

    def set_alignment(self, name):
        if name in self.buttons:
            self.buttons[name].setChecked(True)

    def get_alignment(self):
        for name, btn in self.buttons.items():
            if btn.isChecked():
                return name
        return "Center"
