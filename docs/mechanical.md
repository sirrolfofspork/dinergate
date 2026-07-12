# Mechanical design foundation

## Concept envelope

The supplied concept image suggests approximately 190 mm long × 110 mm wide × 125 mm high and about 750 g. These are visual targets only. A Pi 5, cooling, 2S battery, four metal-gear servos, structure, wiring, and fasteners may exceed that mass or volume.

Start with a mass and volume spreadsheet based on parts actually purchased. Let electronics, connector bend radii, cooling clearance, leg sweep, and center of mass determine the final shell.

## Critical feasibility question: one degree of freedom per leg

A normal walking leg needs at least two independently controlled coordinates to place the foot. With one servo, a mechanical linkage or compliant foot must define the entire foot path. Candidate mechanisms:

- Crank-rocker linkage producing an oval foot path
- Rotating C-leg or spoke-like compliant leg
- Single-axis swept leg with passive spring return
- Paired phase-offset paddling legs

The concept art looks like an articulated leg but the electronics specification permits only one actuator per leg. Resolve this mismatch with a physical single-leg prototype.

### Single-leg test rig acceptance criteria

- Supports at least 2× the expected static load per leg without permanent deformation.
- Produces repeatable forward and return phases without dragging that overwhelms traction.
- Clears the ground sufficiently during recovery on the intended surface.
- Does not exceed servo current/temperature limits during a 15-minute cyclic test.
- Has hard stops outside the software travel range.
- Allows fast replacement of the servo and linkage.

If it fails, the recommended V1 change is two servos per leg (hip pitch + knee) and an appropriately sized controller/power system. Reliability has priority over preserving the four-servo constraint.

## Modular construction

Design as separable modules:

1. **Load-bearing chassis:** servo mounts, battery cradle, Pi tray, grounding points.
2. **Leg cartridges:** servo, horn, linkage, foot, and strain relief removable as one unit.
3. **Front sensor cassette:** camera board, eye lens/bezel, ribbon routing.
4. **Top service lid:** Sense HAT light pipe/window, cooling access, captive fasteners.
5. **Cosmetic shell:** non-structural panels carrying the charcoal/crimson visual language.

## Internal placement

- Battery low and near the geometric center.
- Pi 5 above the battery with active-cooler airflow unobstructed.
- Power conversion separated from the IMU to reduce heat and magnetic/electrical interference.
- Sense HAT rigidly mounted near the body centerline; record its coordinate transform.
- Camera ribbon kept within its bend-radius guidance and away from linkage sweep.
- Connectors accessible without removing leg modules.
- Servo wires routed along structure with service loops and strain relief.

## Materials and fasteners

- Prototype frame: PETG, ASA, or machined sheet/rail; avoid PLA near hot regulators/Pi exhaust.
- Cosmetic panels may use lighter prints once the load path is proven.
- Prefer heat-set inserts and a small standardized fastener set (for example M2.5 for Pi, M3 for chassis where appropriate).
- Use replaceable TPU/rubber foot pads.
- Smoked top window must not thermally insulate the Sense HAT/Pi compartment.

## CAD deliverables

Place editable source files in `hardware/cad/source/` and release meshes/drawings in a versioned release, not the repository working tree. Each part needs material, print orientation, layer/nozzle assumptions, supports, quantity, and revision engraved or documented.
