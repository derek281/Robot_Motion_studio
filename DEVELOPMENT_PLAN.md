# Development plan

| Phase | Deliverables and exit evidence |
|---|---|
| 01 Analysis | Source snapshot, motion/reuse assessment, environment and package inventory, model smoke tests and architecture proposal. |
| 02 Initialization | Create AGENTS.md with all permanent rules before installation, synchronize package ledger and installation history, scaffold modules and test harness, generate exact dependency locks and manifests from the selected baseline. Plan and verify local artifact closure before a clean offline install. |
| 03 Model engine | Import local MJCF/XML and URDF, resolve assets and diagnose missing features, index joints/actuators and select robot packages by fingerprint. Test passive/mimic, continuous, fixed, free and ball joints, malformed documents and mixed-actuator models. |
| 04 Interface | Build shell, model browser, model-backed viewport, REST and bounded WebSocket synchronization. Verify transforms against backend numerical fixtures and browser rendering of real local models. |
| 05 Poses | Generate sliders and numbers, add locks, reset, selection and explicit unit/limit handling; implement pose CRUD, comparison, import/export, mirroring and IK. Test identity and compatibility rejection. |
| 06 Actions | Build keyframe command history, editor, timeline, scrubbing and playback; implement linear/cubic/quintic trajectories, derivative charts and constraint checks; publish JSON Schema, action library and exports. Test ordering, derivative endpoints, sampling and schema/semantic validation. Extend spline and constrained generation after foundational interpolation is verified. |
| 07 Multi-robot | Package Asimov, Booster T2, R1, G1, Go1 and custom model inputs. Validate meshes, units, scene provenance and appropriate variants. Add geometry/contact-aware retargeting and target-side validation. |
| 08 Dynamics | Add actuator controllers, physics stepping, self/external collision, sliding/contact/penetration, COM and support analysis, tracking error and balance criteria under explicit assumptions. Test cases with known failures and track unassessed constraints. |
| 09 External interfaces | Produce ROS 2 JointTrajectory artifacts and adapter contracts; test exports and simulation-only isolation. Keep hardware execution authorization and qualification outside this release path. |
| 10 Qualification | Run regression and offline clean-install validation, measure FPS/latency/simulation time, verify commercial models with actual assets, publish checksummed offline package and manuals, then tag the simulation-only release. |
