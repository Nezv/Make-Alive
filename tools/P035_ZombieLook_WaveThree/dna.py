"""Reads the MetaHuman DNA (v2.5) stored inside a *_DNA.uasset, and evaluates its joint rig in numpy (P318).

Layout: the engine's RigLogicLib/Private/dna/DNA.h. Big-endian; arrays are a u32 count then the items. Coordinates are the
DNA's own (cm, Y up). No Unreal needed. Joints only: blend shapes of a rig that has them are not applied.
"""
import struct
from pathlib import Path

import numpy as np


class Stream:
    def __init__(self, data, pos=0):
        self.d, self.p = data, pos

    def u16(self):
        self.p += 2
        return struct.unpack_from('>H', self.d, self.p - 2)[0]

    def u32(self):
        self.p += 4
        return struct.unpack_from('>I', self.d, self.p - 4)[0]

    def array(self, kind):
        n = self.u32()
        a = np.frombuffer(self.d, kind, n, self.p)
        self.p += n * a.itemsize
        return a.astype(a.dtype.newbyteorder('='))

    def u16s(self):
        return self.array('>u2')

    def u32s(self):
        return self.array('>u4')

    def f32s(self):
        return self.array('>f4')

    def string(self):
        n = self.u32()
        self.p += n
        return self.d[self.p - n:self.p].decode('utf-8')

    def list(self, read):
        return [read() for _ in range(self.u32())]

    def vec3(self):
        return np.stack([self.f32s(), self.f32s(), self.f32s()], 1)


class DNA:
    def __init__(self, path):
        data = Path(path).read_bytes()
        at = data.find(b'DNA\x00\x02')
        assert at >= 0, f'no DNA stream in {path}'
        data = data[at:]
        s = Stream(data, 3)
        self.version = (s.u16(), s.u16())
        assert self.version == (2, 5), f'written for DNA 2.5, this is {self.version}'
        layers = {}
        for _ in range(s.u32()):
            tag, _version, offset, size = s.u32(), s.u32(), s.u32(), s.u32()
            layers[struct.pack('>I', tag).decode('latin1')] = (offset, size)
        self.layers = layers
        self._definition(Stream(data, layers['defn'][0]))
        self._behavior(Stream(data, layers['bhvr'][0]))
        self._geometry(Stream(data, layers['geom'][0]))

    def _definition(self, s):
        for _ in range(4):               # LOD mappings: joints, blend shapes, animated maps, meshes
            s.u16s()
            s.list(s.u16s)
        self.gui_controls = s.list(s.string)
        self.raw_controls = s.list(s.string)
        self.joints = s.list(s.string)
        s.list(s.string)                 # blend shape channels
        s.list(s.string)                 # animated maps
        self.mesh_names = s.list(s.string)
        s.u16s(), s.u16s()               # mesh to blend shape channel
        self.parents = s.u16s()
        self.neutral_t = s.vec3()
        self.neutral_r = s.vec3()        # degrees

    def _behavior(self, s):
        self.psd_count = s.u16()
        for read in (s.u16s, s.u16s, s.f32s, s.f32s, s.f32s, s.f32s):
            read()                       # GUI to raw conditionals: controls are set raw here
        self.psd_rows, self.psd_cols, self.psd_values = s.u16s(), s.u16s(), s.f32s()
        rows, _cols = s.u16(), s.u16()
        self.joint_rows = rows
        self.groups = []
        for _ in range(s.u32()):
            s.u16s()                     # lods
            ins, outs, values = s.u16s(), s.u16s(), s.f32s()
            s.u16s()                     # joint indices
            assert len(values) == len(ins) * len(outs)
            self.groups.append((ins, outs, values.reshape(len(outs), len(ins))))

    def _geometry(self, s):
        self.meshes = {}
        for i in range(s.u32()):
            s.u32()                      # size of this mesh's block
            positions = s.vec3()
            uvs = np.stack([s.f32s(), s.f32s()], 1)
            s.vec3()                     # normals
            layout_pos, layout_uv, _ = s.u32s(), s.u32s(), s.u32s()
            faces = s.list(s.u32s)
            s.u16()                      # max influences
            weights = []
            for _ in range(s.u32()):
                w, j = s.f32s(), s.u16s()
                weights.append((w, j))
            for _ in range(s.u32()):     # blend shape targets
                s.vec3(), s.u32s(), s.u16()
            self.meshes[self.mesh_names[i]] = dict(positions=positions, uvs=uvs, layout_pos=layout_pos,
                                                   layout_uv=layout_uv, faces=faces, weights=weights)

    # ---- evaluation

    def joint_deltas(self, controls):
        """controls: {raw control name: 0..1}. Returns (joints, 9): translation, rotation in degrees, scale deltas."""
        # raw controls, then the correctives, then pose-driver outputs (left at 0: nothing drives them here)
        last = max([len(self.raw_controls) + self.psd_count - 1, int(self.psd_cols.max())]
                   + [int(ins.max()) for ins, _, _ in self.groups if len(ins)])
        inputs = np.zeros(last + 1, np.float64)
        for name, value in controls.items():
            inputs[self.raw_controls.index(name)] = value
        product = {}
        for row, col, value in zip(self.psd_rows, self.psd_cols, self.psd_values):
            product[row] = product.get(row, 1.0) * inputs[col] * value
        for row, value in product.items():
            inputs[row] = min(max(value, 0.0), 1.0)
        out = np.zeros(self.joint_rows)
        for ins, outs, values in self.groups:
            out[outs] += values @ inputs[ins]
        return out.reshape(len(self.joints), -1)

    def worlds(self, deltas=None):
        count = len(self.joints)
        t = self.neutral_t.astype(np.float64).copy()
        local = euler(self.neutral_r)
        scale = np.ones((count, 3))
        if deltas is not None:
            t += deltas[:, 0:3]
            local = local @ euler(deltas[:, 3:6])
            scale += deltas[:, 6:9]
        world = np.zeros((count, 4, 4))
        for j in range(count):           # parents come before their children
            m = np.eye(4)
            m[:3, :3] = local[j] * scale[j]
            m[:3, 3] = t[j]
            parent = int(self.parents[j])
            assert parent <= j
            world[j] = m if parent == j else world[parent] @ m
        return world

    def posed(self, mesh, controls):
        """Positions of a mesh's vertices with the controls applied (linear blend skinning)."""
        m = self.meshes[mesh]
        move = self.worlds(self.joint_deltas(controls)) @ np.linalg.inv(self.worlds())
        p = np.c_[m['positions'], np.ones(len(m['positions']))]
        out = np.zeros((len(p), 3))
        for v, (w, j) in enumerate(m['weights']):
            out[v] = (np.einsum('k,kab,b->a', w, move[j], p[v]))[:3]
        return out


def euler(degrees):
    """(n, 3) XYZ euler angles to (n, 3, 3) matrices, X applied first (Maya's default)."""
    a = np.radians(degrees)
    c, s = np.cos(a), np.sin(a)
    n = len(a)
    x, y, z = np.tile(np.eye(3), (n, 1, 1)), np.tile(np.eye(3), (n, 1, 1)), np.tile(np.eye(3), (n, 1, 1))
    x[:, 1, 1], x[:, 1, 2], x[:, 2, 1], x[:, 2, 2] = c[:, 0], -s[:, 0], s[:, 0], c[:, 0]
    y[:, 0, 0], y[:, 0, 2], y[:, 2, 0], y[:, 2, 2] = c[:, 1], s[:, 1], -s[:, 1], c[:, 1]
    z[:, 0, 0], z[:, 0, 1], z[:, 1, 0], z[:, 1, 1] = c[:, 2], -s[:, 2], s[:, 2], c[:, 2]
    return z @ y @ x
