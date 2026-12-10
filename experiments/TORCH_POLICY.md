# Experiment B: PyTorch Move-Policy Network

Device: **cpu**  
Architecture: **768 → 512 → 512 → 4096**  
Parameters: **2,757,632**  
Training rows: **32,069** · validation: **5,016** · test: **2,906**

| Metric | Value |
|---|---:|
| Top-1 | 2.48% |
| Top-3 | 6.68% |
| Top-5 | 8.95% |
| Macro F1 | 0.0110 |
| Test latency | 0.08 ms/position |
| Artifact size | 10.5 MB |

The network is a candidate prior for Levels 7–8. It is not a value network and
does not predict game outcomes; the supplied dataset has no result labels.
