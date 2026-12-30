# Software Rendering Fallback Report

SwiftShader detection (`isSoftwareGl`) in `ConsultationCanvas.tsx` automatically caps DPR to `[0.75, 0.85]`, disables shadows, lowers animation cadence to `20 Hz`, switches to `frameloop='demand'` when hidden, and displays a user-visible warning banner (`software_protection_banner_visible=True`) with a 1-click `Switch to 2D Accessible View` button.
