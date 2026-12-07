"""Timed keyframes and analytic derivatives in generalized position coordinates."""
import numpy as np
from scipy.interpolate import CubicHermiteSpline, CubicSpline, PPoly, make_interp_spline


class Trajectory:
    def __init__(self, frames, method, robot):
        self.times = np.array([frame.time for frame in frames])
        values = np.array([frame.qpos for frame in frames], dtype=float)
        if len(frames) < 2 or self.times[0] != 0 or np.any(np.diff(self.times) <= 0):
            raise ValueError('Use at least two frames with unique ascending times starting at zero')
        if values.shape != (len(frames), robot.model.nq) or not np.isfinite(values).all():
            raise ValueError('Invalid keyframe qpos dimensions or values')
        self.quaternions = []
        for joint in robot.joints:
            if joint['kind'] in {'ball', 'free'}:
                offset = joint['qpos'] + (3 if joint['kind'] == 'free' else 0)
                part = slice(offset, offset + 4)
                self.quaternions.append(part)
                norm = np.linalg.norm(values[:, part], axis=1)
                if np.any(np.abs(norm - 1) > 1e-4):
                    raise ValueError('Keyframes require unit quaternions')
                for index in range(1, len(values)):
                    if values[index - 1, part] @ values[index, part] < 0:
                        values[index, part] *= -1
        spans = np.diff(self.times)[:, None]
        delta = np.diff(values, axis=0)
        velocities = self._derivatives(frames, 'velocity', values.shape)
        accelerations = self._derivatives(frames, 'acceleration', values.shape)
        if method == 'linear':
            self.curve = PPoly(np.stack((delta / spans, values[:-1])), self.times)
        elif method == 'cubic':
            self.curve = CubicHermiteSpline(self.times, values, velocities)
        elif method == 'quintic':
            start, end = velocities[:-1] * spans, velocities[1:] * spans
            acc_start, acc_end = accelerations[:-1] * spans**2, accelerations[1:] * spans**2
            residual = delta - start - acc_start / 2
            velocity = end - start - acc_start
            acceleration = acc_end - acc_start
            self.curve = PPoly(np.stack((
                (6*residual - 3*velocity + acceleration/2) / spans**5,
                (-15*residual + 7*velocity - acceleration) / spans**4,
                (10*residual - 4*velocity + acceleration/2) / spans**3,
                accelerations[:-1] / 2, velocities[:-1], values[:-1],
            )), self.times)
        elif method == 'cubic_spline':
            self.curve = CubicSpline(self.times, values, bc_type='natural')
        elif method == 'b_spline':
            self.curve = make_interp_spline(self.times, values, k=3 if len(frames) >= 4 else 1)
        else:
            raise ValueError(f'Unknown interpolation method: {method}')
        self.method = method

    @staticmethod
    def _derivatives(frames, field, shape):
        values = np.array([
            getattr(frame, field) if getattr(frame, field) is not None else [0.0] * shape[1]
            for frame in frames
        ])
        if values.shape != shape or not np.isfinite(values).all():
            raise ValueError(f'Invalid keyframe {field} dimensions or values')
        return values

    @property
    def duration(self):
        return float(self.times[-1])

    def sample(self, time):
        qpos = self.curve(np.clip(time, 0, self.duration))
        for part in self.quaternions:
            norm = np.linalg.norm(qpos[..., part], axis=-1, keepdims=True)
            if np.any(norm < 1e-8):
                raise ValueError('Interpolation crossed a singular quaternion')
            qpos[..., part] /= norm
        return qpos

    def samples(self, rate):
        count = int(np.floor(self.duration * rate)) + 1
        if count > 20000:
            raise ValueError('Sample request exceeds 20,000 regular points')
        times = np.unique(np.r_[np.arange(count) / rate, self.times])
        derivatives = [self.curve(times, order) for order in range(1, 4)]
        for part in self.quaternions:
            for derivative in derivatives:
                derivative[:, part] = np.nan
        return times, self.sample(times), derivatives

    def extrema(self, address, derivative=0):
        if isinstance(self.curve, PPoly):
            curve = PPoly(self.curve.c[:, :, address], self.curve.x)
        else:
            curve = PPoly.from_spline((self.curve.t, self.curve.c[:, address], self.curve.k))
        curve = curve.derivative(derivative)
        roots = curve.derivative().roots(extrapolate=False)
        left_limits = np.nextafter(curve.x[1:], -np.inf)
        points = np.unique(np.r_[curve.x, left_limits, roots[np.isfinite(roots)]])
        values = curve(points[(points >= 0) & (points <= self.duration)])
        return float(values.min()), float(values.max())

    def discontinuities(self, addresses):
        discontinuities = []
        for time in self.times[1:-1]:
            for order in (1, 2):
                left = self.curve(np.nextafter(time, -np.inf), order)[addresses]
                right = self.curve(time, order)[addresses]
                if not np.allclose(left, right, atol=1e-7, rtol=1e-7):
                    discontinuities.append({'time': float(time), 'derivative_order': order})
        return discontinuities


def retime(action, curve, robot):
    """Uniformly stretch time to satisfy configured scalar derivative limits."""
    addresses = [joint['qpos'] for joint in robot.controls.values()]
    if curve.discontinuities(addresses):
        raise ValueError('Select a continuous interpolation before applying derivative limits')
    limits = robot.config.get('motion_limits', {})
    stretch = 1.0
    assessed = 0
    for name, joint in robot.controls.items():
        for order, quantity in enumerate(('velocity', 'acceleration', 'jerk'), 1):
            bound = limits.get(name, {}).get(quantity)
            if bound is None:
                continue
            if not np.isfinite(bound) or bound <= 0:
                raise ValueError(f'Invalid {quantity} limit for {name}')
            assessed += 1
            lo, hi = curve.extrema(joint['qpos'], order)
            stretch = max(stretch, (max(abs(lo), abs(hi)) / bound)**(1/order))
    if not assessed:
        raise ValueError('Configure derivative limits in the robot package before retiming')
    result = action.model_copy(deep=True)
    if stretch > 1:
        stretch *= 1 + 1e-9
    if action.duration * stretch > 300:
        raise ValueError('Retimed action would exceed 300 seconds')
    result.duration *= stretch
    for frame in result.keyframes:
        frame.time *= stretch
        if frame.velocity is not None:
            frame.velocity = [value / stretch for value in frame.velocity]
        if frame.acceleration is not None:
            frame.acceleration = [value / stretch**2 for value in frame.acceleration]
    return result, stretch
