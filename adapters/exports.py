import csv
import io


def export(action, trajectory, robot, format):
    times, qpos, derivatives = trajectory.samples(action.sample_rate)
    for row in qpos:
        robot._apply_dependencies(row)
    joints = list(robot.controls.values())
    addresses = [joint['qpos'] for joint in joints]
    def stamp(time):
        nanoseconds = round(float(time) * 1_000_000_000)
        return {'sec': nanoseconds // 1_000_000_000, 'nanosec': nanoseconds % 1_000_000_000}

    if format == 'csv':
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(['time_s', *action.joint_names])
        writer.writerows([[time, *row[addresses]] for time, row in zip(times, qpos)])
        return buffer.getvalue()
    if format == 'mujoco':
        return {'time_s': times.tolist(), 'qpos': qpos.tolist(), 'model_checksum': robot.checksum}
    if format == 'ros2':
        duration_stamps = [stamp(time) for time in times]
        if len({(time['sec'], time['nanosec']) for time in duration_stamps}) != len(times):
            raise ValueError('Trajectory sample timestamps collide at ROS nanosecond resolution')
        return {
            'joint_names': action.joint_names,
            'points': [
                {'time_from_start': time, 'positions': row[addresses].tolist(),
                 'velocities': derivatives[0][index, addresses].tolist(),
                 'accelerations': derivatives[1][index, addresses].tolist()}
                for index, (time, row) in enumerate(zip(duration_stamps, qpos))
            ],
        }
    raise ValueError('Unknown export format')
