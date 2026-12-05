"""Restore a pinned ZIP and run existing exact terrain survey without Blender.
Run inside an authorized private workspace. Never upload the report or archive publicly.
"""
import argparse
import hashlib
import io
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from terrain_exact import exact_survey


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def run(args):
    parts = [Path(p).resolve() for p in args.parts]
    output = Path(args.output).resolve()
    blueprint = Path(args.blueprint).resolve()
    if len(set(parts)) != len(parts) or output.exists() or output in [*parts, blueprint]:
        raise ValueError('duplicate parts or unsafe output')
    if digest(blueprint) != args.blueprint_sha256:
        raise ValueError('blueprint SHA mismatch')
    if len(set(args.ground)) != len(args.ground):
        raise ValueError('duplicate ground names')
    with tempfile.TemporaryDirectory(prefix='rld_restore_') as tmp:
        archive = Path(tmp) / 'pinned.zip'
        with archive.open('xb') as out:
            for part in parts:
                with part.open('rb') as f:
                    shutil.copyfileobj(f, out, 1024 * 1024)
        if digest(archive) != args.archive_sha256:
            raise ValueError('archive SHA mismatch')
        with zipfile.ZipFile(archive) as z:
            if len(set(z.namelist())) != len(z.namelist()) or z.testzip() is not None:
                raise ValueError('duplicate ZIP members or CRC failure')
            raw = z.read(args.member)
    if raw[:4] != b'glTF' or int.from_bytes(raw[4:8], 'little') != 2 or int.from_bytes(raw[8:12], 'little') != len(raw):
        raise ValueError('invalid GLB header')
    glb_sha = hashlib.sha256(raw).hexdigest()
    scene = trimesh.load_scene(io.BytesIO(raw), file_type='glb', process=False)
    meshes, info = {}, {}
    for name in args.ground:
        if name not in scene.graph.nodes_geometry:
            raise ValueError('ground node missing: ' + name)
        transform, geometry = scene.graph.get(name)
        obj = scene.geometry[geometry]
        if not isinstance(obj, trimesh.Trimesh):
            raise ValueError('ground node is not a mesh')
        verts = trimesh.transform_points(obj.vertices, transform)
        # Explicit glTF +Y up / -Z north to provisional +Z up / +Y north.
        verts = verts[:, [0, 2, 1]] * [1, -1, 1]
        tris = verts[obj.faces]
        if not len(tris) or not np.isfinite(tris).all():
            raise ValueError('invalid ground triangles')
        meshes[name] = tris
        info[name] = dict(triangles=len(tris), bounds=[tris.min(axis=(0,1)).tolist(), tris.max(axis=(0,1)).tolist()])
    zones = json.loads(blueprint.read_text())['reservations']
    if not zones or len({z['id'] for z in zones}) != len(zones):
        raise ValueError('empty or duplicate zone IDs')
    reports = {z['id']: exact_survey(meshes, z['bounds']) for z in zones}
    if digest(blueprint) != args.blueprint_sha256:
        raise ValueError('blueprint changed')
    eligible = all(z['volume_eligible'] for z in reports.values())
    result = dict(status='PROVISIONAL_GLTF_SURVEY_ONLY', archive_sha256=args.archive_sha256,
                  glb_sha256=glb_sha, blueprint_sha256=args.blueprint_sha256,
                  frame=args.frame, ground=info, zones=reports, all_zones_eligible=eligible,
                  limitations=['GLB only; native source equivalence not established',
                               'exact planar mesh coverage/volume, not collision or placement QA',
                               'no geometry edits or adoption'])
    with output.open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
    return 0 if eligible else 2


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--parts', nargs='+', required=True, help='exact archive part paths in manifest order')
    for key in ('archive-sha256', 'member', 'blueprint', 'blueprint-sha256', 'output'):
        p.add_argument('--'+key, required=True)
    p.add_argument('--ground', nargs='+', required=True)
    p.add_argument('--frame', choices=['gltf-y-up-minus-z-north'], required=True)
    raise SystemExit(run(p.parse_args()))
