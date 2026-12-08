import React, { useEffect, useRef, useState } from 'react';
import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const up = new T.Vector3(0, 0, 1);

function decode(encoded) {
  const value = atob(encoded);
  const bytes = new Uint8Array(value.length);
  for (let index = 0; index < value.length; index++) bytes[index] = value.charCodeAt(index);
  return bytes.buffer;
}

function geometry(spec, meshes) {
  const [x, y, z] = spec.size;
  if (spec.type === 'mesh') {
    const mesh = meshes[spec.mesh];
    if (!mesh) return null;
    const buffer = new T.BufferGeometry();
    buffer.setAttribute('position', new T.BufferAttribute(new Float32Array(decode(mesh.vertices_f32)), 3));
    buffer.setIndex(new T.BufferAttribute(new Uint32Array(decode(mesh.indices_u32)), 1));
    buffer.computeVertexNormals();
    return buffer;
  }
  if (spec.type === 'box') return new T.BoxGeometry(2*x, 2*y, 2*z);
  if (spec.type === 'sphere') return new T.SphereGeometry(x, 24, 16);
  if (spec.type === 'ellipsoid') return new T.SphereGeometry(1, 24, 16).scale(x, y, z);
  if (spec.type === 'capsule') return new T.CapsuleGeometry(x, 2*y, 8, 20).rotateX(Math.PI/2);
  if (spec.type === 'cylinder') return new T.CylinderGeometry(x, x, 2*y, 24).rotateX(Math.PI/2);
  if (spec.type === 'plane') return new T.PlaneGeometry(2*(x || 5), 2*(y || 5));
  return null;
}

export function Viewport({ scene, state, selected, onSelect, model, t }) {
  const host = useRef<HTMLDivElement>(null);
  const runtime = useRef(null);
  const current = useRef({ state, selected, onSelect });
  const [view, setView] = useState('Perspective');
  const [overlays, setOverlays] = useState({ grid: true, contacts: false, com: false, collision: false });
  const [error, setError] = useState('');
  current.current = { state, selected, onSelect };

  useEffect(() => {
    if (!scene || !host.current) return;
    const element = host.current;
    let renderer;
    try {
      renderer = new T.WebGLRenderer({ antialias: true });
    } catch {
      setError('WebGL is unavailable in this browser.');
      return;
    }
    setError('');
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.setClearColor(0x0d1428);
    element.appendChild(renderer.domElement);
    const world = new T.Scene();
    world.fog = new T.FogExp2(0x0d1428, 0.095);
    const camera = new T.PerspectiveCamera(38, 1, 0.005, 100);
    camera.up.copy(up);
    camera.position.set(2.2, -2.7, 1.65);
    const controllers = new OrbitControls(camera, renderer.domElement);
    controllers.target.set(0, 0, 0.55);
    controllers.update();
    world.add(new T.HemisphereLight(0xffffff, 0x6573a8, 2.3));
    const light = new T.DirectionalLight(0xffffff, 2.2);
    light.position.set(2, -4, 6);
    world.add(light);
    const rim = new T.DirectionalLight(0xa7a4ff, 1.05);
    rim.position.set(-3, 2, 2);
    world.add(rim);
    const grid = new T.GridHelper(10, 40, 0x627ba8, 0x334368);
    grid.rotateX(Math.PI/2);
    grid.position.z = 0.002;
    world.add(grid, new T.AxesHelper(0.27));
    const geometries = scene.geoms.map(spec => {
      const buffer = geometry(spec, scene.meshes);
      if (!buffer) return null;
      const [r,g,b,alpha] = spec.rgba;
      const material = new T.MeshStandardMaterial({
        color: new T.Color(r,g,b), transparent: alpha < 1, opacity: alpha,
        side: T.DoubleSide, roughness: 0.68,
      });
      const mesh = new T.Mesh(buffer, material);
      mesh.userData = spec;
      mesh.matrixAutoUpdate = false;
      world.add(mesh);
      return mesh;
    });
    const com = new T.Mesh(new T.SphereGeometry(0.027), new T.MeshBasicMaterial({ color: 0xffca61 }));
    world.add(com);
    const points = new T.Points(new T.BufferGeometry(), new T.PointsMaterial({ color: 0xff7383, size: 0.03 }));
    world.add(points);
    const orthographic = new T.OrthographicCamera(-1, 1, 1, -1, 0.005, 100);
    orthographic.up.copy(up);
    let active = camera;
    let overlay = overlays;
    let previousState;
    let needsFit = true;
    let orthographicSpan = 1.35;
    function fitRobot() {
      const bounds = new T.Box3();
      for (const mesh of geometries) {
        if (mesh?.visible && mesh.userData.body > 0) bounds.expandByObject(mesh);
      }
      if (bounds.isEmpty()) return;
      const center = bounds.getCenter(new T.Vector3());
      const size = bounds.getSize(new T.Vector3());
      const aspect = Math.max(camera.aspect, .2);
      const verticalFit = Math.max(size.z, Math.hypot(size.x, size.y) / aspect);
      const distance = Math.max(.35, verticalFit * .68 / Math.tan(T.MathUtils.degToRad(camera.fov / 2)));
      const direction = active.position.clone().sub(controllers.target).normalize();
      controllers.target.copy(center);
      active.position.copy(center).addScaledVector(direction, distance);
      orthographicSpan = Math.max(.15, verticalFit * .68);
      resize();
      controllers.update();
    }
    const resize = () => {
      const { clientWidth: width, clientHeight: height } = element;
      const aspect = width / Math.max(height, 1);
      camera.aspect = aspect;
      camera.updateProjectionMatrix();
      orthographic.left = -orthographicSpan*aspect;
      orthographic.right = orthographicSpan*aspect;
      orthographic.top = orthographicSpan;
      orthographic.bottom = -orthographicSpan;
      orthographic.updateProjectionMatrix();
      renderer.setSize(width, height);
    };
    const observer = new ResizeObserver(resize);
    observer.observe(element);
    runtime.current = {
      fit: fitRobot,
      overlays: settings => { overlay = settings; },
      view: name => {
        active = name === 'Perspective' ? camera : orthographic;
        controllers.object = active;
        active.up.copy(name === 'Top' ? new T.Vector3(0, 1, 0) : up);
        const position = { Front: [0, -4, 0.55], Side: [4, 0, 0.55], Top: [0, 0, 4] }[name] || [2.2, -2.7, 1.65];
        active.position.set(...position);
        controllers.target.set(0, 0, 0.55);
        needsFit = true;
        controllers.update();
      },
    };
    const ray = new T.Raycaster();
    const pick = event => {
      const bounds = renderer.domElement.getBoundingClientRect();
      ray.setFromCamera(new T.Vector2(2*(event.clientX-bounds.left)/bounds.width-1, 1-2*(event.clientY-bounds.top)/bounds.height), active);
      const targets = geometries.filter(mesh => mesh?.visible && mesh.userData.body);
      const hit = ray.intersectObjects(targets)[0];
      if (hit) current.current.onSelect(hit.object.userData.body);
    };
    renderer.domElement.addEventListener('dblclick', pick);
    renderer.setAnimationLoop(() => {
      const { state: snapshot, selected: activeBody } = current.current;
      grid.visible = overlay.grid;
      com.visible = overlay.com && !!snapshot;
      points.visible = overlay.contacts && !!snapshot;
      if (snapshot && previousState !== snapshot) {
        previousState = snapshot;
        com.position.fromArray(snapshot.com);
        points.geometry.setAttribute('position', new T.Float32BufferAttribute(snapshot.contacts.flatMap(item => item.position), 3));
        points.geometry.computeBoundingSphere();
      }
      geometries.forEach((mesh, index) => {
        const transform = snapshot?.transforms[index];
        if (!mesh || !transform) return;
        const [x,y,z,a,b,c,d,e,f,g,h,i] = transform;
        mesh.matrix.set(a,b,c,x,d,e,f,y,g,h,i,z,0,0,0,1);
        mesh.matrixWorldNeedsUpdate = true;
        const spec = mesh.userData;
        mesh.visible = overlay.collision || spec.rgba[3] > 0.02;
        mesh.material.opacity = overlay.collision && spec.rgba[3] < 0.02 ? 0.55 : spec.rgba[3];
        mesh.material.wireframe = overlay.collision && spec.group === 3;
        mesh.material.emissive.setHex(activeBody === spec.body ? 0x805016 : 0);
      });
      if (snapshot && needsFit && element.clientWidth > 0) {
        needsFit = false;
        fitRobot();
      }
      controllers.update();
      renderer.render(world, active);
    });
    return () => {
      renderer.setAnimationLoop(null);
      observer.disconnect();
      controllers.dispose();
      world.traverse(item => { item.geometry?.dispose(); item.material?.dispose(); });
      renderer.dispose();
      renderer.domElement.remove();
      runtime.current = null;
    };
  }, [scene]);

  useEffect(() => { runtime.current?.view(view); }, [view, scene]);
  useEffect(() => { runtime.current?.overlays(overlays); }, [overlays, scene]);

  return <section className="viewport">
    <div className="viewport-heading"><strong>{t('Simulation (MuJoCo)')}</strong><span>{t('Kinematics')}</span></div>
    <div className="viewport-tools">
      <button type="button" onClick={() => runtime.current?.fit()}>{t('Fit')}</button>
      <select aria-label={t('Camera view')} value={view} onChange={event => setView(event.target.value)}>
        {['Perspective','Orthographic','Front','Side','Top'].map(name => <option key={name} value={name}>{t(name)}</option>)}
      </select>
      {Object.keys(overlays).map(name => <button aria-pressed={overlays[name]} key={name} onClick={() => setOverlays(value => ({...value,[name]: !value[name]}))}>{t(name === 'com' ? 'COM' : name)}</button>)}
    </div>
    <div ref={host} className="canvas" aria-label={t('MuJoCo robot viewport')} />
    {(!model || error) && <div className="viewport-message">{t(error || 'Open a local robot model')}</div>}
    {model && !error && <div className="viewport-caption">{model.name} <span>·</span> {t('{count} links', {count:model.links.length - 1})} <span>·</span> {t('{count} contacts', {count:state?.contacts.length ?? 0})}</div>}
  </section>;
}
