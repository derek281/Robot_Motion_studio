"""Bounded body-position inverse kinematics for model-space editing and retargeting."""
import mujoco as mj
import numpy as np
from scipy.optimize import least_squares


def solve(robot, initial, targets):
    model = robot.model
    controls = list(robot.controls.values())
    if not controls or not targets:
        raise ValueError('IK requires editable joints and target bodies')
    data = mj.MjData(model)
    start = np.asarray(initial, dtype=float)
    addresses = [joint['qpos'] for joint in controls]
    lower, upper = np.array([joint['range'] or [-np.inf, np.inf] for joint in controls]).T
    bodies, positions = [], []
    for name, position in targets.items():
        index = mj.mj_name2id(model, mj.mjtObj.mjOBJ_BODY, name)
        if index <= 0 or len(position) != 3 or not np.isfinite(position).all():
            raise ValueError(f'Invalid IK target: {name}')
        bodies.append(index)
        positions.append(position)

    def residual(values):
        data.qpos[:] = start
        data.qpos[addresses] = values
        robot._apply_dependencies(data.qpos)
        mj.mj_forward(model, data)
        return (data.xpos[bodies] - positions).ravel()

    result = least_squares(residual, np.clip(start[addresses], lower, upper),
                           bounds=(lower, upper), max_nfev=100)
    error = float(np.max(np.linalg.norm(residual(result.x).reshape(-1, 3), axis=1)))
    return data.qpos.copy(), error


def retarget(source, target, action, mapping, scale, tolerance):
    data = mj.MjData(source.model)
    current = target.reset_qpos.copy()
    frames = []
    for frame in action.keyframes:
        data.qpos[:] = frame.qpos
        source._apply_dependencies(data.qpos)
        mj.mj_forward(source.model, data)
        targets = {}
        for source_name, target_name in mapping.items():
            index = mj.mj_name2id(source.model, mj.mjtObj.mjOBJ_BODY, source_name)
            if index <= 0:
                raise ValueError(f'Unknown source body: {source_name}')
            targets[target_name] = data.xpos[index] * scale
        current, error = solve(target, current, targets)
        if error > tolerance:
            raise ValueError(f'Target IK residual {error:.4f} m exceeds tolerance at {frame.time:.3f} s')
        frames.append({'time': frame.time, 'qpos': current.tolist()})
    return frames
