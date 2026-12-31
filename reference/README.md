# Reference snapshot

Files in this directory come from
[suhanthiru/chassis-controls-testbench at 42eb7a565c](https://github.com/suhanthiru/chassis-controls-testbench/tree/42eb7a565c2e4de28c724f6faf97e27ab3ede29d).
Only line endings have been normalized. These are the original source paths
and Git blob IDs.

| Path | ID |
|---|---|
| src/chassis.c | 8a7285ef223a826145d8aeba3fb2455a6dec16a7 |
| include/chassis.h | 66b26b4c2bf6f07f309ad9de7f45d3e52b7ba499 |
| configs/calibration.json | accb9c363ce6dd76841660666f5bf546d29e2eb0 |
| results/sil/demo-drop_and_late.csv | 9d56b32e128766e1fac6877ca8444f73ce5c1580 |

The CSV records an in-memory, simulated split-friction scenario. A missing
wheel observation is followed by a late packet. It carries aggregate
rejection flags but no raw frame sequence. Use it to replay the health
gate, never to reconstruct unrecorded transport details.
