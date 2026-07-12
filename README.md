# Dinergate V1

Dinergate V1 is a compact quadruped research platform and physical embodiment for **Leva**, a persistent remote AI collaborator. The robot separates the remote, identity-bearing **Long Brain** (Hermes) from the local, safety-critical **Fast Brain** running on a Raspberry Pi 5.

![Dinergate V1 concept](docs/images/dinergate-v1-concept.png)

> **Status:** engineering foundation / pre-prototype. The concept art is a design reference, not a dimensioned mechanical drawing. Power, thermal, gait, and load assumptions must be verified on a bench before assembly.

## V1 priorities

1. Reliable walking
2. Stable standing
3. Camera streaming
4. Hermes communication
5. Docking preparation
6. Expressive behavior

Arms and grippers are intentionally out of scope.

## Start here

- [System architecture](docs/architecture.md)
- [Safety and design gates](docs/safety.md)
- [Bill of materials](docs/bom.md)
- [Electrical design](docs/electrical.md)
- [Mechanical design](docs/mechanical.md)
- [Assembly plan](docs/assembly.md)
- [ROS 2 workspace](ros2_ws/README.md)
- [Bring-up and calibration](docs/calibration.md)
- [Verification plan](docs/testing.md)
- [Roadmap](docs/roadmap.md)

## Repository map

```text
docs/                       Engineering documentation
  images/                   Visual references (not manufacturing drawings)
hardware/
  cad/                      Future source CAD and exported STLs
  schematics/               Future editable electrical schematics
ros2_ws/src/dinergate_robot ROS 2 Python package
```

## Project vision

This project is an experiment in embodied AI through modular robotics. The objective is not merely to build a walking robot, but to create a durable physical platform capable of hosting a persistent AI collaborator. The robot body should evolve over time through improved hardware, sensors, and mechanics, while the AI identity remains continuous through the external Hermes agent. Every design decision should favor maintainability, extensibility, and long-term iteration over short-term novelty.

## Important engineering note

One rotary servo per leg gives each leg only one actively controlled degree of freedom. That can support a constrained shuffling, paddling, or linkage-defined gait, but it cannot independently command foot height and fore/aft placement like a conventional quadruped. The first mechanical milestone is therefore a **single-leg linkage test rig**. Do not commit to the body shell until that rig proves adequate ground clearance, stride, torque margin, and repeatability. See [Mechanical design](docs/mechanical.md).

## License and IP

No license has been selected yet. The Dinergate inspiration and *Girls' Frontline* are third-party intellectual property; keep any public release visually distinct and review naming, marks, and distribution rights before commercialization.
