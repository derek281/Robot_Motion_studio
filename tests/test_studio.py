import asyncio
from base64 import b64decode
import json
import math
from pathlib import Path
from uuid import uuid4

import jsonschema
import numpy as np
import pytest
import httpx

from algorithms.ik import solve
from algorithms.motion import Trajectory
from backend.documents import Action, Keyframe
from backend.main import ROOT, create_app
from simulation.analysis import track, validate
from simulation.model import Robot


MODEL = '''<mujoco model="fixture">
  <option timestep="0.002"/>
  <worldbody>
    <geom name="ground" type="plane" size="2 2 .1"/>
    <body name="arm" pos="0 0 .3">
      <joint name="rotate" axis="0 0 1" range="-90 90"/>
      <geom name="arm_geom" type="capsule" size=".04" fromto="0 0 0 .3 0 0"/>
      <body name="tip" pos=".3 0 0"><geom type="sphere" size=".025"/></body>
    </body>
    <body name="block" pos="0 .5 .2">
      <joint name="slide" type="slide" axis="0 0 1" range="-.4 .5"/>
      <geom name="block_geom" type="box" size=".06 .06 .06"/>
    </body>
  </worldbody>
  <actuator><position name="rotate_servo" joint="rotate" kp="40" kv="2"/></actuator>
</mujoco>'''


@pytest.fixture
def model_path(tmp_path):
    path = tmp_path / 'fixture.xml'
    path.write_text(MODEL)
    return path


@pytest.fixture
def robot(model_path):
    return Robot(model_path, 'fixture', {'position_actuators': {'rotate': 'rotate_servo'}})


def action_for(robot, method='quintic'):
    return Action(
        name='Move', robot_id=robot.id, model_version=robot.metadata()['version'],
        model_checksum=robot.checksum, joint_names=list(robot.controls), joint_units=['rad', 'm'],
        duration=1, interpolation=method,
        keyframes=[Keyframe(time=0, qpos=[0, 0]), Keyframe(time=1, qpos=[1, 0])],
    )


def test_transaction_and_joint_limit(robot):
    before = robot.snapshot()
    assert robot.controls['slide']['unit'] == 'm'
    with pytest.raises(ValueError, match='position limit'):
        robot.apply({'rotate': 0.2, 'slide': 9})
    assert robot.snapshot() == before
    moved = robot.apply({'rotate': 0.2}, expected=0)
    assert moved['transforms'] != before['transforms']
    with pytest.raises(ValueError, match='Stale'):
        robot.apply({'slide': 0.1}, expected=0)


@pytest.mark.parametrize('method', ['linear', 'cubic', 'quintic', 'cubic_spline', 'b_spline'])
def test_interpolation_derivatives(robot, method):
    curve = Trajectory(action_for(robot, method).keyframes, method, robot)
    np.testing.assert_allclose(curve.sample(0.5), [0.5, 0], atol=1e-10)
    np.testing.assert_allclose(curve.sample(1), [1, 0], atol=1e-10)
    epsilon = 1e-5
    numeric = (curve.sample(0.4+epsilon)-curve.sample(0.4-epsilon))/(2*epsilon)
    np.testing.assert_allclose(curve.curve(0.4, 1), numeric, atol=1e-8)


def test_quintic_boundary_constraints(robot):
    frames = [Keyframe(time=0, qpos=[0, 0], velocity=[0.1, 0], acceleration=[0.2, 0]),
              Keyframe(time=2, qpos=[1, 0], velocity=[0.3, 0], acceleration=[0.4, 0])]
    curve = Trajectory(frames, 'quintic', robot)
    for order, name in enumerate(('qpos', 'velocity', 'acceleration')):
        for frame in frames:
            np.testing.assert_allclose(curve.curve(frame.time, order), getattr(frame, name), atol=1e-12)


def test_collision_and_dynamic_tracking(robot):
    action = action_for(robot)
    action.keyframes[1].qpos[1] = -0.3
    curve = Trajectory(action.keyframes, action.interpolation, robot)
    report = validate(robot, curve, 60)
    assert report['penetrations']
    assert report['status'] == 'constraint_violations'
    dynamic = track(robot, curve)
    assert dynamic['steps'] == 500
    assert dynamic['peak_tracking_error']['rotate'] < 0.2
    assert dynamic['hardware_verified'] is False
    assert robot.data.time == 0


def test_ik_respects_model_coordinates(robot):
    qpos, error = solve(robot, [0, 0], {'tip':[0.3*math.cos(0.5), 0.3*math.sin(0.5), 0.3]})
    assert error < 1e-5
    assert qpos[0] == pytest.approx(0.5, abs=1e-4)


@pytest.fixture
def anyio_backend():
    return 'asyncio'


@pytest.mark.anyio
async def test_rest_websocket_pose_action_and_export(model_path, robot, tmp_path, anyio_backend):
    app = create_app({'fixture':{'path':model_path}}, tmp_path / 'docs', False)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        assert (await client.get('/api/health')).json()['mode'] == 'simulation'
        response = await client.post('/api/sessions/fixture')
        assert response.status_code == 200, response.text
        session = response.json()['session']
        path = '/api/session/' + session
        incoming, outgoing = asyncio.Queue(), asyncio.Queue()
        scope = {'type':'websocket', 'path':path+'/ws', 'root_path':'', 'scheme':'ws',
                 'query_string':b'', 'headers':[(b'host', b'test')], 'subprotocols':[]}
        await incoming.put({'type':'websocket.connect'})
        task = asyncio.create_task(app(scope, incoming.get, outgoing.put))
        try:
            assert (await asyncio.wait_for(outgoing.get(), 5))['type'] == 'websocket.accept'
            async def receive():
                return json.loads((await asyncio.wait_for(outgoing.get(), 5))['text'])
            assert (await receive())['revision'] == 0
            for value in (0.5, 0.4):
                await incoming.put({'type':'websocket.receive','text':json.dumps({
                    'positions':{'rotate':value},'expected':0,
                })})
                snapshot = await receive()
            assert snapshot['positions']['rotate'] == 0.5
            assert 'Stale' in snapshot['error']
        finally:
            await incoming.put({'type':'websocket.disconnect','code':1000})
            await asyncio.wait_for(task, 5)
        doc = action_for(robot).model_dump(mode='json')
        schema = json.loads((ROOT / 'schemas/action.schema.json').read_text())
        jsonschema.validate(doc, schema)
        pose = {key: doc[key] for key in ('robot_id','model_version','model_checksum','joint_names')}
        pose.update(name='Stored', qpos=[0.5,0], id=str(uuid4()))
        assert (await client.put(path+'/poses', json=pose)).status_code == 200
        assert (await client.get('/api/poses')).json()[0]['qpos'] == [0.5,0]
        assert (await client.delete('/api/poses/'+pose['id'])).status_code == 200
        assert (await client.put(path+'/poses', json={**pose,'model_checksum':'0'*64})).status_code == 422
        assert (await client.put(path+'/actions', json=doc)).status_code == 200
        assert (await client.post(path+'/seek', json={'action':doc,'time':0.5})).json()['positions']['rotate'] == pytest.approx(0.5)
        assert (await client.post(path+'/export/ros2', json=doc)).json()['points'][-1]['time_from_start'] == {'sec':1,'nanosec':0}
        assert (await client.post(path+'/export/csv', json=doc)).text.startswith('time_s,rotate,slide')
        assert (await client.post(path+'/analyze', json=doc)).json()['report']['hardware_verified'] is False
        target = (await client.post('/api/sessions/fixture')).json()['session']
        transferred = await client.post(path+'/retarget', json={
            'action':doc, 'target_session':target, 'body_mapping':{'tip':'tip'},
        })
        assert transferred.status_code == 200, transferred.text
        assert transferred.json()['keyframes'][-1]['qpos'][0] == pytest.approx(1)
        assert (await client.delete(path)).status_code == 200


def test_mimic_and_fixed_urdf(tmp_path):
    path = tmp_path / 'fixture.urdf'
    path.write_text('''<robot name="arm">
      <link name="base"/><link name="tip"><collision><geometry><sphere radius=".05"/></geometry></collision>
      <inertial><mass value="1"/><inertia ixx=".1" iyy=".1" izz=".1" ixy="0" ixz="0" iyz="0"/></inertial></link>
      <link name="mirror"><collision><geometry><sphere radius=".03"/></geometry></collision>
      <inertial><mass value="1"/><inertia ixx=".1" iyy=".1" izz=".1" ixy="0" ixz="0" iyz="0"/></inertial></link>
      <link name="fixed_tip"/>
      <joint name="main" type="continuous"><parent link="base"/><child link="tip"/><axis xyz="0 0 1"/></joint>
      <joint name="follow" type="continuous"><parent link="tip"/><child link="mirror"/><axis xyz="0 0 1"/><mimic joint="main" multiplier="-1"/></joint>
      <joint name="fixed" type="fixed"><parent link="mirror"/><child link="fixed_tip"/></joint>
    </robot>''')
    robot = Robot(path, 'urdf', {})
    assert list(robot.controls) == ['main']
    assert robot.controls['main']['type'] == 'continuous'
    assert robot.apply({'main':0.3})['qpos'] == [0.3,-0.3]
    assert 'fixed_tip' in [body['name'] for body in robot.metadata()['links']]


def test_free_qpos_addresses_and_hemisphere(tmp_path):
    path = tmp_path / 'free.xml'
    path.write_text('''<mujoco><worldbody><body><freejoint name="root"/>
      <geom size=".1"/><body><joint name="wheel"/><geom size=".1"/></body>
    </body></worldbody></mujoco>''')
    robot = Robot(path, 'free', {})
    assert robot.controls['wheel']['qpos'] == 7
    qpos = robot.apply({'wheel': 0.25})['qpos']
    opposite = qpos.copy()
    opposite[3:7] = [-entry for entry in opposite[3:7]]
    curve = Trajectory([Keyframe(time=0,qpos=qpos),Keyframe(time=1,qpos=opposite)], 'linear', robot)
    assert curve.sample(0.5).tolist() == qpos


@pytest.mark.parametrize('name', ['asimov_v1','booster_t2','unitree_r1','unitree_g1','unitree_go1'])
def test_local_commercial_model(name):
    catalog = ROOT / 'robots/local-models.json'
    config = json.loads(catalog.read_text())[name]
    path = (catalog.parent / config['path']).resolve()
    if not path.exists():
        pytest.skip(f'Local model source unavailable: {path}')
    robot = Robot(path, name, config)
    assert robot.model.nmesh > 0
    assert robot.controls
    geometry = robot.scene()
    assert len(geometry['geoms']) == len(robot.snapshot()['transforms'])
    first_mesh = geometry['meshes'][0]
    np.testing.assert_array_equal(
        np.frombuffer(b64decode(first_mesh['vertices_f32']), dtype='<f4'),
        robot.model.mesh_vert[:robot.model.mesh_vertnum[0]].ravel(),
    )
    values = robot.snapshot()['positions']
    assert robot.apply(values)['positions'] == values


def test_retime_respects_configured_motion_limits(robot):
    from algorithms.motion import retime

    robot.config['motion_limits'] = {'rotate': {'velocity': 0.5}}
    action = action_for(robot)
    curve = Trajectory(action.keyframes, action.interpolation, robot)
    adjusted, scale = retime(action, curve, robot)
    assert scale > 3
    slowed = Trajectory(adjusted.keyframes, adjusted.interpolation, robot)
    assert slowed.extrema(0, 1)[1] <= 0.5
    assert adjusted.duration == adjusted.keyframes[-1].time
