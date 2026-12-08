import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Viewport } from './Viewport';
import './style.css';
import { initialLanguage, languageKey, loadCatalogs, translate, type Language, type Translate } from './locale';

async function request(path, method = 'GET', body?) {
  const response = await fetch('/api' + path, {
    method, headers: body === undefined ? {} : {'Content-Type':'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = response.headers.get('content-type')?.includes('application/json') ? await response.json() : await response.text();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data));
  return data;
}

function download(name, content) {
  const blob = new Blob([typeof content === 'string' ? content : JSON.stringify(content, null, 2)]);
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Graph({ analysis, track, t }: { analysis: any; track: string | undefined; t: Translate }) {
  const [quantity, setQuantity] = useState(0);
  const quantities = ['Position', 'Velocity', 'Acceleration', 'Jerk'];
  const colors = ['#23cbff', '#ffc83a', '#39ec8e'];
  const names = analysis?.names ?? [];
  const visible = [track, ...names.filter(name => name !== track)]
    .filter(name => names.includes(name)).slice(0, 3);
  const source = quantity ? analysis?.derivatives[quantity - 1] : analysis?.position;
  const curves = visible.map(name => source.map(row => row[names.indexOf(name)]));
  const values = curves.flat();
  const min = values.length ? Math.min(...values) : 0;
  const max = values.length ? Math.max(...values) : 1;
  const duration = analysis?.time.at(-1) || 1;
  return <div className="graph">
    <div className="panel-heading graph-heading"><h2>{t('Trajectory Graphs')}</h2><div className="segmented">
      {quantities.map((name,index) => <button key={name} aria-pressed={quantity===index} onClick={() => setQuantity(index)}>{t(name)}</button>)}
    </div></div>
    <div className="graph-body" data-populated={curves.length > 0}>
      <svg viewBox="0 0 800 105" role="img" aria-label={t('{quantity} by time', {quantity:t(quantities[quantity])})}>
        {Array.from({length:9},(_,index) => <path key={index} d={`M${47+92*index} 8 V83`} stroke="#2d4360" />)}
        {[8,33,58,83].map(y => <path key={y} d={`M47 ${y} H783`} stroke="#2d4360" />)}
        <path d="M47 8 V83 H783" stroke="#7588a2" fill="none"/>
        {curves.map((curve,index) => <polyline key={visible[index]} points={curve.map((value,i) =>
          [47+736*analysis.time[i]/duration, max===min ? 45 : 8+75*(max-value)/(max-min)].join(',')).join(' ')} fill="none" stroke={colors[index]} strokeWidth="2"/>)}
        {curves.length > 0 && <><text x="6" y="14">{max.toPrecision(3)}</text><text x="6" y="84">{min.toPrecision(3)}</text>
          {[0,.25,.5,.75,1].map(ratio => <text key={ratio} x={45+720*ratio} y="102">{(duration*ratio).toFixed(2)} s</text>)}</>}
      </svg>
      {curves.length > 0 && <ul className="graph-legend">{visible.map((name,index) => <li key={name} title={name}><span style={{color:colors[index]}}>━ </span>{name}</li>)}</ul>}
      {!curves.length && <p className="graph-placeholder">{t('Generate a trajectory to view its curves.')}</p>}
    </div>
  </div>;
}

function App({ catalogs }: { catalogs: Awaited<ReturnType<typeof loadCatalogs>> }) {
  const [language, setLanguage] = useState<Language>(initialLanguage);
  const t = translate(catalogs, language);
  useEffect(() => {
    document.documentElement.lang = language;
    document.title = translate(catalogs, language)('Universal Robot Motion Studio');
    try {
      window.localStorage.setItem(languageKey, language);
    } catch {
      // Language selection still works when browser storage is blocked.
    }
  }, [catalogs, language]);
  const [models, setModels] = useState([]);
  const [session, setSession] = useState('');
  const [model, setModel] = useState(null);
  const [scene, setScene] = useState(null);
  const [state, setState] = useState(null);
  const [selection, setSelection] = useState(null);
  const [filter, setFilter] = useState('');
  const [locked, setLocked] = useState([]);
  const [draft, setDraft] = useState({});
  const [poses, setPoses] = useState([]);
  const [actions, setActions] = useState([]);
  const [poseName, setPoseName] = useState('');
  const [comparePose, setComparePose] = useState(null);
  const [actionName, setActionName] = useState('');
  const [activeAction, setActiveAction] = useState(null);
  const [frames, setFrames] = useState([]);
  const [selectedFrames, setSelectedFrames] = useState([]);
  const [method, setMethod] = useState('quintic');
  const [sampleRate, setSampleRate] = useState(60);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [loop, setLoop] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [zoom, setZoom] = useState(1);
  const [snap, setSnap] = useState(true);
  const [report, setReport] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [mode, setMode] = useState('Simulation (MuJoCo)');
  const [groupFilter, setGroupFilter] = useState('');
  const [byGroup, setByGroup] = useState(true);
  const [activePose, setActivePose] = useState(null);
  const [status, setStatus] = useState<string | [string, Record<string, string | number>]>('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [inputFormat, setInputFormat] = useState('json');
  const [targetModel, setTargetModel] = useState('');
  const [mapping, setMapping] = useState('{}');
  const [scale, setScale] = useState(1);
  const [targetBody, setTargetBody] = useState('');
  const [targetPosition, setTargetPosition] = useState('0,0,0');
  const socket = useRef<WebSocket>(null);
  const outstanding = useRef(false);
  const pending = useRef({});
  const draftRef = useRef({});
  const currentState = useRef(null);
  const epoch = useRef(0);
  const seeks = useRef({busy:false, next:null});
  const history = useRef({undo: [], redo: [], clipboard: []});
  const fileInput = useRef<HTMLInputElement>(null);
  const duration = frames.at(-1)?.time ?? 0;
  const timelineEnd = Math.max(1, duration, Math.ceil(time));
  const path = '/session/' + session;
  const joints = model?.joints.filter(joint => joint.editable) ?? [];

  function accept(snapshot) {
    if (currentState.current && currentState.current.revision > snapshot.revision) return;
    currentState.current = snapshot;
    setState(snapshot);
  }

  async function run(task) {
    try { setError(''); return await task(); }
    catch (failure) { setError(failure.message); }
  }

  function loadLibraries() {
    return Promise.all([request('/poses').then(setPoses), request('/actions').then(setActions)]);
  }
  useEffect(() => {
    run(async () => {
      const catalog = await request('/models');
      setModels(catalog);
      setTargetModel(catalog.find(item => item.available)?.id || '');
      await loadLibraries();
      const first = catalog.find(item => item.available);
      if (first) await open(first.id);
    });
  }, []);

  async function open(id) {
    if (!id) return;
    setBusy(true);
    setPlaying(false);
    const generation = ++epoch.current;
    const previous = socket.current;
    previous?.close();
    socket.current = null;
    try {
      const existing = previous?.url.match(/\/session\/([^/]+)\/ws$/)?.[1] || session;
      if (existing) await request('/session/' + existing, 'DELETE').catch(() => {});
      const opened = await request('/sessions/' + id, 'POST');
      const geometry = await request('/session/' + opened.session + '/scene');
      if (generation !== epoch.current) return;
      setSession(opened.session); setModel(opened.model); setScene(geometry);
      currentState.current = null;
      accept(opened.state);
      setSelection(null); setLocked([]); setComparePose(null); setGroupFilter(''); setActivePose(null); setFrames([]); setSelectedFrames([]); setTime(0); setActiveAction(null);
      setActionName(''); setReport(null); setAnalysis(null);
      history.current = {undo: [], redo: [], clipboard: []};
      outstanding.current = false; pending.current = {}; draftRef.current = {}; setDraft({});
      const url = new URL('/api/session/' + opened.session + '/ws', location.href);
      url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
      const connection = new WebSocket(url);
      socket.current = connection;
      connection.onmessage = event => {
        if (generation !== epoch.current) return;
        const snapshot = JSON.parse(event.data);
        accept(snapshot);
        outstanding.current = false;
        if (snapshot.error) setError(snapshot.error);
        draftRef.current = {...pending.current};
        setDraft(draftRef.current);
        flush();
      };
      connection.onclose = () => {
        if (generation === epoch.current) {
          outstanding.current = false;
          setError('Live joint connection closed. Use Reload model to reconnect.');
        }
      };
      setStatus('Model loaded');
    } finally { setBusy(false); }
  }

  function flush() {
    const connection = socket.current;
    if (outstanding.current || connection?.readyState !== WebSocket.OPEN || !Object.keys(pending.current).length) return;
    outstanding.current = true;
    const positions = pending.current;
    pending.current = {};
    connection.send(JSON.stringify({positions, expected: currentState.current?.revision}));
  }

  function setJoint(joint, displayValue) {
    if (!Number.isFinite(displayValue)) return;
    setPlaying(false);
    let value = joint.unit === 'rad' ? displayValue*Math.PI/180 : displayValue;
    if (joint.range) value = Math.min(joint.range[1], Math.max(joint.range[0], value));
    pending.current = {...pending.current, [joint.name]:value};
    draftRef.current = {...draftRef.current, [joint.name]:value};
    setDraft(draftRef.current);
    requestAnimationFrame(flush);
  }

  function updateFrames(next) {
    history.current.undo.push(frames);
    history.current.redo = [];
    setFrames([...next].sort((a,b) => a.time - b.time));
    setReport(null); setAnalysis(null);
  }

  function travel(key) {
    const opposite = key === 'undo' ? 'redo' : 'undo';
    const next = history.current[key].pop();
    if (!next) return;
    history.current[opposite].push(frames);
    setFrames(next); setReport(null); setAnalysis(null);
  }

  function metadata(name) {
    return {name, robot_id:model.id, model_version:model.version, model_checksum:model.checksum,
      joint_names:joints.map(j => j.name)};
  }
  function action() {
    if (frames.length < 2 || duration <= 0 || new Set(frames.map(frame => frame.time)).size !== frames.length) {
      throw new Error('Add at least two keyframes at distinct times.');
    }
    return {...(activeAction ? {id:activeAction.id, created_at:activeAction.created_at} : {}),
      ...metadata(actionName.trim() || 'Untitled action'), interpolation:method,
      joint_units:joints.map(j => j.unit), sample_rate:sampleRate, duration, keyframes:frames};
  }

  function addFrame() {
    if (!currentState.current) return;
    let position = frames.length ? time : 0;
    if (frames.some(frame => frame.time === position)) position = duration + 1;
    const frame = {id:crypto.randomUUID(), time:position, qpos:currentState.current.qpos};
    updateFrames([...frames, frame]);
    setTime(position); setSelectedFrames([frame.id]);
  }

  function applyPose(pose) {
    return run(async () => {
      if (pose.model_checksum !== model.checksum || pose.robot_id !== model.id || pose.model_version !== model.version) {
        throw new Error('This pose belongs to a different robot model.');
      }
      setPlaying(false);
      accept(await request(path + '/state', 'PATCH', {qpos:pose.qpos}));
    });
  }

  function openAction(document) {
    if (document.model_checksum !== model.checksum || document.robot_id !== model.id || document.model_version !== model.version) throw new Error('This action belongs to a different robot model.');
    setPlaying(false); setActiveAction(document); setActionName(document.name);
    setMethod(document.interpolation); setSampleRate(document.sample_rate);
    setFrames(document.keyframes); setSelectedFrames([]); setTime(0);
    setReport(document.validation); setAnalysis(null);
    history.current = {undo: [], redo: [], clipboard: []};
  }

  function seek(position, stop = true) {
    if (stop) setPlaying(false);
    setTime(position);
    if (!frames.length) return;
    const scheduler = seeks.current;
    scheduler.next = {position, generation:epoch.current};
    if (scheduler.busy) return;
    scheduler.busy = true;
    void run(async () => {
      try {
        while (scheduler.next) {
          const {position: next, generation} = scheduler.next;
          scheduler.next = null;
          if (generation !== epoch.current) continue;
          const snapshot = frames.length === 1
            ? await request(path + '/state', 'PATCH', {qpos:frames[0].qpos})
            : await request(path + '/seek', 'POST', {time:next, action:action()});
          if (generation === epoch.current) accept(snapshot);
        }
      } catch (failure) {
        setPlaying(false);
        throw failure;
      } finally { scheduler.busy = false; }
    });
  }

  useEffect(() => {
    if (!playing || !duration) return;
    let current = time;
    let last = performance.now();
    const timer = window.setInterval(() => {
      const now = performance.now();
      current += (now-last)*speed/1000;
      last = now;
      if (current < 0 || current > duration) {
        if (loop) current = (current % duration + duration) % duration;
        else {
          seek(speed > 0 ? duration : 0);
          return;
        }
      }
      seek(current, false);
    }, 33);
    return () => clearInterval(timer);
  }, [playing, speed, loop, frames, session, method, sampleRate]);

  useEffect(() => {
    const key = event => {
      if (event.target instanceof HTMLElement && event.target.closest('input,textarea,select,button')) return;
      if (event.code === 'Space' && duration) {event.preventDefault(); setPlaying(value => !value);}
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z') {
        event.preventDefault(); travel(event.shiftKey ? 'redo' : 'undo');
      }
      if (event.key === 'Delete' && selectedFrames.length) updateFrames(frames.filter(frame => !selectedFrames.includes(frame.id)));
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, [frames, selectedFrames, duration]);

  const visiblePoses = poses.filter(pose => pose.model_checksum === model?.checksum && pose.robot_id === model?.id);
  const visibleActions = actions.filter(item => item.model_checksum === model?.checksum && item.robot_id === model?.id);
  const display = (joint, value) => joint.unit === 'rad' ? value*180/Math.PI : value;
  const chosen = model?.joints.find(joint => joint.body === selection);
  const selected = frames.find(frame => frame.id === selectedFrames.at(-1));
  const commitTime = (id, value) => {
    const adjusted = snap ? Math.round(value*sampleRate)/sampleRate : value;
    if (adjusted < 0 || adjusted > 300 || frames.some(frame => frame.id !== id && Math.abs(frame.time-adjusted)<1e-8)) {
      setError('Keyframe time must be unique and between 0 and 300 seconds.'); return;
    }
    updateFrames(frames.map(frame => frame.id === id ? {...frame, time:adjusted} : frame));
  };

  function groupFor(joint) {
    if (joint.group && joint.group !== 'Joints') return joint.group;
    const name = joint.name.toLowerCase();
    const side = /(^|_)(left|l|fl|rl)(_|$)/.test(name) ? 'Left'
      : /(^|_)(right|r|fr|rr)(_|$)/.test(name) ? 'Right' : '';
    if (/head|neck/.test(name)) return 'Head';
    if (/waist|torso|spine/.test(name)) return 'Waist';
    if (/shoulder|elbow|wrist|arm/.test(name)) return side ? side + ' Arm' : 'Arms';
    if (/hip|knee|ankle|thigh|calf|toe/.test(name)) return side ? side + ' Leg' : 'Legs';
    if (/grasp|finger|hand/.test(name)) return 'Hands';
    return 'Other joints';
  }
  const groupOrder = ['Head', 'Waist', 'Left Arm', 'Right Arm', 'Left Leg', 'Right Leg', 'Hands'];
  const grouped = new Map();
  for (const joint of joints) {
    const name = groupFor(joint);
    grouped.set(name, [...(grouped.get(name) || []), joint]);
  }
  const groups = [...grouped].sort(([left], [right]) =>
    (groupOrder.includes(left) ? groupOrder.indexOf(left) : 99) -
    (groupOrder.includes(right) ? groupOrder.indexOf(right) : 99));
  const matches = joint => joint.name.toLowerCase().includes(filter.trim().toLowerCase());
  const jointCards = (byGroup ? groups : [['All editable joints', joints]])
    .filter(([name]) => !byGroup || !groupFilter || groupFilter === name)
    .map(([name, members]) => [name, members.filter(matches)]).filter(([, members]) => members.length);
  const actuated = model?.joints.filter(joint => joint.actuated).length ?? 0;
  const resetPose = () => run(async () => {
    setPlaying(false);
    accept(await request(path + '/reset','POST'));
    setActivePose(null);
  });
  const savePose = (replace = false) => run(async () => {
    const name = poseName.trim() || (replace ? activePose?.name : '');
    if (!name) return;
    const spec = replace && activePose ? {id:activePose.id, created_at:activePose.created_at} : {};
    const saved = await request(path + '/poses','PUT',{...metadata(name), ...spec, qpos:currentState.current.qpos});
    setActivePose(saved);
    setPoseName('');
    await loadLibraries();
    setStatus('Pose saved');
  });
  const generate = () => run(async () => {
    const result = await request(path+'/analyze','POST',action());
    setAnalysis(result);
    setReport(result.report);
  });
  const simulate = () => run(async () => setReport(await request(path+'/simulate','POST',action())));
  const togglePlayback = () => {
    if (!playing && (speed > 0 && time >= duration || speed < 0 && time <= 0)) seek(speed > 0 ? 0 : duration);
    setPlaying(!playing);
  };
  const validation = [
    ['Joint position limits', report?.limit_violations?.some(item => item.quantity === 'position'), !!report?.limit_violations],
    ...['velocity','acceleration','jerk'].map(quantity => [
      'Joint ' + quantity + ' limits', report?.limit_violations?.some(item => item.quantity === quantity),
      Object.values(report?.derivative_limits_configured || {}).some(item => quantity in item),
    ]),
    ['Self-collision', report?.penetrations?.some(item => item.classification === 'self'), !!report?.penetrations],
    ['Environment collisions', report?.penetrations?.some(item => item.classification === 'environment'), !!report?.penetrations],
    ['Static support', !!report?.outside_static_support_frames, !!report?.static_support_assessed_frames],
  ];

  return <div className="app">
    <header className="top">
      <div className="brand"><span className="brand-mark" aria-hidden="true"><i/><i/><i/></span><h1>{t('Universal Robot Motion Studio')}</h1><span className="build-label">{t('Simulation')}</span></div>
      <nav className="main-nav" aria-label={t('Workspace sections')}>
        {[
          ['Simulation (MuJoCo)', 'simulation', '◈'], ['Pose Edit','pose-editor','◇'],
          ['Keyframe','timeline','⋮'], ['Action','action-library','▷'],
          ['Analysis','analysis','▥'], ['Retarget','retarget','⇄'], ['ROS 2','export','↗'],
        ].map(([name,id,icon]) => <button key={id} aria-pressed={mode===name} onClick={() => {
          setMode(name);
          const target=document.getElementById(id);
          if (target instanceof HTMLDetailsElement) target.open=true;
          if (id === 'export') setInputFormat('ros2');
          target?.scrollIntoView({block:'nearest', inline:'nearest'});
        }}><span aria-hidden="true">{icon}</span>{t(name)}</button>)}
      </nav>
      <label className="language-selector">
        <span>{t('Language')}</span>
        <select value={language} onChange={event => setLanguage(event.target.value === 'zh-CN' ? 'zh-CN' : 'en')}>
          <option value="en" lang="en">English</option>
          <option value="zh-CN" lang="zh-CN">简体中文</option>
        </select>
      </label>
    </header>
    <main className="studio">
      <aside className="left-rail">
        <section className="panel model-panel">
          <h2 className="panel-heading">{t('Robot Model')}</h2>
          <div className="rail-body">
            <label className="model-select"><span aria-hidden="true">♙</span><select aria-label={t('Robot model')} value={model?.id || ''} disabled={busy} onChange={event => run(() => open(event.target.value))}>
              <option value="" disabled>{t('Choose a model')}</option>
              {models.map(item => <option key={item.id} value={item.id} disabled={!item.available}>{item.name}{item.available ? '' : ' · ' + t('files missing')}</option>)}
            </select><span className={model ? 'online' : 'muted'} aria-label={t(model ? 'Model loaded' : 'No model loaded')}>●</span></label>
            <button className="full-button" disabled={busy || !model} onClick={() => run(() => open(model.id))}>{t('Reload Model')}</button>
          </div>
        </section>
        <section className="panel">
          <h2 className="panel-heading">{t('Robot Info')}</h2>
          <dl className="robot-info"><dt>{t('Joints (Total)')}</dt><dd>{model?.joints.length ?? '—'}</dd><dt>{t('Actuated Joints')}</dt><dd>{model ? actuated : '—'}</dd><dt>{t('Links')}</dt><dd>{model ? model.links.length - 1 : '—'}</dd><dt>{t('Model')}</dt><dd>{model?.version ?? '—'}</dd></dl>
        </section>
        <section className="panel groups-panel">
          <h2 className="panel-heading">{t('Joint Groups')} <span>({groups.length})</span></h2>
          <div className="rail-list scroll">{groups.map(([name,members]) => <button key={name} aria-pressed={groupFilter===name} onClick={() => {setByGroup(true);setGroupFilter(groupFilter===name?'':name);}}><span aria-hidden="true">↳</span>{t(name)}<b>{members.length}</b></button>)}</div>
        </section>
        <section className="panel library-section">
          <div className="panel-heading heading-actions"><h2>{t('Pose Library')} <span>({visiblePoses.length})</span></h2><button aria-label={t('Import pose JSON')} disabled={!session} onClick={() => fileInput.current?.click()}>＋</button></div>
          <div className="scroll rail-list">{visiblePoses.map(pose => <div className={'library-row ' + (activePose?.id === pose.id ? 'active-item' : '')} key={pose.id}>
            <button className="item-name" onClick={() => {setActivePose(pose); applyPose(pose);}}>{pose.name}</button>
            <button title={t('Update pose')} onClick={() => run(async () => {await request(path+'/poses','PUT',{...pose,name:poseName.trim() || pose.name,qpos:currentState.current.qpos}); await loadLibraries();})}>↥</button>
            <button title={t('Duplicate pose')} onClick={() => run(async () => {await request(path+'/poses','PUT',{...metadata(pose.name + ' copy'),qpos:pose.qpos}); await loadLibraries();})}>⧉</button>
            <button title={t('Compare pose with current state')} onClick={() => setComparePose(value => value?.id === pose.id ? null : pose)}>Δ</button>
            <button title={t('Export pose')} onClick={() => download(pose.name+'.json',pose)}>↓</button>
            <button title={t('Delete pose')} onClick={() => run(async () => {await request('/poses/'+pose.id,'DELETE'); await loadLibraries();})}>×</button>
          </div>)}
            {!visiblePoses.length && <p className="empty">{t('Saved poses appear here.')}</p>}
          </div>
        </section>
        <section className="panel library-section" id="action-library">
          <div className="panel-heading heading-actions"><h2>{t('Action Library')} <span>({visibleActions.length})</span></h2><button aria-label={t('Import action JSON')} disabled={!session} onClick={() => fileInput.current?.click()}>＋</button></div>
          <div className="scroll rail-list">{visibleActions.map(item => <div className={'library-row ' + (activeAction?.id === item.id ? 'active-item' : '')} key={item.id}><button className="item-name" onClick={() => run(async () => openAction(item))}>{item.name}</button><small>{item.duration.toFixed(2)} s</small><button title={t('Delete action')} onClick={() => run(async () => {await request('/actions/'+item.id,'DELETE'); if (activeAction?.id === item.id) setActiveAction(null); await loadLibraries();})}>×</button></div>)}
            {!visibleActions.length && <p className="empty">{t('Saved actions appear here.')}</p>}
          </div>
          <div className="rail-body action-save"><input value={actionName} placeholder={t('Untitled action')} aria-label={t('Action name')} onChange={e => setActionName(e.target.value)}/><button disabled={frames.length<2} onClick={() => run(async () => {
            const saved=await request(path+'/actions','PUT',action());setActiveAction(saved);setReport(saved.validation);await loadLibraries();setStatus('Action saved');
          })}>{t('Save')}</button></div>
        </section>
      </aside>
      <div className="center-stage">
        <div className="editor-row" id="simulation">
          <Viewport scene={scene} state={state} model={model} selected={selection} onSelect={setSelection} t={t}/>
          <section className="joints panel">
            <h2 className="panel-heading">{t('Joint Control')} <span>({t('{count} joints · {actuated} actuated', {count:model?.joints.length ?? 0, actuated})})</span></h2>
            <div className="joint-toolbar"><div className="segmented"><button aria-pressed={!byGroup} onClick={() => {setByGroup(false);setGroupFilter('');}}>{t('By Joint')}</button><button aria-pressed={byGroup} onClick={() => {setByGroup(true);setGroupFilter('');}}>{t('By Group')}</button></div><input className="search" placeholder={t('Search joints')} aria-label={t('Filter joints')} value={filter} onChange={event => setFilter(event.target.value)} /></div>
            <div className="joint-card-grid scroll">
              {jointCards.map(([name,members]) => <section className="joint-card" key={name}>
                <h3>{t(name)} <span>({members.length})</span></h3>
                {members.map(joint => {
              const value = display(joint, draft[joint.name] ?? state?.positions[joint.name] ?? joint.default);
              const unit = joint.unit === 'rad' ? '°' : 'm';
              const range = joint.range?.map(bound => display(joint, bound));
              const isLocked = locked.includes(joint.name);
              return <div className={'joint ' + (joint.body === selection ? 'selected' : '')} key={joint.name}>
                <div className="joint-name"><button title={joint.name} onClick={() => setSelection(joint.body)}>{joint.name}</button></div><div className="joint-controls"><button className="joint-lock" aria-label={t(isLocked ? 'Unlock {name}' : 'Lock {name}', {name:joint.name})} aria-pressed={isLocked} onClick={() => setLocked(list => isLocked ? list.filter(name => name !== joint.name) : [...list,joint.name])}>{isLocked ? '▣' : '♙'}</button>
                  <input type="number" aria-label={t('{name} position', {name:joint.name})} key={value.toFixed(3)} defaultValue={Number(value.toFixed(3))} disabled={isLocked} step={joint.unit === 'rad' ? 0.1 : 0.001}
                    onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur(); }}
                    onBlur={event => setJoint(joint,event.target.valueAsNumber)}/>
                  <span>{unit}</span>
                  {range ? <input type="range" aria-label={t('{name} slider', {name:joint.name})} min={range[0]} max={range[1]} step={joint.unit === 'rad' ? 0.1 : 0.001} disabled={isLocked} value={value} onChange={event => setJoint(joint, event.target.valueAsNumber)}/> : <span className="muted">{t('Unbounded')}</span>}
<button disabled={isLocked} title={t('Reset joint')} onClick={() => setJoint(joint, display(joint,joint.default))}>↺</button>
                </div>
              </div>;
                })}
              </section>)}
              {!jointCards.length && <p className="empty">{t(model ? 'No matching editable joints.' : 'Select a model to edit joints.')}</p>}
            </div>
          </section>
        </div>
        <div id="timeline"><section className="timeline panel">
        <h2 className="panel-heading">{t('Action Timeline / Keyframe Editor')}</h2>
        <div className="timeline-tools"><button className="primary" disabled={!session} onClick={addFrame}>+ {t('Keyframe')}</button>
          <button disabled={!duration} aria-label={t(playing ? 'Pause' : 'Play')} onClick={() => {
            if (!playing && (speed>0 && time>=duration || speed<0 && time<=0)) seek(speed>0 ? 0 : duration);
            setPlaying(!playing);
          }}>{playing ? 'Ⅱ' : '▶'}</button><button aria-label={t('Stop')} disabled={!frames.length} onClick={() => seek(0)}>■</button>
          <button aria-label={t('Previous sample')} disabled={!duration} onClick={() => seek(Math.max(0,time-1/sampleRate))}>‹</button><button aria-label={t('Next sample')} disabled={!duration} onClick={() => seek(Math.min(duration,time+1/sampleRate))}>›</button>
          <button aria-pressed={loop} onClick={() => setLoop(!loop)}>{t('Loop')}</button>
          <select aria-label={t('Playback speed')} value={speed} onChange={e=>setSpeed(+e.target.value)}>{[-1,.25,.5,1,2].map(rate=><option key={rate} value={rate}>{rate}×</option>)}</select>
          <span className="timecode">{time.toFixed(2)} s / {duration.toFixed(2)} s</span>
          <button onClick={() => travel('undo')} disabled={!history.current.undo.length}>{t('Undo')}</button><button onClick={() => travel('redo')} disabled={!history.current.redo.length}>{t('Redo')}</button>
        </div>
        <div className="timeline-board"><div className="track-labels"><div>{t('Tracks')}</div><strong>⌄ {t('Whole Body')}</strong>{groups.map(([name]) => <button key={name} onClick={() => {setByGroup(true);setGroupFilter(groupFilter===name?'':name);}}>› {t(name)}</button>)}</div><div className="timeline-scroll"><div className="track" style={{width:(zoom*100)+'%'}}>
          <div className="ruler">{Array.from({length:11},(_,index)=><span key={index} style={{left:(index*10)+'%'}}>{(index*timelineEnd/10).toFixed(1)}</span>)}</div>
          <div className="lane" onPointerDown={event=>{if(event.target===event.currentTarget){const bounds=event.currentTarget.getBoundingClientRect(); seek((event.clientX-bounds.left)/bounds.width*timelineEnd);}}}>
            <div className="playhead" style={{left:(time/timelineEnd*100)+'%'}}/>
            {frames.map(frame=><button className={'keyframe ' + (selectedFrames.includes(frame.id)?'active':'')} key={frame.id} title={frame.time.toFixed(3)+' s'} aria-label={t('Keyframe at {time} seconds', {time:frame.time})} style={{left:(frame.time/timelineEnd*100)+'%'}}
              onPointerDown={e=>e.currentTarget.setPointerCapture(e.pointerId)}
              onPointerUp={e=>{const bounds=e.currentTarget.parentElement.getBoundingClientRect(); const next=Math.max(0,Math.min(timelineEnd,(e.clientX-bounds.left)*timelineEnd/bounds.width)); if(Math.abs(next-frame.time)>timelineEnd*5/bounds.width) commitTime(frame.id,next);
              else {setSelectedFrames(list=>e.shiftKey?[...new Set([...list,frame.id])]:[frame.id]);seek(frame.time);} }}>◆</button>)}
          </div>
          {groups.map(([name, members]) => <div className="group-lane" key={name} onClick={event => {
            const bound = event.currentTarget.getBoundingClientRect();
            seek((event.clientX-bound.left)/bound.width*timelineEnd);
          }}>
            {frames.filter((frame,index) => !index || members.some(joint => frame.qpos[joint.qpos] !== frames[index-1].qpos[joint.qpos])).map(frame => <span key={frame.id} className="track-diamond" style={{left:(frame.time/timelineEnd*100)+'%'}}/>)}
          </div>)}
          <input className="scrub" type="range" min="0" max={timelineEnd} step="0.001" value={time} aria-label={t('Playhead')} onChange={e=>seek(+e.target.value)}/>
        </div></div></div>
        <div className="timeline-tools secondary"><button aria-pressed={snap} onClick={()=>setSnap(!snap)}>{t('Snap')}</button><label>{t('Zoom')} <input aria-label={t('Timeline zoom')} type="range" min="1" max="5" step=".1" value={zoom} onChange={e=>setZoom(+e.target.value)}/></label>
          <span className="muted">{t('{count} keyframes', {count:frames.length})}</span>
          {selected && <><label>{t('Time')} <input key={selected.id+selected.time} type="number" min="0" step=".001" defaultValue={selected.time} onBlur={e=>{if(e.target.valueAsNumber!==selected.time)commitTime(selected.id,e.target.valueAsNumber);}}/></label>
            <button onClick={()=>updateFrames(frames.map(frame=>frame.id===selected.id?{...frame,qpos:currentState.current.qpos}:frame))}>{t('Use current pose')}</button>
            <button onClick={()=>{history.current.clipboard=frames.filter(frame=>selectedFrames.includes(frame.id));setStatus('Keyframes copied');}}>{t('Copy')}</button>
            <button onClick={()=>{updateFrames(frames.filter(frame=>!selectedFrames.includes(frame.id)));setSelectedFrames([]);}}>{t('Delete')}</button></>}
          <button disabled={!history.current.clipboard.length} onClick={()=>{const source=history.current.clipboard; updateFrames([...frames,...source.map(frame=>({...frame,id:crypto.randomUUID(),time:duration+1+frame.time-source[0].time}))]);}}>{t('Paste at end')}</button>
        </div>
      </section></div>
        <section className="panel graph-panel"><Graph analysis={analysis} track={chosen?.name} t={t}/></section>
      </div>
      <aside className="right-rail">
        <section className="panel" id="pose-editor"><h2 className="panel-heading">{t('Pose Editor')}</h2>
          <div className="rail-body pose-editor">
            <div className="current-pose">{t('Current pose')} <strong>{activePose?.name ?? t('Unsaved')}</strong></div>
            <input placeholder={t('Pose name')} aria-label={t('Pose name')} value={poseName} onChange={e => setPoseName(e.target.value)} />
            <div className="option-rows"><button disabled={!session || (!poseName.trim() && !activePose)} onClick={() => savePose(!!activePose)}>{t('Save')}</button><button disabled={!session || !poseName.trim()} onClick={() => savePose()}>{t('Save As…')}</button><button disabled={!session} onClick={resetPose}>{t('Reset')}</button>
            <button disabled={!session} onClick={() => run(async () => accept(await request(path+'/mirror','POST')))}>{t('Mirror')}</button>
            <button disabled={!activePose} onClick={() => run(async () => {await request(path+'/poses','PUT',{...metadata(activePose.name+' copy'),qpos:activePose.qpos});await loadLibraries();})}>{t('Duplicate')}</button>
            <button disabled={!activePose} aria-pressed={!!comparePose} onClick={() => setComparePose(comparePose ? null : activePose)}>{t('Compare')}</button></div>
            {comparePose && <div className="comparison"><strong>{comparePose.name} · {t('difference from current')}</strong>
            <ul>{joints.map(joint => {
              const delta = display(joint, comparePose.qpos[joint.qpos] - state.qpos[joint.qpos]);
              return <li key={joint.name}><span>{joint.name}</span><span>{delta.toFixed(3)} {joint.unit === 'rad' ? '°' : 'm'}</span></li>;
            })}</ul></div>}
          </div>
        </section>
        <section className="panel"><h2 className="panel-heading">{t('Motion / Interpolation')}</h2>
          <div className="rail-body motion-editor">          <label>{t('Interpolation')} <select aria-label={t('Interpolation')} value={method} onChange={e=>{setMethod(e.target.value);setReport(null);setAnalysis(null);}}>{['linear','cubic','quintic','cubic_spline','b_spline'].map(item=><option key={item} value={item}>{t(item.replaceAll('_',' '))}</option>)}</select></label>
          <label className="compact-label">{t('Sampling Rate')} <input type="number" min="1" max="240" value={sampleRate} onChange={e=>setSampleRate(Math.max(1,Math.min(240,+e.target.value)))}/></label>
<div className="current-pose">{t('Duration')} <strong>{duration.toFixed(2)} s</strong></div><button className="full-button" disabled={frames.length<2} onClick={generate}>⌁ {t('Generate Trajectory')}</button></div>
        </section>
        <section className="panel validation-panel" id="analysis"><h2 className="panel-heading">{t('Validation & Analysis')}</h2>
          <ul className="validation-list">{validation.map(([label,issue,checked]) => <li key={label} title={t(checked ? (issue ? 'Violation detected' : 'Checked') : 'Not assessed')}><span className={checked ? issue ? 'warning' : 'online' : 'muted'} aria-hidden="true">{checked ? issue ? '▲' : '●' : '○'}</span>{t(label)}</li>)}</ul>
          <div className="rail-body">
            <button disabled={frames.length<2} onClick={() => run(async () => {const result=await request(path+'/retime','POST',action());updateFrames(result.action.keyframes);setReport(result.action.validation);setStatus(['Duration scale: {scale}', {scale:result.scale.toFixed(3)}]);})}>{t('Retime')}</button>
            {report && <details><summary>{t('Metrics')}</summary><pre>{JSON.stringify(report,null,2)}</pre></details>}
            <div className="scene-metrics"><strong>{t('COM / Contact')}</strong><span>{t('{count} contacts', {count:state?.contacts.length ?? 0})}</span>
              {state && <small>{state.com.map(value => value.toFixed(3)).join(' / ')} m</small>}
            </div>
            <div className="inspect">            {model && <details><summary>{t('Link hierarchy')}</summary><ul>{model.links.map((link,index) => <li key={index}><button aria-pressed={selection===index} onClick={() => setSelection(index)}>{link.name}</button> <small>{link.mass.toFixed(3)} kg</small></li>)}</ul></details>}
            <details><summary>{t('Position IK')}</summary><select aria-label={t('IK target link')} value={targetBody} onChange={e=>setTargetBody(e.target.value)}><option value="">{t('Choose link')}</option>{model?.links.slice(1).map(link => <option key={link.name}>{link.name}</option>)}</select>
            <input aria-label={t('Target XYZ in meters')} value={targetPosition} onChange={e=>setTargetPosition(e.target.value)}/><button disabled={!targetBody} onClick={() => run(async () => {const result=await request(path+'/ik','POST',{[targetBody]:targetPosition.split(',').map(Number)}); accept(result.state); setStatus(['IK residual: {error} m', {error:result.error_m.toFixed(4)}]);})}>{t('Solve')}</button></details>
            <details id="retarget"><summary>{t('Retarget action')}</summary><select aria-label={t('Target robot')} value={targetModel} onChange={e=>setTargetModel(e.target.value)}>{models.map(item=><option key={item.id} value={item.id} disabled={!item.available}>{item.name}</option>)}</select>
              <textarea aria-label={t('Source to target body mapping JSON')} value={mapping} onChange={e=>setMapping(e.target.value)}/><label>{t('Scale')} <input type="number" min=".01" step=".01" aria-label={t('Retarget position scale')} value={scale} onChange={e=>setScale(+e.target.value)}/></label>
              <button disabled={frames.length<2 || !targetModel} onClick={() => run(async () => {
                const body_mapping=JSON.parse(mapping); const target=await request('/sessions/'+targetModel,'POST');
                try {const result=await request(path+'/retarget','POST',{action:action(),body_mapping,scale,target_session:target.session});
                  download(result.name+'.json',result); setStatus('Target action exported');}
                finally {await request('/session/'+target.session,'DELETE');}
              })}>{t('Solve and export')}</button>
            </details>
</div>
          </div>
        </section>
        <section className="panel simulation-panel"><h2 className="panel-heading">{t('Simulation Control')}</h2>
          <div className="rail-body"><div className="current-pose"><span className="violet-dot">◉</span> {t('Kinematic preview')}</div>
          <div className="simulation-actions"><button className="primary" disabled={!duration} onClick={togglePlayback}>{playing ? 'Ⅱ ' + t('Pause') : '▶ ' + t('Play (Space)')}</button><button disabled={!frames.length} onClick={() => seek(0)}>■ {t('Stop')}</button></div>
          <button className="full-button" disabled={frames.length<2} onClick={simulate}>{t('Run Dynamic Simulation')}</button>
          <details id="export"><summary>{t('Export action')}</summary><div className="export-row"><select aria-label={t('Action export format')} value={inputFormat} onChange={e => setInputFormat(e.target.value)}>
          <option value="json">{t('Native JSON')}</option><option value="csv">CSV</option><option value="mujoco">MuJoCo</option><option value="ros2">ROS 2</option></select><button disabled={frames.length<2} onClick={() => run(async () => download((actionName || t('Untitled action'))+(inputFormat==='csv'?'.csv':'.json'),await request(path+'/export/'+inputFormat,'POST',action())))}>{t('Export')}</button></div></details></div>
        </section>
      </aside>
                <input ref={fileInput} type="file" accept=".json,application/json" hidden onChange={event => {
            const file=event.target.files?.[0]; event.target.value='';
            if (file) run(async () => {const doc=JSON.parse(await file.text()); if(doc.keyframes) openAction(doc); else {await request(path+'/poses','PUT',doc); await loadLibraries();}});
          }}/>

    </main>
    <footer className="status-bar"><span className={error?'error':'status'} role={error?'alert':'status'}><span className={model?'online':'muted'}>●</span> {error ? t(error) : Array.isArray(status) ? t(...status) : t(status || 'Ready')}</span>
      <span>{t('Model')}: {model?.name ?? '—'}</span><span>{t('Joints')}: {model?.joints.length ?? 0} ({t('{count} actuated', {count:actuated})})</span>
      <span className="status-action">{t('Action')}: {actionName || t('Untitled action')} ({duration.toFixed(2)} s)</span><span>{t('Sampling')}: {sampleRate} Hz</span><span>{t(method.replaceAll('_',' '))}</span>
    </footer>
  </div>;

}

void loadCatalogs().then(catalogs => {
  createRoot(document.getElementById('root')).render(<App catalogs={catalogs}/>);
});
