# Sprint 0 Acceptance Criteria

- Dimensions and masses are positive.
- Lower joint limit is below upper; neutral lies inside.
- Gait amplitude stays inside available travel.
- Generated XML parses.
- Exactly four hip joints and camera/IMU frames exist.
- Moving links have positive mass and inertia.
- All configured gaits run deterministically.
- Timestamps are monotonic and commands remain bounded.
- CSV contains `time_s`, `gait`, `joint`, `phase_rad`, `target_position_rad`, and `target_velocity_rad_s`.
- No PCA9685, GPIO, or servo library is imported.
