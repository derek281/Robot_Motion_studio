"""Offline validation and position-actuator tracking on isolated MjData."""
import mujoco as mj
import numpy as np
from scipy.spatial import ConvexHull, QhullError


def validate(robot, trajectory, rate):
    model = robot.model
    data = mj.MjData(model)
    times, positions, _ = trajectory.samples(min(rate, 60))
    limits = []
    for joint in robot.controls.values():
        address = joint['qpos']
        bounds = joint['range']
        low, high = trajectory.extrema(address)
        if bounds and (low < bounds[0] - 1e-8 or high > bounds[1] + 1e-8):
            limits.append({'joint': joint['name'], 'quantity': 'position', 'minimum': low, 'maximum': high})
        configured = robot.config.get('motion_limits', {}).get(joint['name'], {})
        for order, key in enumerate(('velocity', 'acceleration', 'jerk'), 1):
            if key in configured:
                low, high = trajectory.extrema(address, order)
                if max(abs(low), abs(high)) > configured[key]:
                    limits.append({'joint': joint['name'], 'quantity': key, 'minimum': low, 'maximum': high})
    pairs = {}
    unstable_frames = 0
    assessed_support = 0
    support_geoms = set(robot.config.get('support_geoms', []))
    ground_geoms = set(robot.config.get('ground_geoms', []))
    previous_support = {}
    support_travel = {}
    for time, position in zip(times, positions):
        robot._apply_dependencies(position)
        data.qpos[:] = position
        mj.mj_forward(model, data)
        support_points = []
        current_support = {}
        for contact in data.contact:
            ids = sorted([int(contact.geom1), int(contact.geom2)])
            names = [mj.mj_id2name(model, mj.mjtObj.mjOBJ_GEOM, index) for index in ids]
            if contact.dist < -0.001:
                kind = 'self' if all(model.geom_bodyid[ids]) else 'environment'
                key = tuple(ids)
                if key not in pairs or contact.dist < pairs[key]['distance']:
                    pairs[key] = {'geom_ids': ids, 'geoms': names, 'classification': kind,
                                  'distance': float(contact.dist), 'time': float(time)}
            if support_geoms.intersection(names) and ground_geoms.intersection(names):
                support_points.append(contact.pos[:2].copy())
                for index, name in zip(ids, names):
                    if name in support_geoms:
                        current_support[name] = data.geom_xpos[index, :2].copy()
        for name, position in current_support.items():
            if name in previous_support:
                displacement = float(np.linalg.norm(position - previous_support[name]))
                support_travel[name] = support_travel.get(name, 0.0) + displacement
        previous_support = current_support
        if len(support_points) >= 3:
            try:
                polygon = ConvexHull(support_points)
            except QhullError:
                continue
            assessed_support += 1
            equations = polygon.equations
            unstable_frames += bool(np.any(equations[:, :2] @ data.subtree_com[0, :2] + equations[:, 2] > 1e-6))
    discontinuities = trajectory.discontinuities([joint['qpos'] for joint in robot.controls.values()])
    return {
        'status': 'constraint_violations' if limits or pairs or unstable_frames or discontinuities else 'kinematically_valid',
        'samples': len(times), 'limit_violations': limits, 'penetrations': list(pairs.values()),
        'discontinuities': discontinuities, 'static_support_assessed_frames': assessed_support,
        'outside_static_support_frames': unstable_frames,
        'support_geom_planar_travel_m': support_travel,
        'derivative_limits_configured': robot.config.get('motion_limits', {}),
        'dynamic_simulation': False, 'hardware_verified': False,
    }


def track(robot, trajectory):
    model = robot.model
    mapping = robot.config.get('position_actuators', {})
    if not mapping:
        raise ValueError('Configure verified MuJoCo position actuators before dynamic tracking')
    bindings = []
    for joint_name, actuator_name in mapping.items():
        joint = robot.controls[joint_name]
        index = mj.mj_name2id(model, mj.mjtObj.mjOBJ_ACTUATOR, actuator_name)
        if index < 0 or int(model.actuator_trnid[index, 0]) != joint['id'] or model.actuator_trntype[index] != mj.mjtTrn.mjTRN_JOINT:
            raise ValueError(f'Invalid joint transmission: {actuator_name}')
        gear = float(model.actuator_gear[index, 0])
        if (
            model.actuator_dyntype[index] != mj.mjtDyn.mjDYN_NONE
            or model.actuator_gaintype[index] != mj.mjtGain.mjGAIN_FIXED
            or model.actuator_biastype[index] != mj.mjtBias.mjBIAS_AFFINE
            or gear == 0 or model.actuator_gainprm[index, 0] <= 0
            or not np.isclose(model.actuator_biasprm[index, 1], -model.actuator_gainprm[index, 0])
        ):
            raise ValueError(f'Actuator is not a supported position servo: {actuator_name}')
        bindings.append((joint['qpos'], joint['dof'], index, gear))
    dt = float(model.opt.timestep)
    steps = int(np.ceil(trajectory.duration / dt))
    if steps > 200000:
        raise ValueError('Dynamic simulation exceeds the step budget')
    data = mj.MjData(model)
    data.qpos[:] = trajectory.sample(0)
    robot._apply_dependencies(data.qpos)
    peak_error = np.zeros(len(bindings))
    peak_force = np.zeros(len(bindings))
    saturation = 0
    for step in range(steps):
        goal = trajectory.sample(min((step + 1) * dt, trajectory.duration))
        for address, _, index, gear in bindings:
            control = goal[address] * gear
            if model.actuator_ctrllimited[index]:
                clamped = np.clip(control, *model.actuator_ctrlrange[index])
                saturation += int(clamped != control)
                control = clamped
            data.ctrl[index] = control
        mj.mj_step(model, data)
        if not np.isfinite(data.qpos).all() or any(warning.number for warning in data.warning):
            raise ValueError('MuJoCo raised a numerical warning during dynamic tracking')
        for entry, (address, dof, index, gear) in enumerate(bindings):
            peak_error[entry] = max(peak_error[entry], abs(data.qpos[address] - goal[address]))
            peak_force[entry] = max(peak_force[entry], abs(data.actuator_force[index] * gear))
    return {
        'status': 'dynamically_simulated', 'steps': steps, 'control_saturation_events': saturation,
        'peak_tracking_error': dict(zip(mapping, peak_error.tolist())),
        'peak_actuator_joint_effort': dict(zip(mapping, peak_force.tolist())),
        'hardware_verified': False,
    }
