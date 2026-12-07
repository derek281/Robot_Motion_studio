from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator


def now():
    return datetime.now(timezone.utc)


class Document(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0'] = '1.0'
    id: UUID = Field(default_factory=uuid4)
    name: str = Field(min_length=1, max_length=120)
    robot_id: str
    model_version: str
    model_checksum: str = Field(pattern=r'^[0-9a-f]{64}$')
    joint_names: list[str]
    created_at: datetime = Field(default_factory=now)
    modified_at: datetime = Field(default_factory=now)
    description: str = ''

    def check_robot(self, robot):
        metadata = robot.metadata()
        if (self.robot_id, self.model_version, self.model_checksum) != (
            robot.id, metadata['version'], robot.checksum
        ) or self.joint_names != list(robot.controls):
            raise ValueError('Document belongs to a different model or joint ordering')


class Pose(Document):
    qpos: list[FiniteFloat]


class Keyframe(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: UUID = Field(default_factory=uuid4)
    time: FiniteFloat = Field(ge=0, le=300)
    qpos: list[FiniteFloat]
    velocity: list[FiniteFloat] | None = None
    acceleration: list[FiniteFloat] | None = None
    contacts: list[str] = Field(default_factory=list)


class Action(Document):
    time_unit: Literal['s'] = 's'
    joint_units: list[Literal['rad', 'm']]
    interpolation: Literal['linear', 'cubic', 'quintic', 'cubic_spline', 'b_spline'] = 'quintic'
    sample_rate: FiniteFloat = Field(default=60, gt=0, le=240)
    duration: FiniteFloat = Field(ge=0, le=300)
    keyframes: list[Keyframe] = Field(min_length=2, max_length=1000)
    validation: dict | None = None

    @model_validator(mode='after')
    def check_timing(self):
        times = [frame.time for frame in self.keyframes]
        if times != sorted(set(times)) or times[0] != 0 or self.duration != times[-1]:
            raise ValueError('Action duration and ordered keyframe timestamps are inconsistent')
        if len({frame.id for frame in self.keyframes}) != len(times):
            raise ValueError('Duplicate keyframe IDs')
        if len(self.joint_units) != len(self.joint_names):
            raise ValueError('Joint units must match joint order')
        return self

    def check_robot(self, robot):
        super().check_robot(robot)
        if self.joint_units != [joint['unit'] for joint in robot.controls.values()]:
            raise ValueError('Action joint units differ from model')


class Library:
    def __init__(self, path: Path, document):
        self.path = path
        self.document = document

    def get(self, identifier: UUID):
        return self.document.model_validate_json((self.path / f'{identifier}.json').read_text())

    def list(self):
        return [self.get(UUID(path.stem)) for path in sorted(self.path.glob('*.json'))]

    def save(self, doc):
        self.path.mkdir(parents=True, exist_ok=True)
        doc.modified_at = now()
        destination = self.path / f'{doc.id}.json'
        with tempfile.NamedTemporaryFile(mode='w', dir=self.path, delete=False) as file:
            temporary = Path(file.name)
            json.dump(doc.model_dump(mode='json'), file, indent=2, allow_nan=False)
        try:
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return doc

    def delete(self, identifier):
        (self.path / f'{identifier}.json').unlink()
