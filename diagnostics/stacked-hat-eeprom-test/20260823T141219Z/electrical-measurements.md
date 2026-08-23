# Runtime I2C electrical measurements

## 2026-08-23 — Unpowered pull-up resistance

**Operator:** SKK
**Physical state:** Raspberry Pi and stacked HAT assembly fully unpowered
**Reference:** Each runtime-I2C signal measured to 3.3 V

| Signal | Measurement |
|---|---:|
| SDA / GPIO2 | 2.0 kΩ to 3.3 V |
| SCL / GPIO3 | 2.0 kΩ to 3.3 V |

SKK confirmed that the initially reported `SCK` label meant I2C `SCL`.

At 3.3 V, a 2.0 kΩ pull-up produces approximately 1.65 mA of low-state sink current:

```text
3.3 V / 2000 Ω = 1.65 mA
```

Illustrative RC rise times for a 2.0 kΩ effective pull-up are approximately:

| Assumed bus capacitance | Calculated 30–70% rise time (`0.8473 × R × C`) |
|---:|---:|
| 100 pF | 169.5 ns |
| 200 pF | 338.9 ns |
| 400 pF | 677.8 ns |

## Interpretation

- The equal 2.0 kΩ measurements do not indicate a gross static SDA short, SCL short, or major pull-up mismatch.
- A 1.65 mA low-state sink current is plausible for I2C devices and is not, by itself, sufficient to explain the deterministic `SDA stuck at low` and `errno 121` failures.
- The value is relatively strong and is consistent with multiple board pull-ups operating in parallel, but dynamic bus capacitance and waveform shape remain unmeasured.
- The kernel's intermittent `SDA stuck at low` report can still arise from a device holding SDA, transient contact behavior, or transaction-time signal-integrity failure that an unpowered resistance measurement cannot reveal.

## Next non-actuating measurement

With servos and Servo HAT external power still disconnected, measure the powered, idle DC voltage of SDA and SCL relative to ground. Do not short adjacent header pins with the meter probe. If both lines idle near 3.3 V, capture transaction-time waveforms with an oscilloscope or logic analyzer; if SDA idles materially low, isolate which stacked board is loading it before further software tests.
