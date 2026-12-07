"""Prepare local robot assets without modifying their source packages."""
from pathlib import Path
import xml.etree.ElementTree as ET

import mujoco as mj


def collada_obj(path):
    import collada

    document = collada.Collada(str(path))
    if document.scene is None:
        raise ValueError(f'COLLADA asset has no active scene: {path}')
    scale = document.assetInfo.unitmeter or 1
    vertices, faces = [], []
    for geometry in document.scene.objects('geometry'):
        for primitive in geometry.primitives():
            if not isinstance(primitive, collada.triangleset.BoundTriangleSet):
                if not hasattr(primitive, 'triangleset'):
                    continue
                primitive = primitive.triangleset()
            offset = len(vertices) + 1
            vertices.extend(primitive.vertex * scale)
            faces.extend(primitive.vertex_index + offset)
    if not vertices or not faces:
        raise ValueError(f'COLLADA asset has no supported faces: {path}')
    return ('\n'.join(
        [f'v {x:.9g} {y:.9g} {z:.9g}' for x, y, z in vertices]
        + [f'f {a} {b} {c}' for a, b, c in faces]
    ) + '\n').encode()


def load_model(path, source, config):
    if source.tag == 'mujoco' and config.get('mesh_directory'):
        directory = Path(config['mesh_directory'])
        assets = {asset.name: asset.read_bytes() for asset in directory.iterdir() if asset.is_file()}
        return mj.MjModel.from_xml_path(str(path.resolve()), assets)
    if source.tag != 'robot':
        return mj.MjModel.from_xml_path(str(path.resolve()))
    embedded = source.find('mujoco')
    if embedded is None:
        embedded = ET.SubElement(source, 'mujoco')
    compiler = embedded.find('compiler')
    if compiler is None:
        compiler = ET.SubElement(embedded, 'compiler')
    compiler.set('discardvisual', 'false')
    compiler.set('fusestatic', 'false')
    assets, names = {}, {}
    for mesh in source.iter('mesh'):
        filename = mesh.get('filename')
        if not filename:
            raise ValueError('URDF mesh is missing its filename')
        if filename.startswith('package://'):
            package, _, relative = filename[len('package://'):].partition('/')
            if package not in config.get('package_paths', {}):
                raise ValueError(f'Configure a local package path for {package}')
            file = Path(config['package_paths'][package]) / relative
        else:
            file = path.parent / filename.removeprefix('file://')
        if not file.is_file():
            raise ValueError(f'Missing URDF visual or collision asset: {file}')
        if file not in names:
            suffix = file.suffix.lower()
            if suffix not in {'.dae', '.stl', '.obj', '.ply'}:
                raise ValueError(f'Unsupported mesh format: {file}')
            name = f'mesh_{len(names)}' + ('.obj' if suffix == '.dae' else suffix)
            assets[name] = collada_obj(file) if suffix == '.dae' else file.read_bytes()
            names[file] = name
        mesh.set('filename', names[file])
    return mj.MjModel.from_xml_string(ET.tostring(source, encoding='unicode'), assets)
