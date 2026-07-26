# Simulation Workspace

All simulation handoff files intentionally live under `simulation/` so the starter kit stays self-contained and does not conflict with top-level Dinergate layout.

From the repo root or from `simulation/`:

```bash
simulation/scripts/bootstrap_sim.sh   # or: cd simulation && scripts/bootstrap_sim.sh
```

Manual steps (run from `simulation/`):

```bash
python tools/validate_config.py
python tools/generate_urdf.py
python tools/gait_lab.py --gait diagonal_pairs --duration 4
pytest -q tests
```

Gazebo Sim should be added as an adapter after these pass. For a conservative stable environment, a containerized Ubuntu 24.04 + ROS 2 Jazzy + Gazebo Harmonic baseline is reasonable. Evaluate Ubuntu 26.04 + ROS 2 Lyrical separately before pinning the Pi image.

Next additions: `dinergate_description` ROS package, Xacro source, robot-state-publisher launch, Gazebo spawn launch, simulated joint adapter, telemetry collector, and parameter-sweep runner.
