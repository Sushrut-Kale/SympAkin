# Subgroup Evaluation Report

## DDXPlus Bayesian Engine (`validate`, N=5,000)
| Subgroup | N | Top-1 | 95% Bootstrap CI |
|---|---|---|---|
| `pediatric_lt18` | 899 | `1.0` | `[1.0, 1.0]` |
| `adult_18_to_64` | 3346 | `0.9964` | `[0.9946, 0.9982]` |
| `older_adult_ge65` | 755 | `1.0` | `[1.0, 1.0]` |
| `sex_male` | 2434 | `0.9975` | `[0.9951, 0.9992]` |
| `sex_female` | 2566 | `0.9977` | `[0.9957, 0.9992]` |

## NHAMCS ED Logistic Regression (`n=3204`)
- Pediatric (`<18`, `n=611`): `top1=0.8216`
- Adult (`>=18`): `top1=0.8508`
