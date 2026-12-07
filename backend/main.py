"""Simulation-only API. Run on loopback or behind a trusted local proxy."""
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4
import json
import os
from xml.etree.ElementTree import ParseError

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from adapters.exports import export
from algorithms.ik import retarget, solve
from algorithms.motion import Trajectory, retime
from backend.documents import Action, Library, Pose
from simulation.analysis import track, validate
from simulation.model import Robot

ROOT = Path(__file__).resolve().parents[1]


class Update(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected: int | None = None
    positions: dict[str, FiniteFloat] = Field(default_factory=dict)
    qpos: list[FiniteFloat] | None = None


class Seek(BaseModel):
    action: Action
    time: FiniteFloat
    expected: int | None = None


class RetargetRequest(BaseModel):
    action: Action
    target_session: UUID
    body_mapping: dict[str, str]
    scale: FiniteFloat = Field(default=1, gt=0, le=10)
    tolerance: FiniteFloat = Field(default=0.025, gt=0, le=1)


def create_app(catalog=None, storage=None, serve_ui=True):
    if catalog is None:
        path = Path(os.environ.get('URMS_MODEL_CATALOG', ROOT / 'robots/local-models.json')).resolve()
        catalog = json.loads(path.read_text())
        for config in catalog.values():
            config['path'] = (path.parent / config['path']).resolve()
            if config.get('mesh_directory'):
                config['mesh_directory'] = (path.parent / config['mesh_directory']).resolve()
            config['package_paths'] = {
                name: (path.parent / directory).resolve()
                for name, directory in config.get('package_paths', {}).items()
            }
    storage = storage or ROOT / 'runtime/libraries'
    app = FastAPI(title='Universal Robot Motion Studio', version='0.1.0')
    app.add_middleware(GZipMiddleware, minimum_size=2048, compresslevel=3)
    sessions = {}
    sessions_lock = Lock()
    poses = Library(storage / 'poses', Pose)
    actions = Library(storage / 'actions', Action)

    def session(identifier):
        with sessions_lock:
            robot = sessions.get(identifier)
        if robot is None:
            raise HTTPException(404, 'Simulation session not found')
        return robot

    def trajectory(action, robot):
        action.check_robot(robot)
        return Trajectory(action.keyframes, action.interpolation, robot)

    @app.exception_handler(ValueError)
    def invalid_value(_, error):
        return JSONResponse({'detail': str(error)}, status_code=422)

    @app.exception_handler(FileNotFoundError)
    def missing_file(_, error):
        return JSONResponse({'detail': 'Local file or document not found'}, status_code=404)

    @app.get('/api/health')
    def health():
        return {'status': 'ready', 'mode': 'simulation'}

    @app.get('/api/models')
    def models():
        return [
            {'id': identifier, 'name': config.get('name', identifier),
             'version': config.get('version', 'local'), 'available': Path(config['path']).is_file()}
            for identifier, config in catalog.items()
        ]

    @app.post('/api/sessions/{model_id}')
    def open_session(model_id: str):
        if model_id not in catalog:
            raise HTTPException(404, 'Model is not registered in the local catalog')
        config = catalog[model_id]
        try:
            robot = Robot(Path(config['path']), model_id, config)
        except (OSError, RuntimeError, ValueError, ParseError) as error:
            raise HTTPException(422, str(error)) from error
        identifier = uuid4()
        with sessions_lock:
            if len(sessions) >= 16:
                raise HTTPException(409, 'Close an existing simulation session before opening another')
            sessions[identifier] = robot
        return {'session': identifier, 'model': robot.metadata(), 'state': robot.snapshot()}

    @app.delete('/api/session/{identifier}')
    def close_session(identifier: UUID):
        with sessions_lock:
            if sessions.pop(identifier, None) is None:
                raise HTTPException(404, 'Simulation session not found')
        return {'closed': True}

    @app.get('/api/session/{identifier}/scene')
    def scene(identifier: UUID):
        return session(identifier).scene()

    @app.get('/api/session/{identifier}/state')
    def state(identifier: UUID):
        return session(identifier).snapshot()

    @app.patch('/api/session/{identifier}/state')
    def update(identifier: UUID, command: Update):
        return session(identifier).apply(command.positions, qpos=command.qpos, expected=command.expected)

    @app.post('/api/session/{identifier}/reset')
    def reset(identifier: UUID):
        robot = session(identifier)
        return robot.apply(qpos=robot.reset_qpos)

    @app.post('/api/session/{identifier}/ik')
    def edit_ik(identifier: UUID, targets: dict[str, list[FiniteFloat]]):
        robot = session(identifier)
        previous = robot.snapshot()
        configuration, error = solve(robot, previous['qpos'], targets)
        return {'error_m': error, 'state': robot.apply(qpos=configuration, expected=previous['revision'])}

    @app.post('/api/session/{identifier}/mirror')
    def mirror(identifier: UUID):
        robot = session(identifier)
        pairs = robot.config.get('mirror', {})
        if not pairs:
            raise ValueError('Configure model-specific joint reflection rules first')
        previous = robot.snapshot()
        updates = {
            name: previous['positions'][rule['joint']] * rule.get('sign', 1) + rule.get('offset', 0)
            for name, rule in pairs.items()
        }
        return robot.apply(updates, expected=previous['revision'])

    @app.websocket('/api/session/{identifier}/ws')
    async def stream(socket: WebSocket, identifier: UUID):
        # This local editor deliberately rejects cross-origin browser connections.
        origin = socket.headers.get('origin')
        host = socket.headers.get('host')
        if origin and origin not in {f'http://{host}', f'https://{host}'}:
            await socket.close(code=1008)
            return
        try:
            robot = session(identifier)
        except HTTPException:
            await socket.close(code=1008)
            return
        await socket.accept()
        try:
            from starlette.concurrency import run_in_threadpool
            await socket.send_json(robot.snapshot())
            while True:
                request = await socket.receive_json()
                try:
                    command = Update.model_validate(request)
                    result = await run_in_threadpool(
                        robot.apply, command.positions, qpos=command.qpos, expected=command.expected
                    )
                    await socket.send_json(result)
                except (ValueError, TypeError) as error:
                    await socket.send_json({'error': str(error), **robot.snapshot()})
        except WebSocketDisconnect:
            pass

    @app.get('/api/poses')
    def list_poses():
        return poses.list()

    @app.put('/api/session/{identifier}/poses')
    def save_pose(identifier: UUID, pose: Pose):
        robot = session(identifier)
        pose.check_robot(robot)
        pose.qpos = robot.validated_qpos(pose.qpos).tolist()
        return poses.save(pose)

    @app.delete('/api/poses/{identifier}')
    def delete_pose(identifier: UUID):
        poses.delete(identifier)
        return {'deleted': True}

    @app.get('/api/actions')
    def list_actions():
        return actions.list()

    @app.put('/api/session/{identifier}/actions')
    def save_action(identifier: UUID, action: Action):
        robot = session(identifier)
        curve = trajectory(action, robot)
        action.validation = validate(robot, curve, action.sample_rate)
        return actions.save(action)

    @app.delete('/api/actions/{identifier}')
    def delete_action(identifier: UUID):
        actions.delete(identifier)
        return {'deleted': True}

    @app.post('/api/session/{identifier}/seek')
    def seek(identifier: UUID, request: Seek):
        robot = session(identifier)
        curve = trajectory(request.action, robot)
        return robot.apply(qpos=curve.sample(request.time), expected=request.expected)

    @app.post('/api/session/{identifier}/analyze')
    def analyze(identifier: UUID, action: Action):
        robot = session(identifier)
        curve = trajectory(action, robot)
        report = validate(robot, curve, action.sample_rate)
        times, qpos, derivatives = curve.samples(min(60, action.sample_rate))
        addresses = [joint['qpos'] for joint in robot.controls.values()]
        for position in qpos:
            robot._apply_dependencies(position)
        stride = max(1, len(times) // 1000)
        return {'report': report, 'time': times[::stride].tolist(), 'names': list(robot.controls),
                'position': qpos[::stride, addresses].tolist(),
                'derivatives': [values[::stride, addresses].tolist() for values in derivatives]}

    @app.post('/api/session/{identifier}/retime')
    def retime_action(identifier: UUID, action: Action):
        robot = session(identifier)
        result, scale = retime(action, trajectory(action, robot), robot)
        result.validation = validate(robot, trajectory(result, robot), result.sample_rate)
        return {'action': result, 'scale': scale}

    @app.post('/api/session/{identifier}/simulate')
    def simulate(identifier: UUID, action: Action):
        robot = session(identifier)
        return track(robot, trajectory(action, robot))

    @app.post('/api/session/{identifier}/export/{format}')
    def export_action(identifier: UUID, format: Literal['json', 'csv', 'mujoco', 'ros2'], action: Action):
        robot = session(identifier)
        curve = trajectory(action, robot)
        if format == 'json':
            action.validation = validate(robot, curve, action.sample_rate)
            return action
        result = export(action, curve, robot, format)
        return PlainTextResponse(result, media_type='text/csv') if format == 'csv' else result

    @app.post('/api/session/{identifier}/retarget')
    def transfer(identifier: UUID, request: RetargetRequest):
        source, target = session(identifier), session(request.target_session)
        trajectory(request.action, source)
        frames = retarget(source, target, request.action, request.body_mapping, request.scale, request.tolerance)
        action = Action(
            name=f'{request.action.name} · {target.id}', robot_id=target.id,
            model_version=target.metadata()['version'], model_checksum=target.checksum,
            joint_names=list(target.controls), joint_units=[j['unit'] for j in target.controls.values()],
            keyframes=frames, duration=request.action.duration,
            interpolation=request.action.interpolation, sample_rate=request.action.sample_rate,
        )
        action.validation = validate(target, trajectory(action, target), action.sample_rate)
        return action

    if serve_ui and (ROOT / 'frontend/dist/index.html').is_file():
        app.mount('/', StaticFiles(directory=ROOT / 'frontend/dist', html=True), name='frontend')
    return app


app = create_app()
