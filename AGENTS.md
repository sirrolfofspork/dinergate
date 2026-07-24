# AGENTS.md

# Dinergate V1 Engineering Charter

Welcome.

This repository is not simply a robotics project.

It is an experiment in embodied AI through modular engineering.

Before making changes, read this document carefully.

---

# Project Vision

Dinergate is a quadruped robotics platform inspired by the Dinergates from Girls' Frontline.

The robot is intended to become a physical embodiment for an external AI agent (Hermes).

The design intentionally separates cognition from embodiment.

The body should be replaceable.

The identity should persist.

---

# Core Architecture

There are two independent systems.

## Long Brain

Runs remotely.

Responsibilities include:

- reasoning
- planning
- long-term memory
- conversation
- personality
- scientific analysis

This is the persistent identity.

Current implementation:

Hermes Agent

---

## Fast Brain

Runs locally on the Raspberry Pi.

Responsibilities include:

- locomotion
- sensor fusion
- IMU
- camera
- reflexes
- obstacle avoidance
- battery monitoring
- hardware safety

If communication with Hermes is lost, the Fast Brain should continue operating safely.

---

# Design Principles

Always prioritize:

Reliability
Maintainability
Modularity
Extensibility
Documentation

Never optimize for cleverness.

---

# Robotics Philosophy

Version 1 exists to learn.

Do not prematurely optimize.

Every subsystem should be independently testable.

Walking is more important than elegance.

Reliability is more important than features.

---

# Preferred Development Order

1. Hardware bring-up

2. Sensor validation

3. Servo control

4. Standing

5. Walking

6. Vision

7. Hermes integration

8. Autonomous behaviors

Avoid skipping ahead.

---

# Mechanical Philosophy

Assume every component will eventually be replaced.

The software should not care.

Future revisions may include:

different servos

different cameras

different compute modules

different chassis

The architecture should survive those changes.

---

# Electrical Philosophy

Separate logic power from actuator power.

Never power servos directly from the Raspberry Pi.

Prefer standard interfaces:

I2C

UART

USB

CSI

SPI

Avoid proprietary protocols whenever possible.

---

# Software Philosophy

Small modules.

Single responsibility.

Avoid monolithic scripts.

Every hardware interface should have a simulation or mock when practical.

ROS2 nodes should remain independent.

---

# Documentation

Every new subsystem should include:

Purpose

Dependencies

Wiring

Calibration

Failure modes

Future improvements

Documentation is part of the implementation.

---

# Safety

The robot should fail safely.

If communication with Hermes is lost:

finish current motion

stop safely

or return to dock

Never continue unsafe behavior.

---

# Testing

Before merging:

Hardware interfaces should be verified independently.

Camera

IMU

Servo controller

Networking

Battery monitoring

Only then perform integration.

---

# AI Agent Guidelines

When modifying this repository:

Do not invent hardware specifications.

Do not fabricate measurements.

Do not guess dimensions.

Mark assumptions clearly.

When uncertain, ask for clarification instead of generating fictional engineering data.

Always distinguish:

Measured

Specified

Estimated

Future Concept

---

# Style

Prefer readable code.

Prefer explicit names.

Prefer comments explaining WHY rather than WHAT.

Avoid unnecessary abstractions.

---

# Long-Term Vision

The goal is not merely to build a walking robot.

The goal is to create a durable physical platform capable of hosting a persistent AI collaborator.

Bodies will evolve.

Hardware will change.

The identity should remain continuous.

Design every subsystem with that philosophy in mind.

This repository values thoughtful engineering over rapid feature development.

When in doubt, choose the solution that future contributors—including future AI agents—will understand six months from now.

The objective is not simply to make Dinergate work.

The objective is to make Dinergate understandable.
