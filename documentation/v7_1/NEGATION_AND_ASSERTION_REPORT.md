# Negation and Assertion Report

Clause-scoped negation barriers across contrastive conjunctions (`but`/`लेकिन`/`पण`/`lekin`/`pan`). `unknown_to_absent_conversions=0`.

Known defect: Hindi postposition `"पर"` ("on") collides with the contrastive conjunction `"पर"` ("but"), prematurely splitting clauses such as `"शायद मुझे त्वचा पर चकत्ते है"` and `"अगर मुझे त्वचा पर चकत्ते हुआ तो?"`. Inherently negative concepts (`E_103`, `E_161`) also stay `PRESENT` on synthetic double-negation templates.
