# Experiment A: Move-Policy Model Comparison

Run: `20261210T091014Z`  
Sample: **39,991** rows; train/validation/test **32,069/5,016/2,906**  
Dataset rows available: **2,632,753**

| Model | Top-1 | Top-3 | Top-5 | Macro F1 | Latency ms/row | Size KB |
|---|---:|---:|---:|---:|---:|---:|
| decision_tree | 0.0131 | 0.0313 | 0.0430 | 0.0028 | 0.0353 | 854.4 |
| logistic_regression | 0.0382 | 0.0850 | 0.1204 | 0.0107 | 0.1244 | 9646.5 |
| random_forest | 0.0237 | 0.0496 | 0.0637 | 0.0071 | 0.3453 | 12107.3 |
| mlp | 0.0296 | 0.0671 | 0.1019 | 0.0122 | 0.0984 | 14551.0 |
| gradient_boosting | 0.0313 | 0.0650 | 0.0874 | 0.0024 | 0.0985 | 248.7 |

## Methodology and limitations

- 12-plane board encoding; no side-to-move feature because the CSV does not provide one.
- Exact-position hash groups keep identical boards in one split.
- Near-duplicate positions are not grouped; the CSV has no game IDs or histories.
- Promotions are excluded because from/to labels cannot identify the promoted piece.
- Low top-1 accuracy reflects a small 40k sample of mostly unique positions and missing contextual features; it is not evidence of chess strength.
- Gradient boosting is constrained to the 50 most frequent move classes; its scores still count misses on all test labels.
- Random Forest uses the compact 30-tree configuration to keep cold load and inference practical.
- The policy is a candidate prior only. python-chess remains the authority for legality.