# Universal Robot Motion Studio

URMS is a local simulation workspace for editing robot poses and keyframed motions. Native MuJoCo owns the simulation state. A React and Three.js application runs in the Windows browser while FastAPI runs inside Ubuntu 22.04 AMD64 on WSL2. ROS 2 can remain stopped.

## Launch

From the Ubuntu workspace, run `scripts/launch/studio.sh` and open **http://localhost:8765** in Windows. Change the port with `URMS_PORT` if needed.

On a fresh workspace, follow the [offline installation manual](docs/OFFLINE_INSTALLATION.md). The default catalog references the local Asimov V1, Booster T2 and Unitree R1, G1 and Go1 packages. To register another model or change asset paths, see the [robot model guide](docs/ROBOT_MODEL_GUIDE.md).

- [Workspace controls](docs/USER_MANUAL.md)
- [Action format and export conventions](docs/ACTION_FORMAT.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Qualification status](PROJECT_STATUS.md)
