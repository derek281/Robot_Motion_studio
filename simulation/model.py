"""MuJoCo-backed model discovery, session state and browser scene data."""
from base64 import b64encode
from pathlib import Path
import hashlib
import tempfile
from threading import RLock
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np

from simulation.assets import load_model


def object_name(model, kind, index, prefix):
    return mj.mj_id2name(model, kind, index) or f'{prefix}:{index}'


class Robot:
    def __init__(self, path: Path, robot_id: str, config: dict):
        if path.suffix.lower() not in {'.xml', '.mjcf', '.urdf'}:
            raise ValueError('Expected MJCF/XML or URDF')
        with path.open('rb') as stream:
            _, root = next(ET.iterparse(stream, events=('start',)))
        source = ET.parse(path).getroot() if root.tag == 'robot' else root
        model = self.model = load_model(path, source, config)
        self.data = mj.MjData(model)
        self.lock = RLock()
        self.revision = 0
        self.id = robot_id
        self.config = config
        with tempfile.TemporaryDirectory() as directory:
            compiled = Path(directory) / 'model.mjb'
            mj.mj_saveModel(model, str(compiled), None)
            self.checksum = hashlib.sha256(path.read_bytes() + compiled.read_bytes()).hexdigest()

        urdf_joints = {joint.get('name'): joint for joint in source.findall('joint')}
        coupled = {
            int(model.eq_obj1id[index])
            for index in range(model.neq)
            if model.eq_type[index] == mj.mjtEq.mjEQ_JOINT and model.eq_active0[index]
        }
        transmissions = {int(mj.mjtTrn.mjTRN_JOINT), int(mj.mjtTrn.mjTRN_JOINTINPARENT)}
        driven = {
            int(model.actuator_trnid[index, 0])
            for index in range(model.nu)
            if int(model.actuator_trntype[index]) in transmissions
        }
        self.joints = []
        for index in range(model.njnt):
            name = object_name(model, mj.mjtObj.mjOBJ_JOINT, index, 'joint')
            kind = mj.mjtJoint(int(model.jnt_type[index])).name.removeprefix('mjJNT_').lower()
            urdf = urdf_joints.get(name)
            mimic = urdf.find('mimic') if urdf is not None else None
            if urdf is not None and urdf.get('type') == 'continuous':
                kind = 'continuous'
            address = int(model.jnt_qposadr[index])
            editable = (
                kind in {'hinge', 'slide', 'continuous'} and index not in coupled
                and mimic is None and name not in config.get('passive', [])
                and (not config.get('editable') or name in config['editable'])
            )
            authored = float(model.qpos0[address])
            bounds = model.jnt_range[index].tolist() if model.jnt_limited[index] else None
            default = float(np.clip(authored, *bounds)) if bounds and editable else authored
            self.joints.append({
                'name': name, 'kind': kind, 'type': (
                    'revolute' if kind == 'hinge' else 'prismatic' if kind == 'slide' else kind
                ), 'axis': model.jnt_axis[index].tolist(), 'body': int(model.jnt_bodyid[index]),
                'id': index, 'qpos': address, 'dof': int(model.jnt_dofadr[index]),
                'range': bounds,
                'editable': editable, 'coupled': index in coupled, 'actuated': index in driven,
                'mimic': dict(mimic.attrib) if mimic is not None else None,
                'unit': 'm' if kind == 'slide' else 'rad',
                'group': config.get('groups', {}).get(name, 'Joints'),
                'default': default, 'authored_default': authored,
            })
        self.source_joints = [
            {'name': name, 'type': joint.get('type'),
             'parent': joint.find('parent').get('link') if joint.find('parent') is not None else None,
             'child': joint.find('child').get('link') if joint.find('child') is not None else None}
            for name, joint in urdf_joints.items()
        ]
        self.controls = {joint['name']: joint for joint in self.joints if joint['editable']}
        self.dependencies = {joint['name']: joint for joint in self.joints}
        joint_ids = {joint['id']: joint for joint in self.joints}
        for index in range(model.neq):
            if model.eq_type[index] == mj.mjtEq.mjEQ_JOINT and model.eq_active0[index]:
                joint = joint_ids[int(model.eq_obj1id[index])]
                other = joint_ids.get(int(model.eq_obj2id[index]))
                joint['equality'] = {
                    'source': other['name'] if other else None,
                    'coefficients': model.eq_data[index, :5].tolist(),
                }
        for joint in self.controls.values():
            self.data.qpos[joint['qpos']] = joint['default']
        self._apply_dependencies(self.data.qpos)
        self.reset_qpos = self.data.qpos.copy()
        mj.mj_forward(model, self.data)

    def _apply_dependencies(self, values):
        pending = {joint['name'] for joint in self.joints if joint.get('equality') or joint['mimic']}
        while pending:
            remaining = pending.copy()
            for name in pending:
                joint = self.dependencies[name]
                mimic, equality = joint['mimic'], joint.get('equality')
                source = mimic.get('joint') if mimic else equality['source']
                if source in pending:
                    continue
                if source is not None and source not in self.dependencies:
                    raise ValueError(f'Unresolved joint dependency: {source}')
                address = joint['qpos']
                source_address = self.dependencies[source]['qpos'] if source else None
                position = float(values[source_address]) if source_address is not None else 0.0
                if mimic:
                    values[address] = position * float(mimic.get('multiplier', 1)) + float(mimic.get('offset', 0))
                else:
                    if source_address is not None:
                        position -= self.model.qpos0[source_address]
                    values[address] = self.model.qpos0[address] + np.polynomial.polynomial.polyval(
                        position, equality['coefficients']
                    )
                remaining.remove(name)
            if remaining == pending:
                raise ValueError('Cyclic joint dependencies are unsupported')
            pending = remaining

    def metadata(self):
        model = self.model
        return {
            'id': self.id, 'name': self.config.get('name', self.id),
            'version': self.config.get('version', 'local'), 'checksum': self.checksum,
            'joints': self.joints, 'source_joints': self.source_joints, 'nq': model.nq,
            'links': [
                {'name': object_name(model, mj.mjtObj.mjOBJ_BODY, index, 'body'),
                 'parent': int(model.body_parentid[index]), 'mass': float(model.body_mass[index]),
                 'inertia': model.body_inertia[index].tolist(),
                 'inertia_quaternion': model.body_iquat[index].tolist()}
                for index in range(model.nbody)
            ],
            'actuators': [
                {'name': object_name(model, mj.mjtObj.mjOBJ_ACTUATOR, index, 'actuator'),
                 'transmission': int(model.actuator_trntype[index]),
                 'targets': model.actuator_trnid[index].tolist(),
                 'gear': model.actuator_gear[index].tolist()}
                for index in range(model.nu)
            ],
        }

    def scene(self):
        model = self.model
        meshes = []
        for index in range(model.nmesh):
            vertex = model.mesh_vertadr[index]
            face = model.mesh_faceadr[index]
            meshes.append({
                'vertices_f32': b64encode(model.mesh_vert[vertex:vertex + model.mesh_vertnum[index]].astype('<f4').tobytes()).decode('ascii'),
                'indices_u32': b64encode(model.mesh_face[face:face + model.mesh_facenum[index]].astype('<u4').tobytes()).decode('ascii'),
            })
        return {
            'meshes': meshes,
            'geoms': [
                {'id': i, 'type': mj.mjtGeom(int(model.geom_type[i])).name.removeprefix('mjGEOM_').lower(),
                 'size': model.geom_size[i].tolist(), 'rgba': model.geom_rgba[i].tolist(),
                 'mesh': int(model.geom_dataid[i]), 'body': int(model.geom_bodyid[i]),
                 'group': int(model.geom_group[i])}
                for i in range(model.ngeom)
            ],
        }

    def snapshot(self):
        with self.lock:
            data = self.data
            return {
                'revision': self.revision, 'qpos': data.qpos.tolist(),
                'positions': {name: float(data.qpos[joint['qpos']]) for name, joint in self.controls.items()},
                'transforms': np.hstack((data.geom_xpos, data.geom_xmat)).tolist(),
                'com': data.subtree_com[0].tolist(),
                'contacts': [
                    {'geoms': [int(c.geom1), int(c.geom2)], 'position': c.pos.tolist(), 'distance': float(c.dist)}
                    for c in data.contact
                ],
            }

    def validated_qpos(self, qpos, updates=None):
        candidate = np.array(qpos, dtype=float)
        if candidate.shape != (self.model.nq,) or not np.isfinite(candidate).all():
            raise ValueError('Invalid qpos vector')
        for name, value in (updates or {}).items():
            if name not in self.controls or not np.isfinite(value):
                raise ValueError(f'Invalid independent coordinate: {name}')
            candidate[self.controls[name]['qpos']] = value
        self._apply_dependencies(candidate)
        for joint in self.joints:
            address = joint['qpos']
            bounds = joint['range']
            if bounds and joint['kind'] in {'hinge', 'slide', 'continuous'}:
                if not bounds[0] - 1e-9 <= candidate[address] <= bounds[1] + 1e-9:
                    raise ValueError(f'{joint["name"]} exceeds its model position limit')
            if joint['kind'] in {'free', 'ball'}:
                start = address + (3 if joint['kind'] == 'free' else 0)
                norm = np.linalg.norm(candidate[start:start + 4])
                if abs(norm - 1) > 1e-4:
                    raise ValueError(f'{joint["name"]} requires a unit quaternion')
        if not np.isfinite(candidate).all():
            raise ValueError('Joint dependency produced a non-finite coordinate')
        return candidate

    def apply(self, updates=None, *, qpos=None, expected=None):
        with self.lock:
            if expected is not None and expected != self.revision:
                raise ValueError(f'Stale revision. Current revision is {self.revision}')
            candidate = self.validated_qpos(self.data.qpos if qpos is None else qpos, updates)
            self.data.qpos[:] = candidate
            self.data.qvel[:] = 0
            mj.mj_forward(self.model, self.data)
            self.revision += 1
            return self.snapshot()
