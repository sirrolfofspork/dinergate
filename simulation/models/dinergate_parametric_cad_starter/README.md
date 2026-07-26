# Dinergate Parametric CAD Starter

This starter pack creates a parameter-driven Dinergate V0 engineering assembly in FreeCAD.

## Files

- `freecad/Dinergate_V0_Master.FCMacro.py` — creates the master model.
- `config/dimensions.yaml` — shared dimensions for future CAD/simulation use.
- `docs/measurement_checklist.md` — measurements needed before manufacturing.

## Use

1. Open FreeCAD.
2. Create a macro and paste/run `Dinergate_V0_Master.FCMacro.py`.
3. Open the generated `Parameters` spreadsheet.
4. Replace placeholders with measured values.
5. Save the document as `Dinergate_V0_Master.FCStd`.

This first model is an engineering mock-up: component envelopes, board stack, belly battery,
camera corridor, hip servos, and rigid placeholder legs. The next revision should add mounting
holes, connector keep-outs, cooling space, horn sweep volumes, and removable modules.
