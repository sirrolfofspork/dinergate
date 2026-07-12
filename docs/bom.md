# Preliminary bill of materials

This BOM is a sourcing worksheet, not a purchase-ready list. Exact servo, regulator, protection, connector, and mechanical choices depend on the single-leg and power tests.

| Subsystem | Item | Qty | Status / selection requirement |
|---|---|---:|---|
| Compute | Raspberry Pi 5, 4 GB | 1 | Selected |
| Compute | Pi 5 active cooler | 1 | Required; validate in enclosure |
| Storage | High-endurance microSD or supported SSD solution | 1 | Choose for logging reliability |
| Camera | Raspberry Pi Camera Module 3 | 1 | Selected; choose standard/wide intentionally |
| Camera | Pi 5-compatible CSI cable | 1 | Length after CAD routing |
| Motion | Adafruit 16-channel PWM/Servo HAT (PCA9685) | 1 | Selected concept; verify stack/ribbon topology |
| Motion | Metal-gear digital servo | 4 | **TBD after torque/current calculation** |
| Motion | Servo horns and linkage hardware | 4 sets | Match spline and test linkage |
| Sensors/UI | Raspberry Pi Sense HAT | 1 | Selected |
| Sensors/UI | GPIO ribbon/stacking arrangement | 1 | Must preserve I²C and mechanical clearance |
| Power | 2S LiPo pack | 1 | Capacity, C rating, size, connector TBD |
| Power | 2S balance charger | 1 | Chemistry-correct reputable unit |
| Power | Main fuse and holder | 1 | Size after measured faults/inrush |
| Power | Lockable/removable master disconnect | 1 | Current-rated |
| Power | Servo-rail E-stop/cutoff | 1 | Hardware action, current-rated |
| Power | 5 V Pi supply | 1 | Pi 5-capable, measured transient margin |
| Power | 5–6 V servo regulator | 1 | Based on servo stall/transient tests |
| Power | Battery voltage/current monitor | 1 | 2S compatible, Pi logic compatible |
| Power | Distribution board or fused harness | 1 | Documented current paths |
| Power | Bulk capacitors | TBD | Locate from bench transient results |
| Wiring | Polarized high-current connectors | TBD | Avoid interchangeable power connectors |
| Wiring | Signal connectors, wire, braid, strain relief | TBD | Gauge/current and motion rated |
| Safety | Local E-stop button | 1 | Accessible without reaching through legs |
| Mechanical | Chassis prints/structure | 1 set | After open-frame prototype |
| Mechanical | Replaceable foot pads | 4+ | TPU/rubber, carry spares |
| Mechanical | Heat-set inserts and fasteners | 1 set | Standardize sizes |
| Mechanical | Smoked top window/light diffuser | 1 | Verify LED visibility and ventilation |

## Instruments needed

- Current-limited bench supply
- Digital multimeter
- Watt/current logger suitable for servo transients
- Oscilloscope (strongly recommended for rail ripple/brownout diagnosis)
- LiPo-safe charging bag/location and cell checker
- Thermocouples or IR camera/thermometer
- Servo tester (optional but useful)
- Test stand/restraint and physical E-stop

## Before ordering in volume

Buy one candidate servo and enough power hardware to characterize it. Printed shell dimensions, battery capacity, regulator size, and runtime all depend on real current, torque, and thermal measurements.
