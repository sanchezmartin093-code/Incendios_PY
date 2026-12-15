# Table S42. Architecture-specific runtime of the national alert pipeline

| Environment | Python arch | Translated | Host CPU | Stage | Time (s) | Peak RSS (MB) |
|---|---|---|---|---|---:|---:|
| arm64_local | arm64 | 0 | Apple M5 | 1. Ingesta, priors causales y gating | 1.425 | 1588.7 |
| arm64_local | arm64 | 0 | Apple M5 | 2. Inferencia dual LightGBM | 0.538 | 1588.7 |
| arm64_local | arm64 | 0 | Apple M5 | 3. Agregación y boletín | 0.024 | 1588.7 |
| arm64_local | arm64 | 0 | Apple M5 | TOTAL PIPELINE NACIONAL | 1.987 | 1588.7 |
| x86_64_ubuntu | x86_64 | unknown | AMD EPYC 7763 64-Core Processor | 1. Ingesta, priors causales y gating | 4.772 | 1529.1 |
| x86_64_ubuntu | x86_64 | unknown | AMD EPYC 7763 64-Core Processor | 2. Inferencia dual LightGBM | 1.567 | 1529.1 |
| x86_64_ubuntu | x86_64 | unknown | AMD EPYC 7763 64-Core Processor | 3. Agregación y boletín | 0.059 | 1529.1 |
| x86_64_ubuntu | x86_64 | unknown | AMD EPYC 7763 64-Core Processor | TOTAL PIPELINE NACIONAL | 6.398 | 1529.1 |
