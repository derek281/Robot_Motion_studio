# Phase 01 verification

Ran `git --no-optional-locks status --porcelain=v1` and `git --no-optional-locks rev-parse HEAD` in the dashboard repository. Status was empty. The recorded commit is f9e1e2b73d71b6c4df66843da38cc50e14d3926f.

Ran an isolated, read-only `PYTHONDONTWRITEBYTECODE=1 python3` smoke test with MuJoCo 3.10.0 for each entry below. The test invoked `MjModel.from_xml_path`, created `MjData` and called `mj_forward`. Counts are `nbody / njnt / nq / nu / nmesh`, including the world body.

| Input | Observed outcome |
|---|---|
| Asimov ROS source `models/asimo/xmls/{asimov,asimov_integration,asimov_integration_position}.xml` | All failed opening `../assets/meshes/RIGHT_ANKLE_B.STL`. The same missing-path error occurred for the tested public dashboard XMLs and installed original/integration variants. |
| Offline library `sim-model/xmls/asimov.xml` | 29 / 28 / 34 / 0 / 28. A usable original-scene candidate for kinematic work. Match model and mesh provenance before treating it as equivalent to the canonical integration scene. |
| `../Booster_T2/Booster_T2/assets/booster_assets/robots/T2/T2_31dof/T2_31dof.xml` | 33 / 32 / 38 / 31 / 37 |
| `/mnt/d/Unitree_R1_dance_CMU/source/unitree_mujoco/unitree_robots/r1/scene.xml` | 31 / 30 / 36 / 29 / 42 |
| `/mnt/d/Unitree_R1_dance_CMU/source/unitree_mujoco/unitree_robots/g1/scene.xml` | 31 / 30 / 36 / 29 / 36 |
| `/mnt/d/Unitree_R1_dance_CMU/source/unitree_ros/robots/go1_description/urdf/go1.urdf` | 13 / 12 / 12 / 0 / 0. URDF compiled, but the loaded model has no meshes. Resolve and preserve visual assets for viewport acceptance. |

`python3 -m pip --disable-pip-version-check --no-cache-dir check` reported missing aenum for python-can, setuptools conflicts for Torch and colcon-core, and an unsupported PyNaCl distribution. The global Python environment has existing inconsistencies.

`cmp` reported different dashboard and offline-kit npm locks. Local `sha256sum` results for four candidate artifacts are in the package inventory. No dependency installation was attempted.

Scope was XML/URDF compilation and forward kinematics with existing packages. Browser rendering, closed-loop control, dynamic stability, robot hardware, dashboard test suites and reproducible offline installation were outside Phase 01 verification.

## Implementation qualification

- `env -u PYTHONPATH .venv/bin/python -m pytest -q` with local socket support passed 18 tests. These cover native model loading and geometry for all five catalog robots, mimic joints, free-joint qpos addressing, transactional limits, sampled and analytic interpolation, timing constraints, pose/action persistence, action schema, REST, WebSocket, IK, retargeting, collision detection and closed-loop tracking on a synthetic servo model. Go1 COLLADA conversion emitted seven upstream NumPy matrix deprecation warnings.
- The Vite production build succeeded. Vite reported a chunk-size warning for the combined Three.js application bundle.
- The isolated wheel environment passed pip check. A clean development-profile installation and production frontend build also passed from the extracted offline bundle. Logs live under logs/.
- A temporary local server served the app and Asimov V1 geometry. Across 120 serial update/response pairs, the Asimov command WebSocket had 4.630 ms median and 6.342 ms p95 round-trip latency on this host. This benchmark excludes Windows browser rendering.
- Headless Windows Chrome fetched the production page over WSL forwarding, loaded the five-model catalog, opened Asimov V1, fetched its scene and connected its WebSocket. The test used a temporary Windows profile because a WSL filesystem profile produced Windows file-lock errors. Windows browser FPS and full interaction coverage remain unmeasured.
- The later mesh transport verification decodes binary Float32 coordinates and compares them to native MuJoCo mesh vertices in the five commercial model tests. This covers data transport, not visual inspection of every commercial mesh.
