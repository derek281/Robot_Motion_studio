# Proposed architecture

React and TypeScript provide the editing workspace in the Windows browser. FastAPI runs in WSL2 with REST for document and model operations and a WebSocket for interactive simulation. Use the dashboard's Three.js camera and rendering patterns where reusable. The backend publishes authoritative geometry transforms and diagnostics. Package actual meshes once per model fingerprint and test matrix, quaternion and axis conversions against MuJoCo. Use headless image streaming only if needed and qualified on this WSL environment.

The model importer stages local assets and resolves MJCF includes, URDF mesh paths and configured package mappings within explicit asset roots. Compile with MuJoCo, retain source-level relationship metadata and report unsupported features or unresolved resources. Treat XML file extensions as a hint and identify the document from its root. Fingerprint the source and all resolved model assets. Derive separate qpos and velocity addresses, DOF widths, actuator transmissions and constraint relationships. Show passive and coupled joints in the hierarchy and expose controls for configured independent coordinates. Represent free and ball joints with explicit translation/quaternion fields. Keep unknown limits unset. Robot packages provide version, geometry provenance, DOF overrides, limits, groups, mirror mappings and contact definitions.

Each session owns its mutable MjData and serializes changes. Validate an entire update before applying it, run mj_forward, and return the accepted state with a session revision. Coalesce incoming slider deltas by coordinate and discard stale messages by model/session generation and sequence. Send bounded latest-state frames. Dynamic playback maintains a separate state and uses configured controllers, actuator input and mj_step. Measure latency and throughput on the target setup.

Store named pose and action documents against exact robot/model fingerprints. Use radians, meters and seconds internally, UUIDs, timestamps and explicit coordinate ordering. Keyframes carry time, optional derivatives, root pose, contacts and segment settings. Validate JSON shape and cross-field invariants independently. Playback and export share a numerical sampler for position through jerk. Document endpoint conditions and discontinuities. Check polynomial extrema between samples where possible. Preserve missing physical limits as unassessed and separate kinematic findings, dynamic simulation results and hardware verification. Exports produce native JSON, CSV, MuJoCo data and ROS 2-compatible artifacts without starting ROS.

Physical integration is separate. The Asimov adapter preserves the validated action → motion action executor → position trajectory safety gate → JointTrajectoryController → hardware interface → actuators chain. Studio UI inputs terminate at the simulation service. Retargeting solves mapped end-effector and contact objectives in the target model and reruns target validation.

## Proposed repository layout

```text
robot_motionn_studio/
  frontend/              browser workspace
  backend/               API, session and document services
  simulation/            MuJoCo model and session tools
  algorithms/            kinematics, interpolation, validation, retargeting
  robots/                asimov_v1, booster_t2, unitree_r1, unitree_g1, unitree_go1, custom
  adapters/              optional file exporters and external interfaces
  schemas/               pose, robot and action versioned schemas
  libraries/             poses, actions and trajectories
  config/                application defaults
  scripts/               download, install, verify and launch
  dependencies/          apt, python, npm, ros2 and manifests
  offline_packages/      local staging, excluded from source control
  tests/                 unit, API, frontend and model regression suites
  logs/                  verification and installation logs
  docs/                  architecture, offline installation, formats and manuals
```

Use the existing Git root and keep active builds on the Linux filesystem. Store transferable offline bundles on the Windows drive.

## Development build choices

The local importer accepts trusted administrator-registered files and explicit local package mappings. Desktop browser users select models from that catalog. Binary Float32 mesh coordinates and Uint32 face indices are carried as base64 in the scene response. Kinematic updates carry geom transforms only. The installer pins all Python wheels by digest and checks the Linux AMD64 npm cache against lockfile integrity before any install.
