# Electrical design foundation

## Proposed power tree

```mermaid
flowchart LR
    B["2S LiPo"] --> F["Main fuse"]
    F --> SW["Master disconnect"]
    SW --> PD["Power distribution"]
    PD --> VS["5–6 V high-current servo regulator"]
    VS --> ES["Servo-power cutoff / E-stop"]
    ES --> S["4 × servos via PCA9685 V+"]
    PD --> VP["Regulated 5 V / 5 A Pi supply"]
    VP --> PI["Raspberry Pi 5"]
    PI -->|"3.3 V I²C logic"| PCA["PCA9685"]
    PI -->|"GPIO ribbon / I²C"| SH["Sense HAT"]
    PI -->|"CSI"| CAM["Camera Module 3"]
    G["Planned common ground"] --- VS
    G --- VP
    G --- PI
    G --- PCA
```

## Corrections to the concept diagram

- The PCA9685 board and Sense HAT are both I²C devices; neither should be drawn as downstream of the other in a power chain.
- The PCA9685 has separate logic (`VCC`) and servo (`V+`) domains. Confirm the exact Adafruit HAT implementation and jumper/terminal arrangement before wiring.
- A nominal “5 V/3 A” Pi converter is not the preferred design target for a Pi 5 under load. Select a supply and connector path that meets Pi 5 requirements with measured margin.
- “2S LiPo 7.4 V” is nominal; the rail is about 8.4 V fully charged and falls under load. Every connected device must tolerate the full range.

## Power budget worksheet

Do not size the servo rail from average current. Measure or obtain credible stall/current data for the exact servo at the chosen voltage.

| Load | Qty | Design current each | Coincidence factor | Budget |
|---|---:|---:|---:|---:|
| Raspberry Pi 5 + camera + USB | 1 | TBD (supply target up to 5 A) | 1.0 | TBD |
| Leg servo moving | 4 | TBD | TBD from gait | TBD |
| Leg servo stalled | 4 | TBD | fault case | TBD |
| Sense HAT + PCA logic | 1 set | TBD | 1.0 | TBD |
| Conversion loss | — | — | 15–25% reserve | TBD |

Record regulator continuous and transient ratings, connector ratings, wire gauge, fuse choice, and thermal test results in the final schematic.

## I²C planning

- Pi uses 3.3 V logic. Never introduce 5 V pull-ups to GPIO.
- Confirm PCA9685 and Sense HAT addresses do not conflict using `i2cdetect` during bring-up.
- Long GPIO ribbon cables worsen signal integrity; keep the internal run short and mechanically retained.
- Mount the IMU away from switching inductors, high-current servo wiring, and vibration where practical.

## Battery measurement

The listed hardware has no explicit battery voltage/current sensor. Add one before untethered operation. A suitable monitor must support 2S maximum voltage, Pi-compatible logic, and the expected current/shunt arrangement. Voltage dividers connected directly to GPIO ADC are not possible because the Pi has no onboard analog input.

## Camera and thermal notes

Use the correct Camera Module 3 cable/adapter for the Pi 5 camera connector. Provide active cooling for the Pi 5 and verify the closed shell under camera streaming plus control workload. Do not route the CSI cable beside servo power for long parallel distances.

## Schematic checklist

The future editable schematic in `hardware/schematics/` should show connector pin numbers, wire colors/gauges, fuses, switches, test points, grounding, regulator models, bulk/decoupling capacitance, battery monitor, E-stop behavior, and connector current ratings.
