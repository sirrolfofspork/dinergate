# Simulation Architecture

## Purpose

The simulation stack provides a digital twin for Dinergate development without requiring powered hardware for every software iteration.

## Initial scope

- Preserve CAD and model assets under `simulation/models/`.
- Document coordinate frames before binding models to controllers.
- Support future ROS 2 / simulator integration without coupling the physical Fast Brain code to one simulator.

## Boundaries

- The physical robot remains the source of truth for measured dimensions and actuator behavior.
- Simulation assets may include estimates or placeholders, but those must be labeled clearly.
- No autonomous or actuator behavior should be validated by simulation alone before hardware-safe checks.
