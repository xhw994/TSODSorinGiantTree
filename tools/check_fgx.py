"""Compare two versions of the wonder's meshes corner by corner and say pass or fail.

blender -b --factory-startup --python tools/check_fgx.py -- <candidate> <reference>
python tools/check_fgx.py <candidate> <reference>        (numpy only; not for .fbx inputs)

An input is one of:
  x.cn6 or folder     CivNexus6 readback of .fgx files (the real converter output)
  x.npz[::Mesh]       arrays from export_arrays.py: what a correct conversion must hold
  x.fbx[::Mesh]       the converter output predicted from the FBX (needs Blender)

Every mesh of the reference is compared with the candidate mesh of the same name.
"""
import sys
from pathlib import Path

import numpy as np

# Pass limits. FGX units are 1/100 of a Blender metre.
MAX_POSITION, MAX_UV, MAX_RECORD_DRIFT = 0.01, 1e-4, 0.05
MAX_NORMAL_MEDIAN, MAX_NORMAL_P99, MAX_NORMAL = 0.01, 0.05, 2.0  # degrees; measured worst corner: 0.72


def refuse(message):
    print(f'FAIL  {message}\nRESULT: FAIL', flush=True)
    sys.exit(1)


def to_fgx_space(v):
    """Blender (x, y, z) to converter (x, z, -y)."""
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)


def load_cn6(path):
    vertices, triangles, names, mode = [], [], [], None
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line in ('vertices', 'triangles', 'materials'):
            mode = line
        elif line.startswith('mesh:'):
            names.append(line[5:].strip('"'))
            mode = None
        elif line == 'end':
            mode = None
        elif mode == 'materials':
            names.append(line.strip('"'))
        elif mode == 'vertices':
            vertices.append([float(x) for x in line.split()[:14]])
        elif mode == 'triangles':
            triangles.append([int(x) for x in line.split()[:3]])
    v, t = np.array(vertices), np.array(triangles).ravel()
    return {names[0]: dict(pos=v[t, 0:3], nrm=v[t, 3:6], uv=v[t, 12:14], records=len(v), names=names[:2])}


def load_npz(path):
    d = np.load(path)

    def mesh(name):
        uvs = d[f'{name}|uvs']
        return dict(pos=to_fgx_space(d[f'{name}|positions'])[d[f'{name}|triangles'].ravel()] * 100,
                    nrm=to_fgx_space(d[f'{name}|normals']), uv=np.stack([uvs[:, 0], 1 - uvs[:, 1]], axis=1),
                    records=None, names=[name, str(d[f'{name}|material'])])

    return {str(name): mesh(str(name)) for name in d['objects']}


def reverse_triangles(mesh):
    """Same mesh with the triangle order reversed; corner order inside each triangle is kept."""
    turned = {k: mesh[k].reshape(-1, 3, mesh[k].shape[1])[::-1].reshape(mesh[k].shape) for k in ('pos', 'nrm', 'uv')}
    return {**mesh, **turned}


def load_fbx(path, wanted):
    """Apply what the SDK converter was measured to do to a Blender-exported, all-triangle mesh."""
    import bpy
    sys.path.append(str(Path(bpy.utils.system_resource('SCRIPTS')) / 'addons_core'))
    from io_scene_fbx import parse_fbx

    root, _ = parse_fbx.parse(str(path))

    def children(element, key):
        return [c for c in element.elems if c.id == key]

    def array(element, key):
        return np.array(children(element, key)[0].props[0])

    objects = children(root, b'Objects')[0]
    by_id = {e.props[0]: e for e in objects.elems}
    label = {i: e.props[1].split(b'\x00')[0].decode() for i, e in by_id.items() if len(e.props) > 1}
    links = [(c.props[1], c.props[2]) for c in children(root, b'Connections')[0].elems if c.props[0] == b'OO']
    geometries = [(child, parent) for child, parent in links
                  if child in by_id and by_id[child].id == b'Geometry' and parent in by_id]
    if wanted:
        geometries = [g for g in geometries if label[g[1]] == wanted]
    if not geometries:
        refuse(f'{path}: no mesh {wanted or ""}')

    def predict(geometry_id, model_id):
        geometry, model = by_id[geometry_id], by_id[model_id]
        node = {p.props[0]: np.array(p.props[4:7], dtype=float)
                for p in children(children(model, b'Properties70')[0], b'P') if p.props[0].startswith(b'Lcl ')}
        move, turn, scale = (node.get(k, np.array(d, dtype=float)) for k, d in
                             ((b'Lcl Translation', (0, 0, 0)), (b'Lcl Rotation', (0, 0, 0)), (b'Lcl Scaling', (1, 1, 1))))
        # Translation is baked into the points; only this rotation and scale were measured.
        if not (np.allclose(turn, (-90, 0, 0), atol=1e-3) and np.allclose(scale, 100)):
            refuse(f'{path}: node rotation {turn} scale {scale} was never measured; no prediction')

        corners = array(geometry, b'PolygonVertexIndex')
        ends = np.flatnonzero(corners < 0)
        sides = np.diff(np.r_[-1, ends])
        if np.any(sides != 3):
            refuse(f'{path}: {int((sides != 3).sum())} faces are not triangles. The converter misreads such a '
                   'mesh (the straight pipeline gave 116,214 vertex records).')
        corners = np.where(corners < 0, -corners - 1, corners)

        def layer(kind, data, index, width):
            element = children(geometry, kind)[0]
            values = array(element, data).reshape(-1, width)
            if children(element, b'ReferenceInformationType')[0].props[0] == b'IndexToDirect':
                values = values[array(element, index)]
            if len(values) != len(corners):
                refuse(f'{path}: {data} is not stored per face corner')
            return values.astype(np.float32).astype(np.float64)

        points = array(geometry, b'Vertices').reshape(-1, 3).astype(np.float32).astype(np.float64)[corners]
        normals = layer(b'LayerElementNormal', b'Normals', b'NormalsIndex', 3)
        uvs = layer(b'LayerElementUV', b'UV', b'UVIndex', 2)
        # One vertex record per distinct (position, normal, uv); predicted the sapling within 1 of 48,502.
        records = len(np.unique(np.hstack([points, normals, uvs]), axis=0))
        materials = [label[child] for child, parent in links
                     if parent == model_id and child in by_id and by_id[child].id == b'Material']
        mesh = dict(pos=to_fgx_space(points) * 100 + move,
                    nrm=np.stack([normals[:, 0], -normals[:, 2], normals[:, 1]], axis=1),
                    uv=np.stack([uvs[:, 0], 1 - uvs[:, 1]], axis=1), records=records,
                    names=[label[model_id], *materials[:1]])
        return reverse_triangles(mesh)  # the converter writes them in reverse order

    return {label[model_id]: predict(geometry_id, model_id) for geometry_id, model_id in geometries}


def load(spec):
    """Meshes by name."""
    path, _, wanted = spec.partition('::')
    suffix = Path(path).suffix.lower()
    if Path(path).is_dir():
        meshes = {name: mesh for file in sorted(Path(path).glob('*.cn6')) for name, mesh in load_cn6(file).items()}
    elif suffix == '.cn6':
        meshes = load_cn6(path)
    elif suffix == '.npz':
        meshes = load_npz(path)
    elif suffix == '.fbx':
        meshes = load_fbx(path, wanted)
    else:
        refuse(f'unknown input type: {spec}')
    if wanted:
        meshes = {name: mesh for name, mesh in meshes.items() if name == wanted}
    if not meshes:
        refuse(f'{spec}: no mesh found')
    return meshes


def outward_share(mesh):
    """Share of corners whose normal is within 90 degrees of the face direction given by the winding."""
    p = mesh['pos'].reshape(-1, 3, 3)
    face = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    length = np.linalg.norm(face, axis=1)
    keep = length > 1e-9
    face = face[keep] / length[keep, None]
    return float((np.einsum('ij,ikj->ik', face, mesh['nrm'].reshape(-1, 3, 3)[keep]) > 0).mean())


def compare(candidate, reference):
    failures = []

    def check(ok, text):
        print(('  ok    ' if ok else '  FAIL  ') + text)
        if not ok:
            failures.append(text)

    a, b = len(candidate['pos']) // 3, len(reference['pos']) // 3
    check(a == b, f'triangles {a:,} (reference {b:,})')
    check(candidate['names'] == reference['names'], f"mesh and material {candidate['names']}")
    if a == b:
        turned = reverse_triangles(candidate)
        if np.abs(turned['pos'] - reference['pos']).max() < np.abs(candidate['pos'] - reference['pos']).max():
            print('  info  triangle order is the reverse of the reference (draw order only)')
            candidate = turned
        position = np.abs(candidate['pos'] - reference['pos']).max()
        check(position < MAX_POSITION, f'position, largest difference {position:.6f} (limit {MAX_POSITION})')
        uv = np.abs(candidate['uv'] - reference['uv']).max()
        check(uv < MAX_UV, f'uv, largest difference {uv:.2e} (limit {MAX_UV:.0e})')
        u, v = candidate['nrm'], reference['nrm']
        lengths = np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1)
        keep = lengths > 0.5
        angle = np.degrees(np.arccos(np.clip((u[keep] * v[keep]).sum(1) / lengths[keep], -1, 1)))
        median, p99 = np.median(angle), np.percentile(angle, 99)
        check(median < MAX_NORMAL_MEDIAN and p99 < MAX_NORMAL_P99 and angle.max() < MAX_NORMAL,
              f'normal angle in degrees: median {median:.4f}, p99 {p99:.4f}, max {angle.max():.3f}, '
              f'zero-length corners skipped {int((~keep).sum())}')
    if candidate['records'] and reference['records']:
        drift = candidate['records'] / reference['records'] - 1
        check(abs(drift) <= MAX_RECORD_DRIFT,
              f"vertex records {candidate['records']:,} (reference {reference['records']:,}, {drift:+.1%})")
    elif candidate['records']:
        print(f"  info  vertex records {candidate['records']:,}")
    print(f'  info  normals agreeing with the winding: {outward_share(candidate):.1%}, '
          f'in the reference {outward_share(reference):.1%}')
    return failures


if __name__ == '__main__':
    arguments = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if len(arguments) != 2:
        raise SystemExit(__doc__)
    print(f'candidate {arguments[0]}\nreference {arguments[1]}')
    candidates, references = load(arguments[0]), load(arguments[1])
    failed = []
    for name, reference in references.items():
        # A single mesh on both sides is compared even if renamed; the name check then reports it.
        alone = len(candidates) == 1 == len(references)
        candidate = next(iter(candidates.values())) if alone else candidates.get(name)
        print(f'== {name}')
        if candidate is None:
            print('  FAIL  not in the candidate')
            failed.append(name)
        else:
            failed += compare(candidate, reference)
    print('RESULT: ' + ('FAIL' if failed else 'PASS'))
    sys.stdout.flush()
    sys.exit(1 if failed else 0)
