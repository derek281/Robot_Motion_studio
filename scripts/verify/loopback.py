"""Exercise the running local Studio through HTTP and WebSocket."""
import json
from statistics import median
import sys
from time import perf_counter
import urllib.request

from websockets.sync.client import connect

port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
host = f'127.0.0.1:{port}'
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(path, method='GET'):
    with opener.open(urllib.request.Request('http://' + host + path, method=method), timeout=90) as response:
        return response.read()


assert b'Universal Robot Motion Studio' in request('/')
assert json.loads(request('/api/health'))['mode'] == 'simulation'
opened = json.loads(request('/api/sessions/asimov_v1', 'POST'))
path = '/api/session/' + opened['session']
try:
    scene = json.loads(request(path + '/scene'))
    assert len(scene['meshes']) > 0
    latencies = []
    with connect('ws://' + host + path + '/ws', origin='http://' + host,
                 open_timeout=5, proxy=None) as connection:
        snapshot = json.loads(connection.recv(timeout=5))
        joint = next(joint for joint in opened['model']['joints'] if joint['editable'] and joint['range'])
        low, high = joint['range']
        for index in range(120):
            goal = (low + high) / 2 + (high - low) * (0.05 if index % 2 else -0.05)
            start = perf_counter()
            connection.send(json.dumps({'expected':snapshot['revision'], 'positions':{joint['name']:goal}}))
            snapshot = json.loads(connection.recv(timeout=5))
            latencies.append((perf_counter() - start) * 1000)
            assert snapshot['positions'][joint['name']] == goal
    print(f'Asimov WebSocket roundtrip, 120 commands: median {median(latencies):.3f} ms, '
          f'p95 {sorted(latencies)[113]:.3f} ms')
finally:
    request(path, 'DELETE')
