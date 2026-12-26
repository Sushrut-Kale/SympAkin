# Unsupported Anatomy & Mapping Scope Limitations
- Four explicitly documented granular sub-regions (`nail_bed_left`, `nail_bed_right`, `inner_ear_cochlea`, `spleen_parenchyma_internal`) plus symptom type `other` have zero validated DDXPlus diagnostic variable tokens (`E_*`/`V_*`).
- When selected, SympAkin preserves the spatial observation under `confirmation_status = "UNSUPPORTED"` and `mapping_status = "UNSUPPORTED"`, surfacing transparent UI disclosure without fabricating evidence IDs or disease likelihoods.
- Internal skeletal/muscular/organ BodyParts3D meshes serve as spatial localization reference overlays only and never imply direct internal organ diagnosis.
