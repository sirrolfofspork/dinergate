# Safety and design gates

This is a mobile robot powered by a high-discharge LiPo pack. Treat it as machinery, not a toy.

## Non-negotiable controls

- Use a fused battery lead and a physical master disconnect.
- Provide a hardware means to disable servo power without cutting Raspberry Pi power.
- Never power servos from the Pi 5 V rail or through the PCA9685 logic supply.
- Tie logic and servo grounds at a planned common point.
- Use a proper 2S balance charger and a fire-resistant charging location.
- Add pack undervoltage monitoring; software is not a substitute for a protected power path.
- First servo tests use a current-limited bench supply, no legs attached.
- First leg tests use a restraint/stand with feet off the ground.
- Establish mechanical travel limits before commanding motion.
- A local E-stop must override ROS, Hermes, and gait software.

## Engineering gates

| Gate | Evidence needed before proceeding |
|---|---|
| G0 Architecture | Interfaces, risks, mass target, and test plan reviewed |
| G1 Power bench | Rail voltage, polarity, ripple, peak current, fuse behavior measured |
| G2 Single servo | Pulse limits and stall/current behavior characterized |
| G3 Single leg | Load-bearing linkage proves stride, clearance, and thermal margin |
| G4 Four-leg rig | Standing and tethered gait work on an open test frame |
| G5 Enclosure | Thermal and RF tests pass with shell installed |
| G6 Untethered | E-stop, watchdog, low-battery, and network-loss tests pass |
| G7 Hermes | Authenticated command leases and degraded-mode behavior pass |

## Preliminary hazard log

| Hazard | Consequence | Initial mitigation |
|---|---|---|
| Servo stall | Heat, fire, damaged linkage | Current margin, mechanical stops, software timeout, fuse |
| LiPo short/over-discharge | Fire or pack damage | Fuse, insulated enclosure, BMS/monitor, correct charger |
| Pi brownout from servo transient | Loss of control | Separate regulators, bulk capacitance, grounding/layout tests |
| Stale remote command | Runaway motion | Command lease, local stop, link watchdog |
| Unexpected boot pulse | Leg motion during handling | Servo rail disabled until self-test and explicit arm |
| Tip/fall | Damage or pinch | Tilt threshold, low speed, test stand, keep-clear zone |
| Enclosure heat | Throttling or shutdown | Pi 5 active cooling and measured airflow |
| Pinch points | Injury | Guards, low test current, warning labels, power isolation |

## Bench acceptance targets

Targets are provisional until the leg geometry and chosen servo are known:

- No servo output before an explicit `armed` state.
- Loss of command updates causes controlled stop within 500 ms (tune after gait testing).
- Loss of Hermes heartbeat never bypasses local safety.
- Battery alarm thresholds include sag under peak gait load.
- Regulator and wiring remain within component temperature ratings during a 15-minute worst-case test.
