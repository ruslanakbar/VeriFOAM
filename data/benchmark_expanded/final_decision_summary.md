# Final Decision Controller Summary Report

## Raw Model Metrics
| Sub-category | N | Top-1 | Top-3 | Ev-Match | CV-Clean | Abstain | Conf Dist |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| controlled_broken | 13 | 100.0% | 100.0% | 100.0% | 100.0% | 0 | high:2, low:3, medium:8 |
| no_error_control | 2 | 0.0% | 0.0% | 0.0% | 100.0% | 0 | low:2 |
| insufficient_evidence_control | 2 | 0.0% | 100.0% | 0.0% | 100.0% | 0 | low:2 |
| public_log_validation | 4 | 75.0% | 100.0% | 0.0% | 100.0% | 0 | medium:4 |
| all_combined | 21 | 76.2% | 90.5% | 61.9% | 100.0% | 0 | high:2, low:7, medium:12 |


## Final Decision Metrics
| Sub-category | N | Top-1 | Top-3 | Ev-Match | CV-Clean | Abstain | Conf Dist |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| controlled_broken | 13 | 100.0% | 100.0% | 100.0% | 100.0% | 0 | high:2, low:3, medium:8 |
| no_error_control | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 2 | low:2 |
| insufficient_evidence_control | 2 | 0.0% | 100.0% | 0.0% | 100.0% | 0 | low:2 |
| public_log_validation | 4 | 75.0% | 100.0% | 0.0% | 100.0% | 0 | medium:4 |
| all_combined | 21 | 85.7% | 100.0% | 71.4% | 100.0% | 2 | high:2, low:7, medium:12 |


## What the Controller Flipped
| Case ID | Case Type | Raw Category | Final Category | Abstain? | Reasons |
| :--- | :--- | :--- | :--- | :--- | :--- |
| exp_013_control_good | no_error_control | boundary_condition_mistake | no_error_or_insufficient_evidence | True | No category-specific fatal/error evidence found; derived confidence is low. |
| exp_014_control_good_log | no_error_control | boundary_condition_mistake | no_error_or_insufficient_evidence | True | No category-specific fatal/error evidence found; derived confidence is low. |

## Decisions Held / Not Changed
Total cases: 21
Total flips/abstentions: 2
Percentage held: 90.5%