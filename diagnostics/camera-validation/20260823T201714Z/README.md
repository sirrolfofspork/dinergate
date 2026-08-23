# DG-022 — IMX708 NoIR camera validation

**Validation ID:** `20260823T201714Z`
**Target:** `leva@dinergate.local`
**Kernel:** `7.0.0-1017-raspi`
**Servo state:** external Servo HAT `V+` off; no actuator commands issued

## Scope

Validate the physically installed Raspberry Pi Camera Module 3 NoIR before body fabrication:

1. enumerate the sensor and media pipeline as the non-root runtime user;
2. capture one bounded still with metadata;
3. capture one bounded 10-second H.264 stream;
4. decode the complete stream and inspect representative image output;
5. inspect kernel camera messages;
6. distinguish camera hardware health from the current ROS placeholder node.

No boot configuration, package installation, reboot, servo power, or actuator output was used.

## Runtime stack

```text
libcamera0.7: 0.7.0-1ubuntu2
rpicam-apps: 1.11.1-1ubuntu2
v4l-utils: 1.32.0-2ubuntu1
```

The `leva` account has `video`, `render`, and `i2c` group membership. Camera enumeration and capture both succeeded without sudo.

## Sensor enumeration

`rpicam-hello --list-cameras` reported:

```text
0 : imx708_noir [4608x2592 10-bit RGGB]
1536x864 at up to 120.13 fps
2304x1296 at up to 56.03 fps
4608x2592 at up to 14.35 fps
```

The sensor path is:

```text
/base/axi/pcie@1000120000/rp1/i2c@80000/imx708@1a
```

The active media pipeline contains:

- `rp1-cfe` capture devices `/dev/video0` through `/dev/video7` and `/dev/media0`;
- PiSP backend devices `/dev/video20` through `/dev/video35` and `/dev/media1`/`2`;
- the IMX708 NoIR sensor bound to the RP1 CSI front end.

Kernel evidence reports camera module ID `0x0381`, selects `imx708_noir`, registers all expected RP1 CFE nodes, and uses a 900 Mbps link rate during capture. The filtered boot/current log contains no camera `error`, `fail`, `timeout`, `overflow`, `underflow`, `CRC`, or corruption match.

## Still capture

Command characteristics:

```text
camera=0
preview=off
timeout=3000 ms
resolution=2304x1296
encoding=JPEG
quality=90
```

The pipeline selected the native 2304x1296 10-bit sensor mode and reported `Still capture image received`.

Artifact:

```text
camera-test.jpg
size=430971 bytes
sha256=923ee2a77521ff81ba8147e82819ace298747068edb2be33c116b5c5ce7e461b
format=baseline JPEG, RGB, 2304x1296
```

Remote and coordinator hashes match.

Metadata:

```text
AfState=2
FocusFoM=75
LensPosition=3.655478
ExposureTime=66642 us
AnalogueGain=7.816794
DigitalGain=1.003539
Lux=10.840713
SensorTemperature=31 C
ScalerCrop=(0,0)/4608x2592
```

Visual inspection:

- valid, non-empty coherent image;
- nearby fabric texture and room objects are visible;
- frame is mostly obstructed by fabric because of temporary camera placement;
- image orientation is rotated relative to the room because the loose camera is not mounted;
- low light caused a 66.6 ms exposure and high analogue gain, producing softness/noise;
- green/purple cast is plausible for a NoIR sensor under indoor illumination;
- no tearing, horizontal band corruption, dead region, truncation, or obvious CSI/ribbon fault;
- final focus and framing must be reassessed after mounting in the body/camera cassette.

## Stream capture

Command characteristics:

```text
camera=0
preview=off
timeout=10000 ms
resolution=1536x864
requested_framerate=30
codec=H.264
```

The pipeline selected the native 1536x864 sensor mode and terminated normally on the requested 10-second timeout.

Artifact:

```text
camera-stream-10s.h264
size=9564614 bytes
sha256=c9a13880400ecf1db6cd0149f005896375ba8272bc1e84474ec5f86cf7b5e9d6
codec=H.264 High profile, level 4.0
resolution=1536x864
encoded_frames=289
encoder_reported_bitrate=7946.50 kb/s
```

Remote and coordinator hashes match. Full-stream FFmpeg decoding returned `0` with an empty error log. A midpoint frame (`stream-frame-140.jpg`) decoded as a coherent image with the same temporary obstruction, low-light softness, and NoIR cast. It contains no visible tearing, corruption, or dead frame region.

The raw elementary H.264 stream has no container timestamps suitable for precise frame-rate/duration analysis; the 289-frame count is evidence of sustained output, not a calibrated throughput benchmark.

## Non-blocking warnings

`rpicam` logged:

- no static sensor properties available for `imx708_noir`;
- unverified default sensor delays;
- no `rpi.syc` algorithm;
- unsupported V4L2 `Nc30`/`Nc12` format warnings;
- still capture did not use temporal denoise and suggested `--zsl` for best results.

These did not prevent enumeration, autofocus, still capture, streaming, or complete decode. They should be revisited when updating the camera stack or tuning final image quality, but they are not evidence of a current sensor/ribbon failure.

## ROS integration boundary

`dinergate_robot.camera_node` remains a lifecycle placeholder. With hardware selected it publishes `backend_not_configured`; it does not acquire or publish frames.

Therefore this validation proves:

- camera module detection;
- non-root runtime access;
- CSI/RP1/PiSP operation;
- still-image capture;
- bounded sustained H.264 capture;
- valid image and video decoding.

It does **not** prove:

- ROS image publication;
- camera calibration or `camera_info`;
- final body/cassette field of view;
- final orientation or optical transform;
- long-duration thermal streaming;
- vision inference performance.

## Conclusion

The IMX708 NoIR camera hardware and Raspberry Pi capture pipeline are healthy for pre-body development. No hardware correction is indicated. The next camera engineering task is a real ROS-supported frame backend, while physical intrinsics, orientation, vignetting, and transform calibration must wait until the camera cassette and body are assembled.
