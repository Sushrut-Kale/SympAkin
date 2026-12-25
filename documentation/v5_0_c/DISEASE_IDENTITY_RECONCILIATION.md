# 49-Pathology Disease Identity Reconciliation
Anomalies fixed cleanly via derived translation table without mutating frozen V3.1 classes:
```json
{
  "total_v3_classes": 49,
  "anomalies": [
    {
      "v3_disease_id": "MONDO:0008259",
      "v3_name": "Primary spontaneous pneumothorax",
      "v5a_erroneous_canonical": "CANDIS_b3740b140bc81b",
      "v5a_name": "familial spontaneous pneumothorax",
      "corrected_canonical": "CANDIS_b3740b140bc81b"
    },
    {
      "v3_disease_id": "MONDO:0008399",
      "v3_name": "Sarcoidosis",
      "v5a_erroneous_canonical": "CANDIS_a5a6aaa1fa839e",
      "v5a_name": "sarcoidosis, susceptibility to, 1",
      "corrected_canonical": "CANDIS_6449c372dfbf5d"
    }
  ],
  "susceptibility_loci_in_catalog": 658
}
```
