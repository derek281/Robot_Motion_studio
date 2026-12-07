# Project status

## Phase 01 complete · 2026-12-07

Located and inspected the Asimov dashboard, recorded its baseline, evaluated source reuse, checked the local package library and exercised local robot models with MuJoCo. Proposed the independent architecture, directory layout and implementation sequence.

Created `DEVELOPMENT_PLAN.md`, `REQUIRED_PACKAGES.md`, `PROJECT_STATUS.md`, `docs/ARCHITECTURE.md`, `docs/EXISTING_DASHBOARD_ANALYSIS.md`, `docs/REUSABLE_COMPONENTS.md` and `docs/TEST_REPORT.md`. Existing tracked files were unchanged and no source components were extracted. No packages were downloaded, installed, removed or changed. Candidate requirements and compatibility observations are in the ledger.

Open items for Phase 02 and later include resolving the Asimov integration mesh paths, preserving Go1 visual geometry, verifying extraction rights, selecting exact release dependencies and auditing local artifact closure. T2, R1, G1 and the offline Asimov original scene passed the load-and-forward smoke checks. These checks establish only the results documented in the test report.

Phase 02 awaits user instruction. It begins with permanent AGENTS.md rules and project initialization, followed by exact dependency manifests and offline verification.

## Development build · 2026-12-07

| Phase | Delivered and verified |
|---|---|
| 02 Initialization | Independent project, permanent package rules, offline dependency locks, install ledger and regression harness. |
| 03 Model engine | Native MJCF/XML and expanded URDF loaders, catalog/import command, source joint and compiled actuator metadata and local mesh resolution. |
| 04 Graphical interface | React browser workspace and Three.js geometry synchronized from MuJoCo, REST and command WebSocket with revisions. |
| 05 Poses | Model-driven scalar controls, locks, resets, persistent pose operations, configurable mirroring and position IK. |
| 06 Actions | Keyframes, undo/redo, playback, scrubbing, timeline, derivative plotting, five methods, configured-limit retiming, validated schemas and export. |
| 07 Multi-robot | Asimov V1, Booster T2, R1, G1 and Go1 passed model and geometry tests. Go1 resolves supplied COLLADA meshes. Body-position retargeting validated on a synthetic fixture. |
| 08 Validation | Kinematic limit, derivative, continuity and penetration checks, configured static support and support-geometry travel, and position-servo tracking tested on synthetic fixtures. |
| 09 External formats | JSON, CSV, MuJoCo and JointTrajectory-compatible export tested. Simulation service has no hardware-facing execution endpoint. |
| 10 Qualification | Offline build reproduced from a clean extraction. WebSocket round trips measured. Windows Chrome connected to the Asimov scene. Checksummed 0.1.0 offline candidate staged. |

The development build uses the dashboard architecture patterns identified during Phase 01 and existing local models. No dashboard source or assets were copied into the repository or release bundle. Dependency changes, logs and observed versions are in REQUIRED_PACKAGES.md and INSTALL_HISTORY.md.

Release qualification remaining includes browser frame-rate and interaction-performance measurements, commercially configured dynamic controller tests, orientation and contact-constrained retargeting, dynamic balance qualification, true time-optimal trajectory generation and manufacturer-specific execution integrations. The current retimer applies a uniform stretch based on configured scalar limits. Per-group timeline tracks and interactive playback ranges remain open. ROS output is a file artifact. Physical hardware qualification is separate. Version 1.0 is pending.
