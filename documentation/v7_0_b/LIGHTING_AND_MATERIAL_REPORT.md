# Lighting and Material Report

Updated `HospitalLighting.tsx` and `DoctorCharacter` PBR materials (`build_doctor_v7_0_b_glb.py`):
- ACES Filmic tone mapping (`toneMappingExposure: 1.05`).
- Hemisphere bounce (`0.90 * envIntensity`), warm window key (`1.36`), cool sky-blue fill (`0.58`), cornea catchlight (`0.34`), hair/shoulder rim light (`0.42`).
- Skin roughness `0.47`, subtle subsurface weight `0.06`, iris/pupil clearcoat `0.85` (`roughness 0.04`).
