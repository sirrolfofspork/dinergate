# Dinergate V0 Parametric CAD Starter
# Run this script as a FreeCAD macro.
import FreeCAD as App
import Part

DOC_NAME = "Dinergate_V0_Master"
try:
    App.closeDocument(DOC_NAME)
except Exception:
    pass

doc = App.newDocument(DOC_NAME)

def add_param(sheet, cell, alias, value, unit="mm"):
    sheet.set(cell, f"{value} {unit}" if unit else str(value))
    sheet.setAlias(cell, alias)

def box(name, length, width, height, x=0, y=0, z=0, label=None):
    obj = doc.addObject("Part::Feature", name)
    obj.Label = label or name
    obj.Shape = Part.makeBox(length, width, height)
    obj.Placement.Base = App.Vector(x, y, z)
    return obj

sheet = doc.addObject("Spreadsheet::Sheet", "Parameters")
sheet.Label = "Dinergate Master Parameters"

params = [
    ("A1","body_length",150.0), ("A2","body_width",100.0),
    ("A3","body_height",72.0), ("A4","wall_thickness",3.0),
    ("A5","floor_thickness",3.0), ("A6","camera_corridor_width",18.0),
    ("B1","pi_length",85.0), ("B2","pi_width",56.0),
    ("B3","pi_height",17.0), ("B4","servo_hat_height",16.0),
    ("B5","sense_hat_height",18.0), ("B6","hat_gap",2.5),
    ("B7","stack_x",32.5), ("B8","stack_y",22.0), ("B9","stack_z",28.0),
    ("C1","camera_width",25.0), ("C2","camera_height",24.0),
    ("C3","camera_depth",9.0), ("C4","camera_x",0.0),
    ("C5","camera_y",37.5), ("C6","camera_z",40.0),
    ("D1","servo_length",23.0), ("D2","servo_width",12.0),
    ("D3","servo_height",29.0), ("D4","hip_front_x",22.0),
    ("D5","hip_rear_x",105.0), ("D6","hip_left_y",-6.0),
    ("D7","hip_right_y",94.0), ("D8","hip_z",17.0),
    ("E1","leg_length",62.0), ("E2","leg_width",9.0),
    ("E3","leg_thickness",5.0),
    ("F1","battery_length",75.0), ("F2","battery_width",45.0),
    ("F3","battery_height",22.0), ("F4","battery_x",40.0),
    ("F5","battery_y",27.5), ("F6","battery_z",3.0),
]
for cell, alias, value in params:
    add_param(sheet, cell, alias, value)

def q(alias):
    return sheet.get(alias)

groups = {}
for name in ["Chassis","Electronics","Servos","Legs","Sensors"]:
    groups[name] = doc.addObject("App::DocumentObjectGroup", name)

body = box("BodyEnvelope", q("body_length"), q("body_width"), q("body_height"),
           label="Body envelope (reference)")
body.ViewObject.Transparency = 80
groups["Chassis"].addObject(body)

floor = box("BellyFloor", q("body_length"), q("body_width"), q("floor_thickness"),
            label="Belly structural floor")
groups["Chassis"].addObject(floor)

battery = box("BatteryPlaceholder", q("battery_length"), q("battery_width"),
              q("battery_height"), q("battery_x"), q("battery_y"), q("battery_z"),
              "Battery placeholder")
groups["Electronics"].addObject(battery)

sx, sy, sz = q("stack_x"), q("stack_y"), q("stack_z")
pi = box("RaspberryPi5", q("pi_length"), q("pi_width"), q("pi_height"),
         sx, sy, sz, "Raspberry Pi 5 envelope")
groups["Electronics"].addObject(pi)

servo_hat_z = sz + q("pi_height") + q("hat_gap")
servo_hat = box("ServoHAT", q("pi_length"), q("pi_width"), q("servo_hat_height"),
                sx, sy, servo_hat_z, "PCA9685 Servo HAT envelope")
groups["Electronics"].addObject(servo_hat)

sense_hat_z = servo_hat_z + q("servo_hat_height") + q("hat_gap")
sense_hat = box("SenseHAT", q("pi_length"), q("pi_width"), q("sense_hat_height"),
                sx, sy, sense_hat_z, "Sense HAT envelope")
groups["Electronics"].addObject(sense_hat)

camera = box("CameraModule3", q("camera_depth"), q("camera_width"), q("camera_height"),
             q("camera_x"), q("camera_y"), q("camera_z"), "Camera Module 3 envelope")
groups["Sensors"].addObject(camera)

servo_positions = {
    "FrontLeftServo":  (q("hip_front_x"), q("hip_left_y"),  q("hip_z")),
    "FrontRightServo": (q("hip_front_x"), q("hip_right_y"), q("hip_z")),
    "RearLeftServo":   (q("hip_rear_x"),  q("hip_left_y"),  q("hip_z")),
    "RearRightServo":  (q("hip_rear_x"),  q("hip_right_y"), q("hip_z")),
}
for name, (x,y,z) in servo_positions.items():
    s = box(name, q("servo_length"), q("servo_width"), q("servo_height"),
            x, y, z, name.replace("Servo"," servo"))
    groups["Servos"].addObject(s)

leg_positions = {
    "FrontLeftLeg":  (q("hip_front_x"), q("hip_left_y"), q("hip_z")),
    "FrontRightLeg": (q("hip_front_x"), q("hip_right_y"), q("hip_z")),
    "RearLeftLeg":   (q("hip_rear_x"), q("hip_left_y"), q("hip_z")),
    "RearRightLeg":  (q("hip_rear_x"), q("hip_right_y"), q("hip_z")),
}
for name, (x,y,z) in leg_positions.items():
    leg = box(name, q("leg_thickness"), q("leg_width"), q("leg_length"),
              x + q("servo_length")/2.0, y,
              z - q("leg_length") + q("servo_height")/2.0,
              name.replace("Leg"," leg placeholder"))
    groups["Legs"].addObject(leg)

corridor = box("CameraRibbonCorridor", q("stack_x"), q("camera_corridor_width"),
               q("body_height")-q("floor_thickness"), 0,
               (q("body_width")-q("camera_corridor_width"))/2.0,
               q("floor_thickness"), "Camera ribbon keep-out corridor")
corridor.ViewObject.Transparency = 85
groups["Sensors"].addObject(corridor)

doc.recompute()
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
print("Dinergate V0 master model created. Edit the Parameters spreadsheet and save as FCStd.")
