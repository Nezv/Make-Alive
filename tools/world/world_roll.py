"""P271: the world roll - a seeded top-level world builder with an HTML preview.

    python tools/world/world_roll.py --seeds 1-10 --check
    python tools/world/world_roll.py --seeds 3 --rules tools/world/world_rules.json --out library/gated/world_roll

Plain Python 3.12, standard library only. Deterministic: every subsystem draws
from its own random.Random(int seed stream), candidate lists are always walked
in sorted cell order, and no decision ever depends on set/dict iteration order.

Writes one JSON per seed (grid, height, rivers, lakes, coast, forest,
settlements with districts as cell sets, farms, POIs, roads, summary,
clamped rules) plus one self-contained offline HTML preview
(world_roll.html) in the style of tools/hair/hair_gallery.html.
Nothing in the game reads this yet; it is the isolated top level Nez asked for.
Coordinates: x east in metres from the west edge, y south in metres from the
north edge. North is up in the preview. Cell index = row * cols + col.
"""
import argparse
import heapq
import json
import math
import random
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
INF = 10 ** 9
NEIGH4 = [(1, 0), (-1, 0), (0, 1), (0, -1)]
NEIGH8 = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]

NAME_STARTS = ["Al", "Bel", "Bran", "Cal", "Cor", "Dal", "El", "Fen", "Gar", "Hal", "Kel",
               "Lan", "Mar", "Nor", "Pel", "Ral", "Sel", "Tor", "Val", "Wen", "Ash", "Bren"]
NAME_MIDS = ["a", "e", "i", "o", "an", "en", "or", "il", "ur", "al", "er", "ia"]
NAME_ENDS = ["wick", "ford", "ton", "ham", "ley", "shaw", "brook", "field", "crest",
             "haven", "mouth", "stead", "by", "thorpe", "gate", "mere", "holme"]


# ------------------------------------------------------------------ small helpers

def stream(seed, salt):
    """One independent deterministic RNG stream per subsystem/seed."""
    return random.Random(((seed + 1) * 1000003 + salt * 2654435761) & 0xFFFFFFFF)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def r2(v):
    return round(float(v), 2) + 0.0


def idx_of(col, row, cols):
    return row * cols + col


def col_row(idx, cols):
    return idx % cols, idx // cols


def cell_centre(idx, cols, cell_m):
    c, r = col_row(idx, cols)
    return [int((c + 0.5) * cell_m), int((r + 0.5) * cell_m)]


def dist_cells(a, b, cols):
    ac, ar = col_row(a, cols)
    bc, br = col_row(b, cols)
    return math.hypot(ac - bc, ar - br)


def neighbours4(idx, cols, rows):
    c, r = col_row(idx, cols)
    out = []
    for dc, dr in NEIGH4:
        nc, nr = c + dc, r + dr
        if 0 <= nc < cols and 0 <= nr < rows:
            out.append(idx_of(nc, nr, cols))
    return out


def neighbours8(idx, cols, rows):
    c, r = col_row(idx, cols)
    out = []
    for dc, dr in NEIGH8:
        nc, nr = c + dc, r + dr
        if 0 <= nc < cols and 0 <= nr < rows:
            out.append(idx_of(nc, nr, cols))
    return out


def bfs_dist(sources, cols, rows, passable=None):
    """4-neighbour cell distance from any source. Deterministic order."""
    dist = [INF] * (cols * rows)
    q = deque()
    for s in sorted(sources):
        if passable is None or passable[s]:
            if dist[s] > 0:
                dist[s] = 0
                q.append(s)
    while q:
        cur = q.popleft()
        for nb in neighbours4(cur, cols, rows):
            if dist[nb] == INF and (passable is None or passable[nb]):
                dist[nb] = dist[cur] + 1
                q.append(nb)
    return dist


def percentile(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    i = min(len(sorted_vals) - 1, max(0, int(q * len(sorted_vals))))
    return float(sorted_vals[i])


def prefix_sums(flags, cols, rows):
    """(rows+1) x (cols+1) prefix sums over a boolean grid, for rectangle queries."""
    ps = [[0] * (cols + 1) for _ in range(rows + 1)]
    for r in range(rows):
        run = 0
        base = r * cols
        for c in range(cols):
            run += 1 if flags[base + c] else 0
            ps[r + 1][c + 1] = ps[r][c + 1] + run
    return ps


def rect_sum(ps, c0, r0, c1, r1):
    return ps[r1 + 1][c1 + 1] - ps[r0][c1 + 1] - ps[r1 + 1][c0] + ps[r0][c0]


def simplify_polyline(points):
    """Drop collinear intermediate points (cell-step paths -> corner points)."""
    if len(points) <= 2:
        return points
    out = [points[0]]
    for i in range(1, len(points) - 1):
        ax, ay = points[i - 1]
        bx, by = points[i]
        cx, cy = points[i + 1]
        if (bx - ax) * (cy - by) != (by - ay) * (cx - bx):
            out.append(points[i])
    out.append(points[-1])
    return out


def make_name(rng, taken):
    """Plain invented English-sounding place name from syllables."""
    for _ in range(40):
        name = rng.choice(NAME_STARTS) + rng.choice(NAME_MIDS) + rng.choice(NAME_ENDS)
        if name not in taken:
            taken.add(name)
            return name
    name = rng.choice(NAME_STARTS) + rng.choice(NAME_ENDS) + str(rng.randint(2, 9))
    taken.add(name)
    return name


# ------------------------------------------------------------------ value noise

class ValueNoise:
    """Seeded bilinear value noise over a lattice, smoothstep interpolated."""

    def __init__(self, rng, gx, gy):
        self.gx, self.gy = gx, gy
        self.grid = [[rng.random() for _ in range(gx)] for _ in range(gy)]

    def sample(self, u, v):
        x = clamp(u, 0.0, 1.0) * (self.gx - 1)
        y = clamp(v, 0.0, 1.0) * (self.gy - 1)
        x0, y0 = int(math.floor(x)), int(math.floor(y))
        x1, y1 = min(x0 + 1, self.gx - 1), min(y0 + 1, self.gy - 1)
        fx, fy = x - x0, y - y0
        sx = fx * fx * (3.0 - 2.0 * fx)
        sy = fy * fy * (3.0 - 2.0 * fy)
        a = self.grid[y0][x0] * (1 - sx) + self.grid[y0][x1] * sx
        b = self.grid[y1][x0] * (1 - sx) + self.grid[y1][x1] * sx
        return a * (1 - sy) + b * sy


# ------------------------------------------------------------------ terrain + sea

def build_heights(seed, cols, rows, rules, rng):
    """Float height field before sea/lake carving. Returns (heights, info)."""
    terr = rules["terrain"]
    octaves = []
    total_amp = 0.0
    for i, oc in enumerate([o for o in terr["octaves"] if isinstance(o, dict)]):
        n = stream(seed, 100 + i)
        cells = int(oc["cells"])
        octaves.append((ValueNoise(n, cells, cells), float(oc["amp"])))
        total_amp += float(oc["amp"]) or 1.0
    ridge = ValueNoise(stream(seed, 140), 25, 25)
    hills_n = ValueNoise(stream(seed, 141), 13, 13)
    base_lo, base_hi = [float(v) for v in terr["base_height_m"]]
    hill_max = rng.uniform(float(terr["hill_height_m"][0]), float(terr["hill_height_m"][1]))
    mountains = {"present": False, "side": None, "extent": 0.0, "height_m": 0.0}
    side = extent = mheight = 0.0
    if rng.random() < float(terr["mountain_chance"]):
        mountains["present"] = True
        side = rng.choice(list(terr["mountain_side"]))
        extent = rng.uniform(float(terr["mountain_extent"][0]), float(terr["mountain_extent"][1]))
        mheight = rng.uniform(float(terr["mountain_height_m"][0]), float(terr["mountain_height_m"][1]))
        mountains.update(side=side, extent=r2(extent), height_m=r2(mheight))

    def ramp(u, v):
        if not mountains["present"]:
            return 0.0
        p = {"E": u, "W": 1 - u, "S": v, "N": 1 - v,
             "NE": (u + (1 - v)) / 2, "NW": ((1 - u) + (1 - v)) / 2,
             "SE": (u + v) / 2, "SW": ((1 - u) + v) / 2}[side]
        t = clamp((p - (1 - extent)) / max(extent, 1e-6), 0.0, 1.0)
        smooth = t * t * (3 - 2 * t)
        return mheight * smooth * (0.65 + 0.5 * ridge.sample(u, v))

    heights = []
    for r in range(rows):
        v = r / max(rows - 1, 1)
        for c in range(cols):
            u = c / max(cols - 1, 1)
            noise = sum(n.sample(u, v) * a for n, a in octaves) / total_amp
            h = base_lo + noise * (base_hi - base_lo)
            h += (hills_n.sample(u, v) ** 2) * hill_max
            h += ramp(u, v)
            heights.append(h)
    return heights, mountains


def build_sea(seed, cols, rows, rules, rng, cell_m):
    """Sea mask from up to 2 edges with wiggly depth profiles + beach segments."""
    water = rules["water"]
    sea = [False] * (cols * rows)
    edges = []
    profiles = {}
    if rng.random() < float(water["sea_chance"]):
        canon = ["north", "south", "west", "east"]
        k = rng.randint(int(water["sea_edge_count"][0]), int(water["sea_edge_count"][1]))
        k = min(k, 2, len(canon))
        chosen = rng.sample(canon, k)
        edges = [e for e in canon if e in chosen]
        rough = float(water["coastline_roughness"])
        seg_cells = max(8, int(28 - rough * 18))
        for edge in edges:
            dim = cols if edge in ("north", "south") else rows
            base_depth = rng.uniform(float(water["sea_depth_km"][0]), float(water["sea_depth_km"][1])) * 1000.0 / cell_m
            nseg = max(2, int(math.ceil(dim / seg_cells)))
            seg_depths = [base_depth * rng.uniform(0.55, 1.45) for _ in range(nseg)]
            for _ in range(2):
                seg_depths = [seg_depths[i] * 0.5 + (seg_depths[max(i - 1, 0)] + seg_depths[min(i + 1, nseg - 1)]) * 0.25
                              for i in range(nseg)]
            beach_segs = [rng.random() < float(water["beach_chance"]) for _ in range(nseg)]
            profiles[edge] = (seg_depths, beach_segs, seg_cells)

            def depth_at(along, sd=seg_depths, sc=seg_cells, dim=dim):
                pos = (along + 0.5) / sc - 0.5
                i0 = int(math.floor(pos))
                frac = pos - i0
                i0c = clamp(i0, 0, len(sd) - 1)
                i1c = clamp(i0 + 1, 0, len(sd) - 1)
                if i0c == i1c:
                    return sd[int(i0c)]
                return sd[int(i0c)] * (1 - frac) + sd[int(i1c)] * frac

            for r in range(rows):
                for c in range(cols):
                    if edge == "west":
                        d, along = c, r
                    elif edge == "east":
                        d, along = cols - 1 - c, r
                    elif edge == "north":
                        d, along = r, c
                    else:
                        d, along = rows - 1 - r, c
                    if d < depth_at(along):
                        sea[idx_of(c, r, cols)] = True
    beach = [False] * (cols * rows)
    # Beach segments only mark coast cells on that edge's side of the map.
    coast = [False] * (cols * rows)
    for i in range(cols * rows):
        if sea[i]:
            continue
        is_coast = any(sea[nb] for nb in neighbours4(i, cols, rows))
        coast[i] = is_coast
        if not is_coast:
            continue
        c, r = col_row(i, cols)
        for edge in edges:
            seg_depths, beach_segs, seg_cells = profiles[edge]
            on_edge = ((edge == "west" and c < len(seg_depths) * seg_cells) or
                       (edge == "east" and c >= cols - len(seg_depths) * seg_cells) or
                       (edge == "north" and r < len(seg_depths) * seg_cells) or
                       (edge == "south" and r >= rows - len(seg_depths) * seg_cells))
            if not on_edge:
                continue
            along = c if edge in ("north", "south") else r
            seg = min(int(along / seg_cells), len(beach_segs) - 1)
            if beach_segs[seg]:
                beach[i] = True
    return sea, coast, beach, edges


def build_lakes(seed, cols, rows, rules, rng, sea, heights, cell_m, clamped):
    water = rules["water"]
    lake = [False] * (cols * rows)
    want = rng.randint(int(water["lake_count"][0]), int(water["lake_count"][1]))
    lakes = []
    land_sorted = sorted((i for i in range(cols * rows) if not sea[i]))
    for _ in range(want):
        area = rng.uniform(float(water["lake_area_km2"][0]), float(water["lake_area_km2"][1]))
        aspect = rng.uniform(0.6, 1.4)
        rx = clamp(math.sqrt(area * 1e6 / math.pi / aspect) / cell_m, 1.5, 9.0)
        ry = clamp(rx * aspect, 1.5, 9.0)
        sector_factors = [rng.uniform(0.72, 1.28) for _ in range(12)]
        order = list(land_sorted)
        rng.shuffle(order)
        placed = None
        for centre in order[:1200]:
            cc, cr = col_row(centre, cols)
            if not (3 <= cc < cols - 3 and 3 <= cr < rows - 3):
                continue
            cells = []
            ok = True
            reach_c = int(math.ceil(rx * 1.3)) + 1
            reach_r = int(math.ceil(ry * 1.3)) + 1
            for r in range(cr - reach_r, cr + reach_r + 1):
                for c in range(cc - reach_c, cc + reach_c + 1):
                    ang = (math.atan2(r - cr, c - cc) + math.pi) / (2 * math.pi)
                    sector = int(ang * len(sector_factors)) % len(sector_factors)
                    if math.sqrt(((c - cc) / rx) ** 2 + ((r - cr) / ry) ** 2) <= sector_factors[sector]:
                        if not (0 <= c < cols and 0 <= r < rows):
                            ok = False
                            break
                        j = idx_of(c, r, cols)
                        if sea[j] or lake[j]:
                            ok = False
                            break
                        cells.append(j)
                if not ok:
                    break
            if ok and len(cells) >= 3:
                placed = (centre, cells)
                break
        if placed is None:
            continue
        centre, cells = placed
        for j in cells:
            lake[j] = True
            heights[j] = -2.0
        lakes.append({"centre_cell": centre, "cells": sorted(cells)})
    if len(lakes) < want:
        clamped.append("lake: placed %d of %d rolled" % (len(lakes), want))
    return lake, lakes


# ------------------------------------------------------------------ rivers

def priority_flood(heights, sea, lake, cols, rows):
    n = cols * rows
    filled = [float("inf")] * n
    parent = [-1] * n
    heap = []
    # With a sea, rivers drain to sea or a lake only: land-edge cells are NOT sinks,
    # or most rivers would simply fall off the nearest map edge (seen in P271 v1 stats:
    # 17 of 26 rivers ended at an edge, several under 1 km long). Sea-less maps
    # keep edge sinks so their rivers still have somewhere to go.
    any_sea = any(sea)
    for i in range(n):
        c, r = col_row(i, cols)
        on_edge = c in (0, cols - 1) or r in (0, rows - 1)
        sink = sea[i] or lake[i] or (on_edge and not any_sea)
        if sink:
            filled[i] = heights[i]
            heapq.heappush(heap, (filled[i], i))
    seen = [filled[i] < float("inf") for i in range(n)]
    while heap:
        f, cur = heapq.heappop(heap)
        if f != filled[cur]:
            continue
        for nb in neighbours4(cur, cols, rows):
            if not seen[nb]:
                seen[nb] = True
                filled[nb] = max(heights[nb], f + 0.05)
                parent[nb] = cur
                heapq.heappush(heap, (filled[nb], nb))
    return filled, parent


def mouth_of(cell, sea, lake, cols, rows):
    if sea[cell]:
        return "sea"
    if lake[cell]:
        return "lake"
    return "edge"


def walk_river(source, filled, parent, sea, lake, cols, rows, rng, meander, blocked):
    """Downhill walk with meander noise; falls back to flood-parent path."""

    any_sea = any(sea)

    def is_sink(i):
        c, r = col_row(i, cols)
        return sea[i] or lake[i] or (not any_sea and (c in (0, cols - 1) or r in (0, rows - 1)))

    path = [source]
    visited = {source}
    cur = source
    ok = False
    for _ in range(1500):
        if is_sink(cur):
            ok = True
            break
        cands = []
        for nb in neighbours8(cur, cols, rows):
            if nb in visited or nb in blocked:
                continue
            cands.append((filled[nb] + rng.uniform(0.0, meander), filled[nb], nb))
        nxt = None
        if cands:
            cands.sort()
            if cands[0][1] < filled[cur] - 1e-9:
                nxt = cands[0][2]
        if nxt is None:
            p = parent[cur]
            if p < 0 or p in visited or p in blocked:
                break
            nxt = p
        path.append(nxt)
        visited.add(nxt)
        cur = nxt
    if not ok or len(path) < 10:
        # Deterministic fallback: follow flood parents all the way to a sink.
        # (Paths under ~10 cells are stubs from a source beside its sink; retry elsewhere.)
        path = [source]
        cur = source
        ok = False
        for _ in range(3000):
            if is_sink(cur):
                ok = True
                break
            p = parent[cur]
            if p < 0 or p in blocked or p in path:
                break
            path.append(p)
            cur = p
        if not ok or len(path) < 10:
            return None
    return path


def build_rivers(seed, cols, rows, rules, rng, heights, filled, parent, sea, lake, water_kind, clamped):
    wr = rules["water"]
    want = rng.randint(int(wr["river_count"][0]), int(wr["river_count"][1]))
    dry = [i for i in range(cols * rows) if water_kind[i] == "."]
    if not dry:
        if want:
            clamped.append("river: no dry land for sources")
        return [], set()
    thresh = percentile(sorted(heights[i] for i in dry), 0.65)
    sources = [i for i in dry if heights[i] >= thresh]
    rng.shuffle(sources)
    seeded = []
    used_sources = []
    river_cells_all = set()
    for _ in range(want):
        placed = None
        for source in sources:
            if any(dist_cells(source, s, cols) < 6 for s in used_sources):
                continue
            if source in river_cells_all:
                continue
            meander = rng.uniform(float(wr["river_meander_m"][0]), float(wr["river_meander_m"][1]))
            path = walk_river(source, filled, parent, sea, lake, cols, rows, rng, meander, river_cells_all)
            if path is None:
                continue
            placed = (source, path)
            break
        if placed is None:
            break
        source, path = placed
        used_sources.append(source)
        body = []
        for cell in path:
            if sea[cell] or lake[cell]:
                continue
            body.append(cell)
            water_kind[cell] = "R"
            river_cells_all.add(cell)
        w0 = rng.uniform(float(wr["river_width_m"][0]), float(wr["river_width_m"][1]))
        seeded.append({"path": path, "cells": body, "width_m": w0,
                       "width_downstream_m": w0 * rng.uniform(1.1, 1.5),
                       "mouth": mouth_of(path[-1], sea, lake, cols, rows) if path else "edge",
                       "source_cell": source})
    if len(seeded) < want:
        clamped.append("river: placed %d of %d rolled" % (len(seeded), want))
    return seeded, river_cells_all


# ------------------------------------------------------------------ forest

def build_forest(seed, cols, rows, rules, rng, heights, water_kind):
    terr = rules["terrain"]
    fcfg = terr["forest"]
    noise = ValueNoise(stream(seed, 220), 17, 17)
    bands = sorted(fcfg["by_height"], key=lambda b: float(b["max_m"]))
    forest = [False] * (cols * rows)
    strength = float(fcfg["cluster_strength"])
    for i in range(cols * rows):
        if water_kind[i] != ".":
            continue
        c, r = col_row(i, cols)
        h = heights[i]
        chance = bands[-1]["chance"]
        for b in bands:
            if h <= float(b["max_m"]):
                chance = float(b["chance"])
                break
        u, v = c / max(cols - 1, 1), r / max(rows - 1, 1)
        spatial = noise.sample(u, v)
        # Clump into stands: dense where the coarse field is high, sparse where low.
        # Average multiplier is ~1.0 (spatial averages ~0.5), so band coverage holds.
        multiplier = clamp(0.25 + 1.5 * spatial, 0.15, 1.9)
        p = clamp(chance * multiplier + (spatial - 0.5) * strength * 0.4, 0.0, 0.92)
        if any(water_kind[nb] == "S" for nb in neighbours4(i, cols, rows)):
            p *= 0.35
        forest[i] = rng.random() < p
    return forest


# ------------------------------------------------------------------ settlements

def largest_component(cols, rows, passable):
    seen = [False] * (cols * rows)
    best = []
    for start in range(cols * rows):
        if seen[start] or not passable[start]:
            continue
        comp = []
        q = deque([start])
        seen[start] = True
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nb in neighbours4(cur, cols, rows):
                if passable[nb] and not seen[nb]:
                    seen[nb] = True
                    q.append(nb)
        comp.sort()
        if len(comp) > len(best):
            best = comp
    return set(best)


def footprint(centre, radius_cells, sector_factors, cols, rows, dry):
    """Irregular disc of cells. Returns (cells, inbounds_geometric_count)."""
    cc, cr = col_row(centre, cols)
    reach = int(math.ceil(radius_cells * 1.3)) + 1
    cells = []
    geom = 0
    for r in range(cr - reach, cr + reach + 1):
        for c in range(cc - reach, cc + reach + 1):
            dx, dy = c - cc, r - cr
            d = math.hypot(dx, dy)
            ang = (math.atan2(dy, dx) + math.pi) / (2 * math.pi)
            sector = int(ang * len(sector_factors)) % len(sector_factors)
            if d <= radius_cells * sector_factors[sector]:
                geom += 1
                if 0 <= c < cols and 0 <= r < rows:
                    j = idx_of(c, r, cols)
                    if dry[j]:
                        cells.append(j)
    cells.sort()
    return cells, geom


def place_settlements(seed, cols, rows, rules, rng, heights, water_kind, dist_sea, dist_river,
                      allowed, slopes, forest, cell_m, clamped):
    scfg = rules["settlements"]
    types = [(name, cfg) for name, cfg in scfg["types"].items()
             if isinstance(cfg, dict) and not name.startswith("_")]
    type_order = {name: i for i, (name, _) in enumerate(types)}
    cfg_of = dict(types)
    river_buffer = float(scfg.get("river_buffer_m", 200))
    max_land_h = max([heights[i] for i in allowed], default=1.0)
    min_land_h = min([heights[i] for i in allowed], default=0.0)
    span_h = max(max_land_h - min_land_h, 1.0)
    edge_dist = [min(col_row(i, cols)[0], col_row(i, cols)[1],
                     cols - 1 - col_row(i, cols)[0], rows - 1 - col_row(i, cols)[1]) * cell_m
                 for i in range(cols * rows)]
    centre_c, centre_r = cols / 2.0, rows / 2.0

    def needs_ok(name, cell, relaxed):
        cfg = cfg_of[name]
        for need in cfg.get("needs", []):
            if need == "coast":
                limit = 250.0 * (1.6 if relaxed else 1.0)
                if dist_sea[cell] * cell_m > limit:
                    return False
            elif need == "river":
                limit = river_buffer * (1.6 if relaxed else 1.0)
                if dist_river[cell] * cell_m > limit:
                    return False
            elif need == "high_ground":
                mh = float(cfg.get("min_height_m", 180)) * (0.75 if relaxed else 1.0)
                if heights[cell] < mh:
                    return False
        return True

    def eligible(prefix_name):
        cfg = cfg_of[prefix_name]
        for need in cfg.get("needs", []):
            if need == "bigger_town":
                continue
            found = False
            for i in allowed:
                if water_kind[i] != ".":
                    continue
                if need == "coast" and dist_sea[i] * cell_m <= 250:
                    found = True
                    break
                if need == "river" and dist_river[i] * cell_m <= river_buffer:
                    found = True
                    break
                if need == "high_ground" and heights[i] >= float(cfg.get("min_height_m", 180)):
                    found = True
                    break
            if not found:
                return False
        return True

    elig = {name: eligible(name) for name, _ in types}
    total_want = rng.randint(int(scfg["total_count"][0]), int(scfg["total_count"][1]))
    planned = []  # (type, area, seq)
    counts = {name: 0 for name, _ in types}
    seq = 0
    if rng.random() < float(scfg["large_city_chance"]):
        if elig.get("port_city") and counts.get("port_city", 0) < int(cfg_of["port_city"]["count"][1]):
            area = rng.uniform(*[float(v) for v in cfg_of["port_city"]["area_km2"]])
            planned.append(("port_city", area, seq)); seq += 1
            counts["port_city"] += 1
        else:
            clamped.append("port_city: large-city roll clamped (no coast, or cap reached)")
    guard = 0
    while len(planned) < total_want and guard < 200:
        guard += 1
        pool = []
        for name, cfg in types:
            if counts[name] >= int(cfg["count"][1]):
                continue
            if name == "port_city" and counts[name] >= int(scfg["max_large_cities"]):
                continue
            if "bigger_town" in cfg.get("needs", []) and total_want < 3:
                continue
            if not elig[name]:
                continue
            pool.append(name)
        if not pool:
            break
        pick = rng.choices(pool, weights=[float(cfg_of[n]["weight"]) for n in pool])[0]
        area = rng.uniform(*[float(v) for v in cfg_of[pick]["area_km2"]])
        planned.append((pick, area, seq)); seq += 1
        counts[pick] += 1
    if len(planned) < int(scfg["total_count"][0]):
        clamped.append("settlements.total: planned %d below minimum %d (eligible pool exhausted)"
                       % (len(planned), int(scfg["total_count"][0])))

    def placement_order(item):
        name, area, s = item
        needs = cfg_of[name].get("needs", [])
        is_sub = 1 if "bigger_town" in needs else 0
        # Scarce-site types (coast, river, high ground) claim ground before unconstrained
        # types, or an industrial town can squat on the only river bend a river_town needs.
        scarce = 0 if (needs and not is_sub) else 1
        return (is_sub, scarce, -area, type_order[name], s)

    planned.sort(key=placement_order)
    name_rng = stream(seed, 330)
    taken_names = set()
    placed = []

    def score_cell(name, cell, new_radius_m, suburb_ctx):
        cfg = cfg_of[name]
        c, r = col_row(cell, cols)
        hnorm = (heights[cell] - min_land_h) / span_h
        vals = {
            "coast": 1.0 if any(water_kind[nb] == "S" for nb in neighbours4(cell, cols, rows)) else 0.0,
            "near_sea": 1.0 - min(dist_sea[cell] * cell_m / 3000.0, 1.0),
            "near_river": 1.0 - min(dist_river[cell] * cell_m / 2000.0, 1.0),
            "flat": 1.0 - min(slopes[cell] / 40.0, 1.0),
            "high_ground": hnorm,
            "low_height": 1.0 - hnorm,
            "near_edge": 1.0 - min(edge_dist[cell] / 2000.0, 1.0),
            "central": 1.0 - min(math.hypot(c - centre_c, r - centre_r) * cell_m / (0.5 * math.hypot(cols, rows) * cell_m), 1.0),
            "low_forest": 0.0 if forest[cell] else 1.0,
        }
        s = 0.0
        for key, w in cfg.get("prefer", {}).items():
            if key in vals:
                s += float(w) * vals[key]
        if suburb_ctx is not None:
            big, gap_centre, span = suburb_ctx
            s += 1.5 * (1.0 - clamp((gap_centre - (big["_radius_m"] + new_radius_m)) / max(span, 1.0), 0.0, 1.0))
        return s

    for name, area_target, pseq in planned:
        cfg = cfg_of[name]
        radius_m = math.sqrt(area_target * 1e6 / math.pi)
        radius_cells = radius_m / cell_m
        is_suburb = "bigger_town" in cfg.get("needs", [])
        sector_factors = [rng.uniform(0.78, 1.22) for _ in range(12)]
        expected = math.pi * radius_cells * radius_cells
        coastal_type = "coast" in cfg.get("needs", [])
        base_ratio = 0.45 if coastal_type else 0.72
        configs = []
        if is_suburb:
            configs = [(0, 1.0, base_ratio), (0, 1.8, base_ratio), (1, 1.8, base_ratio - 0.15)]
        else:
            configs = [(0, 1.0, base_ratio), (1, 1.0, base_ratio - 0.1), (1, 1.0, 0.35)]
        chosen = None
        for ci, (relaxed, gap_scale, ratio) in enumerate(configs):
            # Score every spacing-valid candidate, best first.
            scored = []
            for cell in sorted(allowed):
                if water_kind[cell] != ".":
                    continue
                if not needs_ok(name, cell, bool(relaxed)):
                    continue
                suburb_ctx = None
                ok = True
                if is_suburb:
                    best_ctx = None
                    gap_min = float(scfg.get("suburb_min_gap_m", 100))
                    gap_max = float(scfg.get("suburb_max_gap_m", 1200)) * gap_scale
                    for big in placed:
                        if big["_area_target"] <= area_target * 1.4:
                            continue
                        d = dist_cells(cell, big["_centre_cell"], cols) * cell_m
                        lo = big["_radius_m"] + radius_m + gap_min
                        hi = big["_radius_m"] + radius_m + gap_max
                        if lo <= d <= hi:
                            best_ctx = (big, d, gap_max - gap_min)
                    if best_ctx is None:
                        continue
                    suburb_ctx = best_ctx
                else:
                    for other in placed:
                        d = dist_cells(cell, other["_centre_cell"], cols) * cell_m
                        need = (other["_radius_m"] + radius_m) * float(scfg["min_separation_factor"]) + float(scfg["min_centre_gap_m"])
                        if d < need:
                            ok = False
                            break
                    if not ok:
                        continue
                for other in placed:
                    if is_suburb and suburb_ctx is not None and other is suburb_ctx[0]:
                        continue
                    if dist_cells(cell, other["_centre_cell"], cols) * cell_m < (other["_radius_m"] + radius_m) * 0.9:
                        ok = False
                        break
                if not ok:
                    continue
                scored.append((-(score_cell(name, cell, radius_m, suburb_ctx) + rng.uniform(0.0, 0.05)), cell))
            scored.sort()
            for _neg, cand in scored[:400]:
                cells, geom = footprint(cand, radius_cells, sector_factors, cols, rows,
                                        [water_kind[i] == "." for i in range(cols * rows)])
                if geom <= 0:
                    continue
                land_ratio = len(cells) / geom
                if land_ratio >= ratio and len(cells) >= max(5, int(expected * 0.25)):
                    chosen = (cand, cells, ci)
                    break
            if chosen:
                break
        if chosen is None:
            clamped.append("%s: no site passed site rules (planned area %.2f km2)" % (name, area_target))
            continue
        centre_cell, cells, ci_used = chosen
        if ci_used > 0:
            clamped.append("%s: site rules relaxed to place %s" % (name, "suburb annulus" if is_suburb else "needs/footprint"))
        sname = make_name(name_rng, taken_names)
        actual_area = len(cells) * cell_m * cell_m / 1e6
        rec = {
            "id": "s%02d" % (len(placed) + 1), "name": sname, "type": name,
            "_centre_cell": centre_cell, "_cells": cells,
            "_area_target": area_target, "_area_actual": actual_area,
            "_radius_m": radius_m, "_pseq": pseq,
            "centre": cell_centre(centre_cell, cols, cell_m),
        }
        placed.append(rec)
    # Largest settlement wins the highway.
    if placed:
        placed_sorted = sorted(placed, key=lambda s: (-s["_area_actual"], s["_centre_cell"]))
        for s in placed:
            s["_is_largest"] = s is placed_sorted[0]
            s["_rank"] = placed_sorted.index(s)
    return placed


# ------------------------------------------------------------------ districts

def sample_shares(rng, mix_items):
    vals = []
    for _name, (lo, hi) in mix_items:
        vals.append(rng.uniform(float(lo), float(hi)))
    total = sum(vals) or 1.0
    vals = [v / total * 100.0 for v in vals]
    for _ in range(40):
        vals = [clamp(v, float(lo), float(hi)) for v, (_n, (lo, hi)) in zip(vals, mix_items)]
        diff = 100.0 - sum(vals)
        if abs(diff) < 1e-9:
            break
        order = list(range(len(vals)))
        rng.shuffle(order)
        for i in order:
            if abs(diff) < 1e-9:
                break
            lo, hi = [float(v) for v in mix_items[i][1]]
            if diff > 0:
                take = min(hi - vals[i], diff)
                vals[i] += take
                diff -= take
            else:
                take = min(vals[i] - lo, -diff)
                vals[i] -= take
                diff += take
    return vals


def assign_districts(seed, placed, rules, cols, rows, dist_sea, forest, river_cells, cell_m, clamped):
    mixes = rules["settlements"]["districts"]
    for si, s in enumerate(placed):
        rng = stream(seed, 400 + si)
        mix = mixes.get(s["type"], {})
        items = [(k, v) for k, v in mix.items() if isinstance(v, (list, tuple)) and not k.startswith("_")]
        cells = s["_cells"]
        cell_set = set(cells)
        coastal_here = any(dist_sea[c] * cell_m <= 2 * cell_m for c in cells)
        kept = []
        for name, rng_range in items:
            if name == "harbour" and not coastal_here:
                clamped.append("%s.districts: harbour dropped in %s (not coastal)" % (s["type"], s["name"]))
                continue
            kept.append((name, rng_range))
        if not kept:
            kept = [("residential", [100, 100])]
        shares = sample_shares(rng, kept)
        n = len(cells)
        if n < len(kept):
            order = sorted(range(len(kept)), key=lambda i: (-shares[i], i))
            keep_idx = sorted(order[:max(1, n)])
            kept = [kept[i] for i in keep_idx]
            shares = [shares[i] for i in keep_idx]
            tot = sum(shares) or 1.0
            shares = [v / tot * 100.0 for v in shares]
        # Integer targets by largest remainder, at least one cell each.
        raw = [sh / 100.0 * n for sh in shares]
        targets = [max(1, int(math.floor(v))) for v in raw]
        while sum(targets) > n:
            i = max(range(len(targets)), key=lambda j: (targets[j], -j))
            if targets[i] <= 1:
                break
            targets[i] -= 1
        fracs = sorted(range(len(raw)), key=lambda j: (-(raw[j] - math.floor(raw[j])), j))
        k = 0
        while sum(targets) < n and fracs:
            targets[fracs[k % len(fracs)]] += 1
            k += 1
        centre = s["_centre_cell"]
        cc, cr = col_row(centre, cols)
        radius_cells = max(1.0, math.sqrt(len(cells) / math.pi))
        angles = {key: rng.uniform(0, 2 * math.pi) for key in
                  ["old_town", "civic", "commercial_strip", "residential", "suburbs"]}

        def target_point(radius_frac, ang):
            return (cc + math.cos(ang) * radius_frac * radius_cells * 1.6,
                    cr + math.sin(ang) * radius_frac * radius_cells * 1.6)

        def pick_seed(score_fn, used):
            best = None
            best_score = None
            for cell in sorted(cell_set):
                if cell in used:
                    continue
                sc = score_fn(cell) + rng.uniform(0.0, 1e-6)
                if best_score is None or sc > best_score:
                    best_score = sc
                    best = cell
            return best

        def cell_xy(cell):
            return col_row(cell, cols)

        def dist_centre(cell):
            c, r = cell_xy(cell)
            return math.hypot(c - cc, r - cr)

        def score_simple(cell, kind):
            c, r = cell_xy(cell)
            dc = dist_centre(cell)
            if kind == "harbour":
                return -dist_sea[cell] * 100.0 + dc * 0.3
            if kind == "industrial":
                return dc * 2.0 - min(c, r, cols - 1 - c, rows - 1 - r) * 0.25
            if kind == "suburbs":
                return dc * 1.5
            if kind == "park":
                near_river = 0 if cell in river_cells else 1
                score = dc * 0.4 - near_river * 3.0
                if forest[cell]:
                    score += 2.0
                if any((nb in river_cells) for nb in neighbours4(cell, cols, rows)):
                    score += 3.0
                return score
            if kind in angles:
                frac = {"old_town": 0.35, "civic": 0.28, "commercial_strip": 0.55,
                        "residential": 0.65, "suburbs": 0.95}[kind]
                tx, ty = target_point(frac, angles[kind])
                return -math.hypot(c - tx, r - ty)
            return dc * 0.5

        used = set()
        seeds = []
        for name, _rng_range in kept:
            if name == "downtown":
                seeds.append(centre if centre in cell_set else pick_seed(lambda c: -dist_centre(c), used))
            elif name == "suburbs" and any(seeds[i] is not None for i, (kn, _) in enumerate(kept) if kn == "industrial"):
                ind_pos = [i for i, (kn, _) in enumerate(kept) if kn == "industrial"][0]
                ic, ir = col_row(seeds[ind_pos], cols)
                ivx, ivy = ic - cc, ir - cr
                ilen = math.hypot(ivx, ivy) or 1.0
                ivx, ivy = ivx / ilen, ivy / ilen

                def opp_score(cell, ivx=ivx, ivy=ivy):
                    c, r = cell_xy(cell)
                    vx, vy = c - cc, r - cr
                    vl = math.hypot(vx, vy) or 1.0
                    return dist_centre(cell) * 1.5 - ((vx / vl) * ivx + (vy / vl) * ivy) * 3.0

                seeds.append(pick_seed(opp_score, used))
            else:
                seeds.append(pick_seed(lambda c, kind=name: score_simple(c, kind), used))
            if seeds[-1] is not None:
                used.add(seeds[-1])
        # Contiguous growth: round-robin by largest deficit ratio into target counts.
        assigned = {}
        counts = [0] * len(kept)
        heaps = [[] for _ in kept]
        for i, sd in enumerate(seeds):
            if sd is None:
                continue
            assigned[sd] = i
            counts[i] += 1
            sc, sr = col_row(sd, cols)
            for nb in neighbours4(sd, cols, rows):
                if nb in cell_set:
                    nc, nr = col_row(nb, cols)
                    heapq.heappush(heaps[i], (math.hypot(nc - sc, nr - sr), nb))
        fallback = 0
        guard = 0
        while len(assigned) < n and guard < n * 4 + 100:
            guard += 1
            best_i = None
            best_ratio = None
            for i in range(len(kept)):
                if not heaps[i] or counts[i] >= targets[i]:
                    continue
                ratio = (targets[i] - counts[i]) / max(targets[i], 1)
                if best_ratio is None or ratio > best_ratio:
                    best_ratio = ratio
                    best_i = i
            if best_i is None:
                break
            placed_cell = None
            while heaps[best_i]:
                _d, cand = heapq.heappop(heaps[best_i])
                if cand not in assigned:
                    placed_cell = cand
                    break
            if placed_cell is None:
                continue
            assigned[placed_cell] = best_i
            counts[best_i] += 1
            pc, pr = col_row(placed_cell, cols)
            sc, sr = col_row(seeds[best_i], cols)
            for nb in neighbours4(placed_cell, cols, rows):
                if nb in cell_set and nb not in assigned:
                    nc, nr = col_row(nb, cols)
                    heapq.heappush(heaps[best_i], (math.hypot(nc - sc, nr - sr), nb))
        if len(assigned) < n:
            remaining = sorted(cell_set - set(assigned))
            for cell in remaining:
                fallback += 1
                cand_i = [i for i in range(len(kept)) if counts[i] < targets[i]]
                pool = cand_i if cand_i else list(range(len(kept)))
                best_i = min(pool, key=lambda i: (dist_cells(cell, seeds[i], cols) if seeds[i] is not None else INF, i))
                assigned[cell] = best_i
                counts[best_i] += 1
        districts = []
        for i, (name, _rr) in enumerate(kept):
            dcells = sorted(c for c, owner in assigned.items() if owner == i)
            seed_cell = seeds[i]
            districts.append({
                "type": name, "_cells": dcells, "_seed_cell": seed_cell,
                "centre": cell_centre(seed_cell, cols, cell_m) if seed_cell is not None else s["centre"],
                "area_km2": r2(len(dcells) * cell_m * cell_m / 1e6),
                "share_pct": r2(len(dcells) / max(n, 1) * 100.0),
                "target_share_pct": r2(shares[i]),
            })
        s["_districts"] = districts
        s["_district_fallback_cells"] = fallback


# ------------------------------------------------------------------ roads

def dijkstra_roads(source, heights, water_kind, cols, rows, rules, cell_m):
    n = cols * rows
    dist = [INF] * n
    parent = [-1] * n
    dist[source] = 0.0
    heap = [(0.0, source)]
    slope_cost = float(rules["roads"]["slope_cost_per_m"])
    river_cost = float(rules["roads"]["river_cross_cost"]) * cell_m
    while heap:
        d, cur = heapq.heappop(heap)
        if d != dist[cur]:
            continue
        cc, cr = col_row(cur, cols)
        for dc, dr in NEIGH8:
            nc, nr = cc + dc, cr + dr
            if not (0 <= nc < cols and 0 <= nr < rows):
                continue
            nb = idx_of(nc, nr, cols)
            if water_kind[nb] in ("S", "L"):
                continue
            diag = 1.0
            if dc and dr:
                diag = math.sqrt(2.0)
                # Never cut a corner straight across a sea/lake cell pair.
                side_a = water_kind[idx_of(cc + dc, cr, cols)] in ("S", "L")
                side_b = water_kind[idx_of(cc, cr + dr, cols)] in ("S", "L")
                if side_a and side_b:
                    continue
                # Nor clip a river corner land-to-land: the road must step onto
                # the river cell, which is what makes a bridge where it crosses.
                if water_kind[nb] != "R" and (water_kind[idx_of(cc + dc, cr, cols)] == "R"
                                              or water_kind[idx_of(cc, cr + dr, cols)] == "R"):
                    continue
            step = cell_m * diag * (1.0 + slope_cost * abs(heights[nb] - heights[cur]))
            if water_kind[nb] == "R":
                step += river_cost
            nd = d + step
            if nd < dist[nb] - 1e-12:
                dist[nb] = nd
                parent[nb] = cur
                heapq.heappush(heap, (nd, nb))
    return dist, parent


def road_path(parent, source, target):
    if target == source:
        return [source]
    if parent[target] < 0 and target != source:
        # Walk may still be unreachable; parent chain check by caller via dist.
        pass
    path = []
    cur = target
    seen = set()
    while cur != -1 and cur not in seen:
        path.append(cur)
        seen.add(cur)
        if cur == source:
            break
        cur = parent[cur]
    path.reverse()
    return path


def build_roads(placed, heights, water_kind, cols, rows, rules, cell_m, river_cells):
    if not placed:
        return [], []
    by_rank = sorted(placed, key=lambda s: s.get("_rank", 99))
    largest = by_rank[0]
    dist, parent = dijkstra_roads(largest["_centre_cell"], heights, water_kind, cols, rows, rules, cell_m)
    roads = []
    widths = {"highway": float(rules["roads"]["highway_width_m"]),
              "main": float(rules["roads"]["main_width_m"]),
              "local": float(rules["roads"]["local_width_m"])}

    def add_road(cls, cells, label):
        pts = [cell_centre(c, cols, cell_m) for c in cells]
        roads.append({
            "id": "r%02d" % (len(roads) + 1), "class": cls, "label": label,
            "polyline": simplify_polyline(pts), "_cells": cells,
            "width_m": widths[cls], "bridges": [],
        })

    second = by_rank[1] if len(by_rank) > 1 else None
    if second is not None and dist[second["_centre_cell"]] < INF:
        add_road("highway", road_path(parent, largest["_centre_cell"], second["_centre_cell"]),
                 "%s - %s highway" % (largest["name"], second["name"]))
    for s in by_rank[1:]:
        if second is not None and s is second:
            continue
        if dist[s["_centre_cell"]] >= INF:
            continue
        add_road("main", road_path(parent, largest["_centre_cell"], s["_centre_cell"]),
                 "%s - %s main road" % (largest["name"], s["name"]))
    # Local street hint: row and column runs through each centre inside its footprint.
    for s in placed:
        cell_set = set(s["_cells"])
        cc, cr = col_row(s["_centre_cell"], cols)
        for dc, dr in ((1, 0), (0, 1)):
            cells = [s["_centre_cell"]]
            for step in (1, -1):
                c, r = cc, cr
                while True:
                    c += dc * step
                    r += dr * step
                    j = idx_of(c, r, cols) if 0 <= c < cols and 0 <= r < rows else -1
                    if j < 0 or j not in cell_set:
                        break
                    cells.append(j)
            cells = sorted(set(cells), key=lambda j: (col_row(j, cols)[0] * dc + col_row(j, cols)[1] * dr))
            # Keep path order along the axis.
            if dc:
                cells.sort(key=lambda j: col_row(j, cols)[0])
            else:
                cells.sort(key=lambda j: col_row(j, cols)[1])
            if len(cells) >= 3:
                add_road("local", cells, "%s local streets (hint)" % s["name"])
    # Bridges from highway/main crossings of river cells, grouped along each path.
    bridges = []
    seen_groups = set()
    for road in roads:
        if road["class"] == "local":
            continue
        group = []
        prev_cell = None

        def flush(group_cells, before_cell):
            if not group_cells:
                return
            key = tuple(sorted(group_cells))
            if key in seen_groups:
                return
            seen_groups.add(key)
            at = before_cell if before_cell is not None else group_cells[0]
            bridges.append({"at_cell": at, "crosses_cells": list(group_cells), "road_id": road["id"]})
            road["bridges"].append(cell_centre(group_cells[len(group_cells) // 2], cols, cell_m))

        for cell in road["_cells"]:
            if cell in river_cells:
                group.append(cell)
            else:
                flush(group, prev_cell)
                group = []
            prev_cell = cell
        flush(group, prev_cell)
    return roads, bridges


# ------------------------------------------------------------------ farms

def build_farms(seed, cols, rows, rules, rng, heights, water_kind, forest, slopes,
                dist_settlement, dist_road, settlement_cells, cell_m, clamped):
    fcfg = rules["farms"]
    n = cols * rows
    eligible = []
    eligible_set = set()
    forest_ps = prefix_sums(forest, cols, rows)
    for i in range(n):
        if water_kind[i] != "." or forest[i] or i in settlement_cells:
            continue
        if heights[i] > float(fcfg["max_height_m"]) or slopes[i] > float(fcfg["max_slope_m_per_cell"]):
            continue
        if dist_settlement[i] * cell_m > float(fcfg["max_dist_to_settlement_m"]):
            continue
        if dist_road[i] * cell_m > float(fcfg["max_dist_to_road_m"]):
            continue
        # Open land means a mostly treeless neighbourhood, not one lucky cell.
        c, r = col_row(i, cols)
        c0, r0 = max(0, c - 2), max(0, r - 2)
        c1, r1 = min(cols - 1, c + 2), min(rows - 1, r + 2)
        local_forest = rect_sum(forest_ps, c0, r0, c1, r1) / max((c1 - c0 + 1) * (r1 - r0 + 1), 1)
        if local_forest > 0.35:
            continue
        eligible.append(i)
        eligible_set.add(i)
    coverage_roll = rng.uniform(float(fcfg["coverage_of_flat_open_pct"][0]),
                                  float(fcfg["coverage_of_flat_open_pct"][1]))
    target = int(coverage_roll / 100.0 * len(eligible))
    claimed = {}
    fields = []
    # Belts first: starts near a settlement (with jitter) are tried before remote ones,
    # so fields gather in farm belts around towns instead of scattering uniformly.
    starts = sorted(eligible, key=lambda i: (dist_settlement[i] + rng.uniform(-8.0, 24.0), i))

    def try_fields(start_list, size_lo, size_hi, stop_fraction=1.0, anchor="center", min_eligible_frac=1.0):
        for start in start_list:
            if len(claimed) >= target * stop_fraction:
                break
            if start in claimed:
                continue
            wm = rng.uniform(size_lo, size_hi)
            hm = clamp(rng.uniform(size_lo, size_hi), wm * 0.6, wm * 1.4)
            wc = clamp(int(round(wm / cell_m)), 2, 12)
            hc = clamp(int(round(hm / cell_m)), 2, 12)
            sc, sr = col_row(start, cols)
            if anchor == "corner":
                c0, r0 = sc, sr
            else:
                c0, r0 = sc - wc // 2, sr - hc // 2
            c1, r1 = c0 + wc - 1, r0 + hc - 1
            if c0 < 0 or r0 < 0 or c1 >= cols or r1 >= rows:
                continue
            cells = []
            ok = True
            n_eligible = 0
            for r in range(r0, r1 + 1):
                for c in range(c0, c1 + 1):
                    j = idx_of(c, r, cols)
                    # Hard exclusions in every pass: claimed cells, water, settlements.
                    if j in claimed or water_kind[j] != "." or j in settlement_cells:
                        ok = False
                        break
                    if j in eligible_set:
                        n_eligible += 1
                    cells.append(j)
                if not ok:
                    break
            if not ok or n_eligible / max(len(cells), 1) < min_eligible_frac:
                continue
            if len(claimed) + len(cells) > target and len(claimed) >= target * 0.85:
                continue
            fi = len(fields)
            for j in cells:
                claimed[j] = fi
            fields.append({"rect": [c0, r0, c1, r1], "_cells": cells,
                           "kind": "crop" if rng.random() < float(fcfg["crop_chance"]) else "pasture"})

    try_fields(starts, float(fcfg["field_size_m"][0]), float(fcfg["field_size_m"][1]))
    if eligible and target and len(claimed) < target * 0.9:
        # Second pass at full field size but anchored on the start cell, to fill
        # gaps the centred rectangles skipped. (Tiny filler fields were tried in
        # v1 and read as confetti squares, with absurd farmstead counts.)
        rest = [i for i in eligible if i not in claimed]
        rng.shuffle(rest)
        # Later passes keep full field sizes but tolerate rectangles that are
        # only mostly eligible (forest/date speckle inside the field is fine).
        try_fields(rest, float(fcfg["field_size_m"][0]), float(fcfg["field_size_m"][1]),
                   anchor="corner", min_eligible_frac=0.7)
        if len(claimed) < target * 0.9:
            rest = [i for i in eligible if i not in claimed]
            rng.shuffle(rest)
            try_fields(rest, float(fcfg["field_size_m"][0]), float(fcfg["field_size_m"][1]),
                       anchor="center", min_eligible_frac=0.55)
    divisor_cfg = fcfg["farmsteads_per_fields"]
    if isinstance(divisor_cfg, (list, tuple)):
        divisor = rng.randint(int(divisor_cfg[0]), int(divisor_cfg[1]))
    else:
        divisor = max(1, int(divisor_cfg))
    offset = rng.randrange(divisor) if divisor > 0 else 0
    farmstead_fields = [i for i in range(len(fields)) if i % divisor == offset]
    if fields and not farmstead_fields:
        farmstead_fields = [len(fields) // 2]
    for fi in farmstead_fields:
        f = fields[fi]
        c0, r0, c1, r1 = f["rect"]
        centre = idx_of((c0 + c1) // 2, (r0 + r1) // 2, cols)
        f["farmstead_cell"] = centre
    actual_pct = (len(claimed) / len(eligible) * 100.0) if eligible else 0.0
    lo, hi = [float(v) for v in fcfg["coverage_of_flat_open_pct"]]
    if actual_pct < lo or actual_pct > hi:
        clamped.append("farms.coverage: placed %.1f%% of flat open land (rolled %.1f%%, range %.0f-%.0f%%)"
                       % (actual_pct, coverage_roll, lo, hi))
    return fields, claimed, eligible, actual_pct


# ------------------------------------------------------------------ POIs

def build_pois(seed, cols, rows, rules, rng, heights, water_kind, forest, slopes,
               placed, roads, bridges, farm_claimed, dist_settlement, dist_road_main,
               dist_sea, river_cells, rivers_internal, lake_cells, cell_m, clamped):
    pois = []
    used = set()
    poi_cfg_all = rules["pois"]
    largest = None
    if placed:
        largest = sorted(placed, key=lambda s: (-s["_area_actual"], s["_centre_cell"]))[0]
    settlement_cell_set = set()
    for s in placed:
        settlement_cell_set.update(s["_cells"])
    n = cols * rows
    sorted_land = sorted(heights[i] for i in range(n) if water_kind[i] == ".")
    p85 = percentile(sorted_land, 0.85)
    p70 = percentile(sorted_land, 0.70)
    p90 = percentile(sorted_land, 0.90)
    forest_ps = prefix_sums(forest, cols, rows)
    open_flags = [(water_kind[i] == "." and not forest[i] and i not in settlement_cell_set and slopes[i] <= 20)
                  for i in range(n)]
    open_ps = prefix_sums(open_flags, cols, rows)

    def can_place(cell, min_sep=2):
        if water_kind[cell] != "." or cell in used or cell in farm_claimed:
            return False
        for p in pois:
            if dist_cells(cell, p["cell"], cols) < min_sep:
                return False
        return True

    def nearest_settlement(cell):
        best = None
        best_d = None
        for s in placed:
            d = dist_cells(cell, s["_centre_cell"], cols)
            if best_d is None or d < best_d:
                best_d = d
                best = s
        return best

    def label_for(ptype, cell, settlement):
        label = poi_cfg_all.get(ptype, {}).get("label", ptype.replace("_", " ").title())
        base = settlement if settlement is not None else nearest_settlement(cell)
        name = "%s %s" % (base["name"], label) if base else label
        same = sum(1 for p in pois if p["name"] == name)
        if same:
            name = "%s %s" % (name, "II" if same == 1 else "III" if same == 2 else str(same + 1))
        return name

    def add_poi(ptype, cell, settlement=None, extra=None):
        rec = {"id": "poi%02d" % (len(pois) + 1), "type": ptype,
               "label": poi_cfg_all.get(ptype, {}).get("label", ptype.replace("_", " ").title()),
               "name": label_for(ptype, cell, settlement),
               "at": cell_centre(cell, cols, cell_m), "cell": cell,
               "settlement": settlement["name"] if settlement else None,
               "settlement_id": settlement["id"] if settlement else None}
        if extra:
            rec.update(extra)
        pois.append(rec)
        used.add(cell)
        return rec

    # Bridges first: derived from roads, positions reserved before any rolled POI.
    for b in bridges:
        cell = b["at_cell"]
        if water_kind[cell] != ".":
            # Step to a dry neighbour of the first crossing cell.
            first = b["crosses_cells"][0]
            dry_nb = [nb for nb in neighbours4(first, cols, rows) if water_kind[nb] == "."]
            cell = dry_nb[0] if dry_nb else first
        if cell in used:
            continue
        crossings = b["crosses_cells"]
        road = next((r for r in roads if r["id"] == b["road_id"]), None)
        add_poi("bridge", cell, extra={
            "crosses_cell": crossings[len(crossings) // 2],
            "crosses_cells": crossings,
            "road_id": b["road_id"],
            "road_class": road["class"] if road else None,
        })

    def roll_count(cfg):
        lo, hi = int(cfg["count"][0]), int(cfg["count"][1])
        if "chance" in cfg:
            if rng.random() >= float(cfg["chance"]):
                return 0
            cip = cfg.get("count_if_present", [max(lo, 1), hi])
            return rng.randint(int(cip[0]), int(cip[1]))
        return rng.randint(lo, hi)

    def choose_random_top(cands, score_fn, topk=24):
        scored = []
        for cell in cands:
            if can_place(cell):
                scored.append((-score_fn(cell), cell))
        if not scored:
            return None
        scored.sort()
        top = [c for _s, c in scored[:topk]]
        return rng.choice(top)

    def place_inside(ptype, cfg, want):
        placed_n = 0
        elig_sets = []
        rank_of = {}
        if placed:
            for rank, s in enumerate(sorted(placed, key=lambda x: (-x["_area_actual"], x["_centre_cell"]))):
                rank_of[id(s)] = rank
        # Rank fallback: the largest settlements always qualify for their headline POI,
        # even when a truncated footprint (coast, map edge) shrinks their measured area.
        rank_qualifies = {"hospital": 0, "fire_station": 1, "school": 2, "water_tower": 2, "police_station": 1}
        for s in placed:
            if float(cfg.get("min_area_km2", 0)) > s["_area_actual"] and \
                    not (ptype in rank_qualifies and rank_of.get(id(s), 99) <= rank_qualifies[ptype]):
                continue
            if cfg.get("largest_only") and s is not largest:
                continue
            if cfg.get("settlement_types") and s["type"] not in cfg["settlement_types"]:
                continue
            elig_sets.append(s)
        order = list(elig_sets)
        rng.shuffle(order)
        for s in order:
            if placed_n >= want:
                break
            pref = cfg.get("districts", [])
            dcells = []
            for d in s.get("_districts", []):
                if d["type"] in pref:
                    dcells.extend(d["_cells"])
            cand_cells = sorted(set(dcells)) if dcells else list(s["_cells"])
            rim = bool(cfg.get("rim", False))

            def score(cell, s=s, rim=rim):
                dc = dist_cells(cell, s["_centre_cell"], cols)
                return dc * 10.0 if rim else -dc

            cell = choose_random_top(cand_cells, score)
            if cell is not None:
                add_poi(ptype, cell, settlement=s)
                placed_n += 1
        return placed_n

    def place_outside(ptype, want, candidate_fn):
        placed_n = 0
        for _ in range(want):
            cands_scores = candidate_fn()
            cell = choose_random_top([c for c, _s in cands_scores],
                                     lambda c, m=dict((cc, ss) for cc, ss in cands_scores): m.get(c, 0.0))
            if cell is None:
                break
            add_poi(ptype, cell)
            placed_n += 1
        return placed_n

    def flat_open_candidate(extra_ok, score_fn):
        out = []
        for i in range(n):
            if water_kind[i] != "." or forest[i] or slopes[i] > 35:
                continue
            if not extra_ok(i):
                continue
            out.append((i, score_fn(i)))
        return out

    # Roll and place in rules order (bridge handled above, harbour/dam special).
    for ptype, cfg in [(k, v) for k, v in poi_cfg_all.items() if isinstance(v, dict)]:
        if ptype == "bridge":
            continue
        want = roll_count(cfg)
        placed_n = 0
        inside_types = {"hospital", "police_station", "fire_station", "school", "pharmacy",
                        "supermarket", "mall", "church", "water_tower"}
        if ptype in inside_types:
            placed_n = place_inside(ptype, cfg, want)
        elif ptype == "harbour_port":
            targets = []
            ports = sorted([s for s in placed if s["type"] == "port_city"],
                           key=lambda s: (-s["_area_actual"], s["_centre_cell"]))
            targets.extend(ports[:1])
            for s in placed:
                if s["type"] == "coastal_village" and rng.random() < 0.35:
                    targets.append(s)
            targets = targets[:int(cfg["count"][1])]
            for s in targets:
                cands = []
                for cell in range(n):
                    if water_kind[cell] != "." or not can_place(cell):
                        continue
                    near_sea = dist_sea[cell] <= 1
                    within = dist_cells(cell, s["_centre_cell"], cols) * cell_m <= s["_radius_m"] + 400
                    if near_sea and within:
                        cands.append((cell, -dist_cells(cell, s["_centre_cell"], cols)))
                cell = cands and sorted(cands, key=lambda t: (-t[1], t[0]))[0][0]
                if cell is None:
                    shore = [(i, dist_cells(i, s["_centre_cell"], cols)) for i in range(n)
                             if water_kind[i] == "." and dist_sea[i] <= 1 and can_place(i)]
                    shore.sort(key=lambda t: (t[1], t[0]))
                    cell = shore[0][0] if shore and shore[0][1] * cell_m <= 2500 else None
                if cell is not None:
                    add_poi(ptype, cell, settlement=s)
                    placed_n += 1
            want = max(placed_n, 0)
        elif ptype == "dam":
            if want:
                lake_set = set(lake_cells)
                best_river = None
                for riv in rivers_internal:
                    touches = any(cell in lake_set or any(nb in lake_set for nb in neighbours8(cell, cols, rows))
                                  for cell in riv["path"])
                    if touches:
                        best_river = riv
                        break
                if best_river is not None:
                    path = best_river["path"]
                    # Walk back from the lake end a few cells, then take the dry bank beside it.
                    chosen = None
                    for back in range(2, min(8, len(path))):
                        rc = path[-1 - back]
                        banks = [nb for nb in neighbours4(rc, cols, rows) if can_place(nb)]
                        if banks:
                            chosen = sorted(banks)[0]
                            break
                    if chosen is not None:
                        add_poi(ptype, chosen, extra={"on_river_cell": path[-3] if len(path) >= 3 else path[-1]})
                        placed_n = 1
                if placed_n == 0:
                    clamped.append("dam: no river touches a lake to dam")
        elif ptype == "gas_station":
            max_road = float(cfg.get("max_dist_to_road_m", 100)) / cell_m
            def gas_ok(i, max_road=max_road):
                return dist_road_main[i] <= max_road + 1 and dist_settlement[i] >= 1

            def gas_score(i):
                outside = 5.0 if dist_settlement[i] >= 1 else 0.0
                return outside - slopes[i] * 0.1 - (0.0 if forest[i] else 1.0)

            placed_n = place_outside(ptype, want, lambda: flat_open_candidate(gas_ok, gas_score))
        elif ptype == "lighthouse":
            def light_ok(i):
                sea_nb = sum(1 for nb in neighbours4(i, cols, rows) if water_kind[nb] == "S")
                return dist_sea[i] <= 1 and (sea_nb >= 2 or heights[i] >= p70)

            def light_score(i):
                sea_nb = sum(1 for nb in neighbours4(i, cols, rows) if water_kind[nb] == "S")
                return sea_nb * 10.0 + heights[i] * 0.05

            placed_n = place_outside(ptype, want, lambda: flat_open_candidate(light_ok, light_score))
        elif ptype == "power_plant":
            ind_cells = set()
            for s in placed:
                if s["type"] == "industrial_town":
                    ind_cells.update(s["_cells"])
            dist_ind = bfs_dist(ind_cells, cols, rows) if ind_cells else [INF] * n
            river_set = set(river_cells)

            def power_ok(i, dist_ind=dist_ind):
                near_ind = dist_ind[i] * cell_m <= 1500
                dist_riv = INF
                # Cheap river proximity via precomputed below.
                return near_ind and dist_settlement[i] >= 2

            # Precompute river distance cheaply with a BFS injected via closure trick:
            dist_riv_all = bfs_dist(river_set, cols, rows) if river_set else [INF] * n

            def power_ok2(i, dist_ind=dist_ind, drv=dist_riv_all):
                return (dist_ind[i] * cell_m <= 1500 or drv[i] * cell_m <= 1000) and dist_settlement[i] >= 2

            def power_score(i):
                return (0.0 if forest[i] else 3.0) - slopes[i] * 0.1

            placed_n = place_outside(ptype, want, lambda: flat_open_candidate(power_ok2, power_score))
        elif ptype in ("prison", "military_outpost"):
            min_settle = float(cfg.get("min_dist_to_settlement_m", 1200))
            max_road = float(cfg.get("max_dist_to_road_m", 800))

            def out_ok(i, min_settle=min_settle, max_road=max_road):
                return dist_settlement[i] * cell_m >= min_settle and dist_road_main[i] * cell_m <= max_road

            def out_score(i, min_settle=min_settle):
                return min(dist_settlement[i] * cell_m, 3000) * 0.001 - slopes[i] * 0.05

            placed_n = place_outside(ptype, want, lambda: flat_open_candidate(out_ok, out_score))
        elif ptype == "airfield":
            def air_candidates():
                out = []
                for i in range(n):
                    if water_kind[i] != "." or slopes[i] > 12:
                        continue
                    c, r = col_row(i, cols)
                    if not (4 <= c < cols - 4 and 4 <= r < rows - 4):
                        continue
                    total = rect_sum(open_ps, c - 4, r - 4, c + 4, r + 4)
                    if total >= 75:
                        out.append((i, total * 0.1 - dist_settlement[i] * 0.01))
                return out

            placed_n = place_outside(ptype, want, air_candidates)
        elif ptype == "radio_tower":
            def radio_cands():
                return [(i, heights[i]) for i in range(n)
                        if water_kind[i] == "." and heights[i] >= p85 and can_place(i)]

            placed_n = place_outside(ptype, want, radio_cands)
        elif ptype in ("campground", "cabins", "ranger_station"):
            def forest_cands(kind=ptype):
                out = []
                for i in range(n):
                    if water_kind[i] != "." or not forest[i]:
                        continue
                    c, r = col_row(i, cols)
                    c0, r0 = max(0, c - 2), max(0, r - 2)
                    c1, r1 = min(cols - 1, c + 2), min(rows - 1, r + 2)
                    trees = rect_sum(forest_ps, c0, r0, c1, r1)
                    dset = dist_settlement[i] * cell_m
                    if kind == "campground" and not (150 <= dset <= 3000 and dist_road_main[i] * cell_m <= 2000):
                        continue
                    if kind == "cabins" and not (250 <= dset <= 2500):
                        continue
                    if kind == "ranger_station":
                        edge = any(not forest[nb] for nb in neighbours4(i, cols, rows))
                        if not edge or dist_road_main[i] * cell_m > 1500:
                            continue
                    out.append((i, trees * 0.5 - abs(dset - 800) * 0.0005))
                return out

            placed_n = place_outside(ptype, want, forest_cands)
        elif ptype == "cemetery":
            def cem_ok(i):
                return 2 <= dist_settlement[i] <= 16 and slopes[i] <= 25

            def cem_score(i):
                return (0.0 if forest[i] else 2.0) - abs(dist_settlement[i] - 6)

            placed_n = place_outside(ptype, want, lambda: flat_open_candidate(cem_ok, cem_score))
        elif ptype == "junkyard":
            max_road = float(cfg.get("max_dist_to_road_m", 400))

            def junk_ok(i, max_road=max_road):
                return dist_settlement[i] >= 2 and dist_road_main[i] * cell_m <= max_road

            def junk_score(i):
                return (0.0 if forest[i] else 2.0) - slopes[i] * 0.1

            placed_n = place_outside(ptype, want, lambda: flat_open_candidate(junk_ok, junk_score))
        elif ptype == "quarry":
            def quarry_cands():
                out = []
                for i in range(n):
                    if water_kind[i] != "." or not (p70 <= heights[i] <= p90 + 50):
                        continue
                    out.append((i, -abs(heights[i] - (p70 + p90) / 2) * 0.05))
                return out

            placed_n = place_outside(ptype, want, quarry_cands)
        else:
            placed_n = 0
        if want and placed_n < want and ptype not in ("harbour_port", "dam"):
            clamped.append("%s: placed %d of %d rolled (no eligible site)" % (ptype, placed_n, want))
    return pois


# ------------------------------------------------------------------ summary + export

def build_summary(world_internal, rules, cols, rows, cell_m):
    placed = world_internal["placed"]
    pois = world_internal["pois"]
    fields = world_internal["fields"]
    water_kind = world_internal["water_kind"]
    forest = world_internal["forest"]
    n = cols * rows
    by_type = {}
    for name, cfg in rules["settlements"]["types"].items():
        if isinstance(cfg, dict):
            by_type[name] = sum(1 for s in placed if s["type"] == name)
    district_cells = {}
    district_map = {}
    total_settled = 0
    for s in placed:
        total_settled += len(s["_cells"])
        for d in s["_districts"]:
            district_cells[d["type"]] = district_cells.get(d["type"], 0) + len(d["_cells"])
            district_map[d["type"]] = district_map.get(d["type"], 0.0) + len(d["_cells"]) * cell_m * cell_m / 1e6
    poi_counts = {}
    for name, cfg in rules["pois"].items():
        if isinstance(cfg, dict):
            poi_counts[name] = sum(1 for p in pois if p["type"] == name)
    sea_n = sum(1 for w in water_kind if w == "S")
    lake_n = sum(1 for w in water_kind if w == "L")
    river_n = sum(1 for w in water_kind if w == "R")
    forest_n = sum(1 for f in forest if f)
    farm_cells = sum(len(f["_cells"]) for f in fields)
    summary = {
        "settlement_total": len(placed),
        "settlements_by_type": by_type,
        "districts_pct_of_settled": {k: r2(district_cells.get(k, 0) / max(total_settled, 1) * 100.0)
                                     for k in sorted(district_cells)},
        "districts_pct_of_map": {k: r2(v / (cols * rows * cell_m * cell_m / 1e6) * 100.0)
                                 for k, v in sorted(district_map.items())},
        "poi_counts": poi_counts,
        "farm_stead_count": sum(1 for f in fields if "farmstead_cell" in f),
        "farm_field_count": len(fields),
        "land_use_pct": {
            "water": r2((sea_n + lake_n) / n * 100.0),
            "sea": r2(sea_n / n * 100.0),
            "lakes": r2(lake_n / n * 100.0),
            "rivers": r2(river_n / n * 100.0),
            "forest": r2(forest_n / n * 100.0),
            "farms": r2(farm_cells / n * 100.0),
            "farms_of_flat_open": r2(world_internal["farm_pct_flat_open"]),
            "settlements": r2(total_settled / n * 100.0),
        },
        "rivers": len(world_internal["rivers"]),
        "lakes": len(world_internal["lakes"]),
        "coast_edges": world_internal["edges"],
        "mountains": world_internal["mountains"],
        "largest_settlement": ({"name": max(placed, key=lambda s: s["_area_actual"])["name"],
                                 "type": max(placed, key=lambda s: s["_area_actual"])["type"]}
                                if placed else None),
        "max_height_m": int(max(world_internal["heights"])) if world_internal["heights"] else 0,
    }
    return summary


def export_world(seed, internal, rules, cols, rows, cell_m, clamped):
    heights = internal["heights"]
    water_kind = internal["water_kind"]
    forest = internal["forest"]
    water_rows = ["".join(water_kind[idx_of(c, r, cols)] for c in range(cols)) for r in range(rows)]
    height_rows = [[int(round(heights[idx_of(c, r, cols)])) for c in range(cols)] for r in range(rows)]
    forest_rows = ["".join("1" if forest[idx_of(c, r, cols)] else "0" for c in range(cols)) for r in range(rows)]
    lakes_out = []
    for i, lk in enumerate(internal["lakes"]):
        cells = lk["cells"]
        cs = [col_row(c, cols) for c in cells]
        lakes_out.append({
            "id": "lake%d" % (i + 1),
            "centre": cell_centre(lk["centre_cell"], cols, cell_m),
            "centre_cell": lk["centre_cell"],
            "cells": cells,
            "bbox_cells": [min(c for c, _r in cs), min(r for _c, r in cs),
                           max(c for c, _r in cs), max(r for _c, r in cs)],
            "area_km2": r2(len(cells) * cell_m * cell_m / 1e6),
        })
    rivers_out = []
    for i, rv in enumerate(internal["rivers"]):
        pts = [cell_centre(c, cols, cell_m) for c in rv["path"]]
        length_m = sum(math.hypot(pts[j + 1][0] - pts[j][0], pts[j + 1][1] - pts[j][1]) for j in range(len(pts) - 1))
        rivers_out.append({
            "id": "river%d" % (i + 1),
            "polyline": simplify_polyline(pts),
            "cells": rv["cells"],
            "source_cell": rv["source_cell"],
            "width_m": r2(rv["width_m"]),
            "width_downstream_m": r2(rv["width_downstream_m"]),
            "mouth": rv["mouth"],
            "length_km": r2(length_m / 1000.0),
        })
    settlements_out = []
    for s in internal["placed"]:
        districts = []
        for d in s["_districts"]:
            districts.append({
                "type": d["type"], "cells": d["_cells"], "seed_cell": d["_seed_cell"],
                "centre": d["centre"], "area_km2": d["area_km2"],
                "share_pct": d["share_pct"], "target_share_pct": d["target_share_pct"],
            })
        settlements_out.append({
            "id": s["id"], "name": s["name"], "type": s["type"],
            "centre": s["centre"], "centre_cell": s["_centre_cell"],
            "cells": s["_cells"],
            "area_km2": r2(s["_area_actual"]), "target_area_km2": r2(s["_area_target"]),
            "radius_m": r2(s["_radius_m"]), "is_largest": bool(s.get("_is_largest", False)),
            "districts": districts,
        })
    farms_out = []
    for i, f in enumerate(internal["fields"]):
        c0, r0, c1, r1 = f["rect"]
        poly = [[c0 * cell_m, r0 * cell_m], [(c1 + 1) * cell_m, r0 * cell_m],
                [(c1 + 1) * cell_m, (r1 + 1) * cell_m], [c0 * cell_m, (r1 + 1) * cell_m]]
        farms_out.append({
            "id": "farm%02d" % (i + 1), "kind": f["kind"], "rect_cells": f["rect"],
            "polygon": poly, "area_km2": r2(len(f["_cells"]) * cell_m * cell_m / 1e6),
            "farmstead": ({"at": cell_centre(f["farmstead_cell"], cols, cell_m),
                           "cell": f["farmstead_cell"]} if "farmstead_cell" in f else None),
        })
    roads_out = []
    for rd in internal["roads"]:
        roads_out.append({
            "id": rd["id"], "class": rd["class"], "label": rd["label"],
            "polyline": rd["polyline"], "cells": rd["_cells"],
            "width_m": rd["width_m"], "bridges": rd["bridges"],
        })
    bridges_out = []
    for p in internal["pois"]:
        if p["type"] == "bridge":
            bridges_out.append({"poi_id": p["id"], "at": p["at"], "cell": p["cell"],
                                "crosses_cells": p.get("crosses_cells", []), "road_id": p.get("road_id")})
    name_rng = stream(seed, 999)
    taken = set()
    region = make_name(name_rng, taken)
    summary = build_summary(internal, rules, cols, rows, cell_m)
    world = {
        "seed": seed,
        "region_name": region,
        "map": {"width_km": rules["map_km"][0], "height_km": rules["map_km"][1],
                "cell_m": cell_m, "cols": cols, "rows": rows,
                "axes": "x east metres from west edge, y south metres from north edge; north up"},
        "grid": {"water": water_rows, "height_m": height_rows, "forest": forest_rows},
        "coast": {"edges": internal["edges"],
                  "sea_cells": [i for i in range(cols * rows) if water_kind[i] == "S"],
                  "coast_cells": internal["coast_cells"], "beach_cells": internal["beach_cells"]},
        "terrain": {"mountains": internal["mountains"], "max_height_m": summary["max_height_m"]},
        "lakes": lakes_out,
        "rivers": rivers_out,
        "settlements": settlements_out,
        "farms": farms_out,
        "pois": internal["pois"],
        "roads": roads_out,
        "bridges": bridges_out,
        "summary": summary,
        "clamped_rules": clamped,
    }
    return world


# ------------------------------------------------------------------ roll one world

def roll_world(seed, rules):
    cell_m = int(rules["cell_m"])
    cols = int(round(float(rules["map_km"][0]) * 1000 / cell_m))
    rows = int(round(float(rules["map_km"][1]) * 1000 / cell_m))
    n = cols * rows
    clamped = []
    heights_f, mountains = build_heights(seed, cols, rows, rules, stream(seed, 10))
    sea, coast, beach, edges = build_sea(seed, cols, rows, rules, stream(seed, 20), cell_m)
    heights = [int(round(h)) for h in heights_f]
    for i in range(n):
        if sea[i]:
            heights[i] = -30
    # Push sea cells down by distance to dry land (after lakes fill below).
    sea_dist0 = bfs_dist([i for i in range(n) if not sea[i]], cols, rows)
    for i in range(n):
        if sea[i]:
            heights[i] = int(-(3 + min(sea_dist0[i], 25) * 1.5))
    heights_as_float = [float(h) for h in heights]
    lake, lakes_internal = build_lakes(seed, cols, rows, rules, stream(seed, 30), sea,
                                       heights_as_float, cell_m, clamped)
    for lk in lakes_internal:
        for j in lk["cells"]:
            heights[j] = -2
    water_kind = ["." for _ in range(n)]
    for i in range(n):
        if sea[i]:
            water_kind[i] = "S"
        elif lake[i]:
            water_kind[i] = "L"
    filled, parent = priority_flood([float(h) for h in heights], sea, lake, cols, rows)
    rivers_internal, river_cells = build_rivers(seed, cols, rows, rules, stream(seed, 40),
                                                heights, filled, parent, sea, lake, water_kind, clamped)
    forest = build_forest(seed, cols, rows, rules, stream(seed, 50), heights, water_kind)
    lake_cells = [i for i in range(n) if lake[i]]
    coast_cells = sorted(i for i in range(n) if coast[i] and water_kind[i] == ".")
    beach_cells = sorted(i for i in range(n) if beach[i] and water_kind[i] == ".")
    passable = [(water_kind[i] in (".", "R")) for i in range(n)]
    allowed = largest_component(cols, rows, passable)
    slopes = [0] * n
    for i in range(n):
        mx = 0
        for nb in neighbours4(i, cols, rows):
            if water_kind[nb] in ("S", "L"):
                continue
            mx = max(mx, abs(heights[nb] - heights[i]))
        slopes[i] = mx
    dist_sea = bfs_dist([i for i in range(n) if water_kind[i] == "S"], cols, rows)
    dist_river = bfs_dist(sorted(river_cells), cols, rows)
    placed = place_settlements(seed, cols, rows, rules, stream(seed, 60), heights, water_kind,
                               dist_sea, dist_river, allowed, slopes, forest, cell_m, clamped)
    assign_districts(seed, placed, rules, cols, rows, dist_sea, forest, river_cells, cell_m, clamped)
    # Clear forest near settlements.
    settlement_cells = set()
    for s in placed:
        settlement_cells.update(s["_cells"])
    dist_settlement = bfs_dist(sorted(settlement_cells), cols, rows)
    clear_cells = int(float(rules["terrain"]["forest"]["clear_near_settlement_m"]) // cell_m)
    for i in range(n):
        if dist_settlement[i] <= clear_cells:
            forest[i] = False
    roads, bridges = build_roads(placed, heights, water_kind, cols, rows, rules, cell_m, river_cells)
    road_main_cells = set()
    for rd in roads:
        if rd["class"] in ("highway", "main"):
            road_main_cells.update(rd["_cells"])
    dist_road_main = bfs_dist(sorted(road_main_cells), cols, rows)
    fields, farm_claimed, _elig, farm_pct = build_farms(
        seed, cols, rows, rules, stream(seed, 70), heights, water_kind, forest, slopes,
        dist_settlement, dist_road_main, settlement_cells, cell_m, clamped)
    for cell in farm_claimed:
        forest[cell] = False
    pois = build_pois(seed, cols, rows, rules, stream(seed, 80), heights, water_kind, forest, slopes,
                      placed, roads, bridges, set(farm_claimed.keys()), dist_settlement, dist_road_main,
                      dist_sea, river_cells, rivers_internal, lake_cells, cell_m, clamped)
    internal = {
        "heights": heights, "water_kind": water_kind, "forest": forest,
        "edges": edges, "coast_cells": coast_cells, "beach_cells": beach_cells,
        "mountains": mountains, "lakes": lakes_internal, "rivers": rivers_internal,
        "placed": placed, "roads": roads, "fields": fields, "pois": pois,
        "farm_pct_flat_open": farm_pct,
    }
    return export_world(seed, internal, rules, cols, rows, cell_m, clamped)


# ------------------------------------------------------------------ checks

def check_world(world, rules):
    failures = []
    cols = world["map"]["cols"]
    rows = world["map"]["rows"]
    cell_m = world["map"]["cell_m"]
    water_rows = world["grid"]["water"]

    def water_at(cell):
        c, r = col_row(cell, cols)
        return water_rows[r][c]

    clamped_tokens = set()
    for entry in world.get("clamped_rules", []):
        clamped_tokens.add(entry.split(":")[0].strip())

    def in_range(label, count, rng_range, token):
        lo, hi = int(rng_range[0]), int(rng_range[1])
        if not (lo <= count <= hi) and token not in clamped_tokens:
            failures.append("%s count %d outside rule range [%d, %d]" % (label, count, lo, hi))

    # Every settlement reachable by highway/main road (one component, centres on roads).
    road_cells = set()
    for rd in world["roads"]:
        if rd["class"] in ("highway", "main"):
            road_cells.update(rd["cells"])
    if world["settlements"]:
        start = None
        largest = max(world["settlements"], key=lambda s: (-s["area_km2"], s["centre_cell"]))
        if largest["centre_cell"] in road_cells:
            start = largest["centre_cell"]
        if start is None:
            failures.append("largest settlement %s centre is not on a road" % largest["name"])
        else:
            seen = {start}
            q = deque([start])
            while q:
                cur = q.popleft()
                for nb in neighbours8(cur, cols, rows):
                    if nb in road_cells and nb not in seen:
                        seen.add(nb)
                        q.append(nb)
            for s in world["settlements"]:
                centre = s["centre_cell"]
                near = centre in seen or any(nb in seen for nb in neighbours4(centre, cols, rows))
                if not near:
                    failures.append("settlement %s (%s) not reachable by road" % (s["name"], s["type"]))
    # No POI in water.
    for p in world["pois"]:
        if water_at(p["cell"]) != ".":
            failures.append("POI %s (%s) is in water at cell %d" % (p["name"], p["type"], p["cell"]))
    # Harbour only on coast.
    for p in world["pois"]:
        if p["type"] == "harbour_port":
            if not any(water_at(nb) == "S" for nb in neighbours4(p["cell"], cols, rows)):
                failures.append("harbour/port %s is not on the coast" % p["name"])
    # Bridges where roads cross rivers.
    bridge_cells = [p["cell"] for p in world["pois"] if p["type"] == "bridge"]
    groups = []
    seen_groups = set()
    for rd in world["roads"]:
        if rd["class"] == "local":
            continue
        group = []
        for cell in rd["cells"]:
            if water_at(cell) == "R":
                group.append(cell)
            else:
                if group:
                    groups.append(tuple(group))
                    group = []
        if group:
            groups.append(tuple(group))
    for group in groups:
        if tuple(sorted(group)) in seen_groups:
            continue
        seen_groups.add(tuple(sorted(group)))
        mid = group[len(group) // 2]
        if not any(dist_cells(mid, b, cols) <= 2.5 for b in bridge_cells):
            failures.append("road/river crossing at cell %d has no bridge POI nearby" % mid)
    # Districts inside their settlement, non-empty.
    for s in world["settlements"]:
        cell_set = set(s["cells"])
        for d in s["districts"]:
            if not d["cells"]:
                failures.append("%s district %s in %s is empty" % (s["name"], d["type"], s["type"]))
            outside = [c for c in d["cells"] if c not in cell_set]
            if outside:
                failures.append("%s district %s has %d cells outside its settlement" % (s["name"], d["type"], len(outside)))
    # Counts inside rule ranges (clamped tokens are reported separately, not hidden: see summary).
    in_range("settlements.total", len(world["settlements"]), rules["settlements"]["total_count"], "settlements.total")
    for name, cfg in rules["settlements"]["types"].items():
        if isinstance(cfg, dict):
            cnt = sum(1 for s in world["settlements"] if s["type"] == name)
            in_range("settlement %s" % name, cnt, cfg["count"], name)
    large_n = sum(1 for s in world["settlements"] if s["type"] == "port_city")
    if large_n > int(rules["settlements"]["max_large_cities"]):
        failures.append("%d large cities exceeds max_large_cities %d" % (large_n, int(rules["settlements"]["max_large_cities"])))
    in_range("river", len(world["rivers"]), rules["water"]["river_count"], "river")
    in_range("lake", len(world["lakes"]), rules["water"]["lake_count"], "lake")
    for name, cfg in rules["pois"].items():
        if isinstance(cfg, dict):
            cnt = sum(1 for p in world["pois"] if p["type"] == name)
            in_range("poi %s" % name, cnt, cfg["count"], name)
    farm_pct = world["summary"]["land_use_pct"]["farms_of_flat_open"]
    lo, hi = rules["farms"]["coverage_of_flat_open_pct"]
    if not (float(lo) <= farm_pct <= float(hi)) and "farms.coverage" not in clamped_tokens:
        failures.append("farm coverage %.1f%% of flat open land outside [%s, %s]" % (farm_pct, lo, hi))
    return failures


def describe(world):
    s = world["summary"]
    largest = s.get("largest_settlement")
    who = ("%s (%s)" % (largest["name"], largest["type"])) if largest else "no settlement"
    edges = world["coast"]["edges"]
    coast_txt = ("coast on " + "/".join(edges)) if edges else "inland, no sea"
    m = world["terrain"]["mountains"]
    mount_txt = ("mountains %s" % m["side"]) if m.get("present") else "no mountains"
    type_bits = ", ".join("%d %s" % (c, t) for t, c in s["settlements_by_type"].items() if c)
    notable = []
    for t in ("military_outpost", "airfield", "dam", "prison", "mall", "power_plant", "lighthouse"):
        if s["poi_counts"].get(t):
            notable.append(t.replace("_", " "))
    if not s["poi_counts"].get("airfield"):
        notable.append("no airfield")
    if not s["poi_counts"].get("military_outpost"):
        notable.append("no military outpost")
    lu = s["land_use_pct"]

    def plural(n, word):
        return "%d %s" % (n, word if n == 1 else word + "s")

    return ("seed %d: largest %s, %s; %s (%s); %s, %s; %s; %s; "
            "farms %.0f%%, forest %.0f%%, water %.0f%%"
            % (world["seed"], who, coast_txt, plural(s["settlement_total"], "settlement"), type_bits or "none",
               plural(s["rivers"], "river"), plural(s["lakes"], "lake"), mount_txt,
               ", ".join(notable) if notable else "no notable POIs",
               lu["farms"], lu["forest"], lu["water"]))


# ------------------------------------------------------------------ HTML preview

HTML_TEMPLATE = r"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Make Alive · World roll</title>
<style>
body{margin:0 auto;padding:3vw;max-width:1380px;background:#19191c;color:#f6f1e9;font:16px system-ui}
[hidden]{display:none!important}
header,nav,.row,figcaption{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header{position:sticky;top:0;background:#19191cf5;padding:14px 0;z-index:5}
h1{font-size:24px;margin:0}h2{font-size:17px;margin:14px 0 6px}h3{font-size:14px;margin:10px 0 4px;color:#efa5af}
button{background:#333238;color:inherit;border:0;border-radius:24px;padding:9px 15px;cursor:pointer;font:inherit}
button[aria-pressed=true]{background:#f4a2ac;color:#231f21}
p{color:#c4bdc0} .note{font-size:13px}
.layout{display:flex;gap:18px;align-items:flex-start}
.mapcol{flex:1;min-width:0;position:relative}
canvas#map{width:100%;height:auto;display:block;background:#23272a;border-radius:14px;cursor:crosshair}
aside{width:330px;flex:0 0 330px;background:#29292c;border-radius:14px;padding:16px;position:sticky;top:120px;max-height:calc(100vh - 140px);overflow:auto}
aside table{border-collapse:collapse;width:100%;font-size:13px}
aside td,aside th{padding:3px 4px;border-bottom:1px solid #3a3a3e;text-align:left}
aside td.r,aside th.r{text-align:right;color:#efa5af}
#tip{position:absolute;pointer-events:none;background:#111d;border:1px solid #f4a2ac;border-radius:10px;padding:8px 11px;font-size:13px;max-width:260px;display:none;z-index:6;color:#f6f1e9}
#legend{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px;color:#e8ddd2;margin:10px 0}
#legend .sw{display:inline-block;width:14px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
#compareGrid{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin-top:10px}
figure{margin:0;background:#29292c;border-radius:14px;overflow:hidden;cursor:pointer}
figure canvas{display:block;width:100%;height:auto}
figcaption{padding:10px 12px;justify-content:space-between}
.kv{display:flex;justify-content:space-between;font-size:13px;padding:2px 0;border-bottom:1px solid #3a3a3e}
@media(max-width:900px){.layout{flex-direction:column}aside{width:auto;flex:none;position:static;max-height:none}#compareGrid{grid-template-columns:repeat(2,1fr)}button{font-size:13px}}
</style>
<header><h1>Make Alive · World roll</h1><nav id="seedNav"></nav>
<nav><button id="compareBtn" aria-pressed="false">Compare</button></nav></header>
<p id="seedTitle"></p>
<div class="row" id="layerNav"></div>
<div class="layout" id="mainView">
<div class="mapcol"><canvas id="map" width="960" height="960"></canvas><div id="tip"></div>
<div id="legend"></div><p class="note" id="hoverInfo">Hover the map for the thing under the cursor. Seed buttons switch worlds; layer pills show or hide map layers.</p></div>
<aside id="panel"></aside>
</div>
<section id="compareView" hidden><div id="compareGrid"></div></section>
<script type="application/json" id="world-data">@@WORLDS@@</script>
<script type="application/json" id="rules-data">@@RULES@@</script>
<script>
const WORLDS=JSON.parse(document.getElementById('world-data').textContent);
const RULES=JSON.parse(document.getElementById('rules-data').textContent);
const LAYERS=[["terrain","Terrain"],["water","Water"],["forest","Forest"],["farms","Farms"],["city","City areas"],["roads","Roads"],["pois","POIs"],["labels","Labels"]];
const DIST_COLORS={downtown:"#e4572e",old_town:"#f2a541",residential:"#f6e3ce",suburbs:"#d9b8e6",industrial:"#8d99ae",harbour:"#38b6c9",commercial_strip:"#ffd23f",civic:"#ef476f",park:"#7bc47f"};
const POI_COLORS={hospital:"#ff5964",police_station:"#4cc9f0",fire_station:"#ff8c42",school:"#ffd23f",pharmacy:"#7bf1a8",supermarket:"#ffb3c6",gas_station:"#f9dc5c",mall:"#c77dff",church:"#e0aaff",water_tower:"#90e0ef",power_plant:"#ffa62b",prison:"#6c757d",military_outpost:"#606c38",airfield:"#caf0f8",harbour_port:"#00b4d8",lighthouse:"#ffffff",dam:"#48cae4",radio_tower:"#adb5bd",campground:"#95d5b2",cabins:"#b08968",ranger_station:"#40916c",cemetery:"#ced4da",junkyard:"#9d8b6f",quarry:"#b7b7a4",bridge:"#ff7b00"};
const POI_CODE={hospital:"H",police_station:"Po",fire_station:"Fi",school:"Sc",pharmacy:"Ph",supermarket:"Su",gas_station:"Ga",mall:"Ma",church:"Ch",water_tower:"W",power_plant:"Pw",prison:"Pr",military_outpost:"Mi",airfield:"Ai",harbour_port:"Ha",lighthouse:"Li",dam:"Da",radio_tower:"Ra",campground:"Ca",cabins:"Cb",ranger_station:"Rg",cemetery:"Ce",junkyard:"Ju",quarry:"Qu",bridge:"Br"};
const layerOn={}; LAYERS.forEach(l=>layerOn[l[0]]=true);
let cur=0, comparing=false;
const canvas=document.getElementById('map'), ctx=canvas.getContext('2d');
const tip=document.getElementById('tip'), hoverInfo=document.getElementById('hoverInfo');
const seedNav=document.getElementById('seedNav'), layerNav=document.getElementById('layerNav');
const caches=new Map();
function cacheFor(w){
 if(caches.has(w.seed)) return caches.get(w.seed);
 const n=w.map.cols*w.map.rows, settle=new Int16Array(n).fill(-1), dist=new Array(n).fill(null), farm=new Int16Array(n).fill(-1);
 w.settlements.forEach((s,si)=>s.cells.forEach(c=>settle[c]=si));
 w.settlements.forEach(s=>s.districts.forEach(d=>d.cells.forEach(c=>dist[c]=d.type)));
 w.farms.forEach((f,fi)=>{const [c0,r0,c1,r1]=f.rect_cells; for(let r=r0;r<=r1;r++)for(let c=c0;c<=c1;c++)farm[r*w.map.cols+c]=fi;});
 const cc={settle,dist,farm}; caches.set(w.seed,cc); return cc;
}
function lerpColor(a,b,t){return [Math.round(a[0]+(b[0]-a[0])*t),Math.round(a[1]+(b[1]-a[1])*t),Math.round(a[2]+(b[2]-a[2])*t)];}
function heightColor(h){
 const stops=[[-40,[46,92,104]],[0,[58,118,128]],[30,[138,166,106]],[90,[169,173,109]],[180,[181,154,104]],[300,[154,122,90]],[500,[150,140,135]],[800,[235,235,235]]];
 if(h<=stops[0][0])return `rgb(${stops[0][1].join(',')})`;
 for(let i=1;i<stops.length;i++){if(h<=stops[i][0]){const t=(h-stops[i-1][0])/(stops[i][0]-stops[i-1][0]);return `rgb(${lerpColor(stops[i-1][1],stops[i][1],t).join(',')})`;}}
 return `rgb(${stops[stops.length-1][1].join(',')})`;
}
function smooth(pts){
 if(pts.length<3)return pts.slice();
 let p=pts;
 for(let k=0;k<2;k++){const q=[p[0]]; for(let i=0;i<p.length-1;i++){const a=p[i],b=p[i+1]; q.push([a[0]*0.75+b[0]*0.25,a[1]*0.75+b[1]*0.25]); q.push([a[0]*0.25+b[0]*0.75,a[1]*0.25+b[1]*0.75]);} q.push(p[p.length-1]); p=q;}
 return p;
}
function strokePath(c,pts,sx,sy){
 if(pts.length<2)return; c.beginPath(); c.moveTo(pts[0][0]*sx,pts[0][1]*sy);
 for(let i=1;i<pts.length;i++)c.lineTo(pts[i][0]*sx,pts[i][1]*sy); c.stroke();
}
function drawWorld(c,w,W,H,opts){
 const sx=W/(w.map.width_km*1000), sy=H/(w.map.height_km*1000), cw=W/w.map.cols, ch=H/w.map.rows;
 const beachSet=new Set(w.coast.beach_cells), cache=cacheFor(w);
 c.fillStyle="#23272a"; c.fillRect(0,0,W,H);
 for(let r=0;r<w.map.rows;r++){ const row=w.grid.water[r], hrow=w.grid.height_m[r], frow=w.grid.forest[r];
  for(let col=0;col<w.map.cols;col++){ const cell=r*w.map.cols+col, chw=row[col], x=col*cw, y=r*ch;
   if(chw==='S'||chw==='L'){ c.fillStyle=opts.water?heightColor(hrow[col]):"#39424a"; c.fillRect(x,y,cw+1,ch+1); }
   else{
    c.fillStyle=opts.terrain?heightColor(hrow[col]):"#71805c"; c.fillRect(x,y,cw+1,ch+1);
    if(opts.water&&beachSet.has(cell)){c.fillStyle="#e8d9a0"; c.fillRect(x,y,cw+1,ch+1);}
    if(opts.forest&&frow[col]==='1'){c.fillStyle="rgba(25,66,36,0.88)"; c.fillRect(x,y,cw+1,ch+1);}
    if(chw==='R'&&opts.water){c.fillStyle="#4db6d9"; c.fillRect(x,y,cw+1,ch+1);}
   }
  }
 }
 if(opts.farms){ for(const f of w.farms){ const [c0,r0,c1,r1]=f.rect_cells; const x=c0*cw,y=r0*ch,ww=(c1-c0+1)*cw,hh=(r1-r0+1)*ch;
   c.save(); c.beginPath(); c.rect(x,y,ww,hh); c.clip();
   c.fillStyle=f.kind==='crop'?"#c9c27a":"#a8c686"; c.fillRect(x,y,ww,hh);
   c.strokeStyle=f.kind==='crop'?"rgba(120,105,40,0.55)":"rgba(70,110,55,0.55)"; c.lineWidth=1; c.beginPath();
   const step=Math.max(4,cw*1.6); for(let d=-hh;d<ww;d+=step){c.moveTo(x+d,y+hh); c.lineTo(x+d+hh,y);}
   c.stroke(); c.restore();
   c.strokeStyle="rgba(60,60,40,0.7)"; c.strokeRect(x,y,ww,hh);
   if(f.farmstead){c.fillStyle="#7a4a2b"; c.beginPath(); c.arc(f.farmstead.at[0]*sx,f.farmstead.at[1]*sy,3,0,7); c.fill();}
 }}
 if(opts.city){ for(let r=0;r<w.map.rows;r++)for(let col=0;col<w.map.cols;col++){const cell=r*w.map.cols+col; const dt=cache.dist[cell]; if(dt){c.fillStyle=DIST_COLORS[dt]||"#ccc"; c.fillRect(col*cw,r*ch,cw+1,ch+1);}}
  c.strokeStyle="rgba(30,25,20,0.8)"; c.lineWidth=1; c.beginPath();
  for(let r=0;r<w.map.rows;r++)for(let col=0;col<w.map.cols;col++){const cell=r*w.map.cols+col; if(cache.settle[cell]<0)continue;
   const nb=[[1,0],[-1,0],[0,1],[0,-1]]; for(const [dc,dr] of nb){const nc=col+dc,nr=r+dr; const ni=(nc<0||nr<0||nc>=w.map.cols||nr>=w.map.rows)?-2:nr*w.map.cols+nc; if(ni===-2||cache.settle[ni]!==cache.settle[cell]){const x=col*cw,y=r*ch; if(dc===1){c.moveTo(x+cw,y);c.lineTo(x+cw,y+ch);} if(dc===-1){c.moveTo(x,y);c.lineTo(x,y+ch);} if(dr===1){c.moveTo(x,y+ch);c.lineTo(x+cw,y+ch);} if(dr===-1){c.moveTo(x,y);c.lineTo(x+cw,y);}}}}
  c.stroke();
 }
 if(opts.water){ c.lineCap="round"; c.lineJoin="round";
  for(const rv of w.rivers){ const lw=Math.max(1,rv.width_m*sx); c.strokeStyle="#4db6d9"; c.lineWidth=lw; strokePath(c,smooth(rv.polyline),sx,sy); }
 }
 if(opts.roads){ c.lineCap="round"; c.lineJoin="round";
  const order={local:0,main:1,highway:2};
  for(const rd of [...w.roads].sort((a,b)=>order[a.class]-order[b.class])){
   if(rd.class==='highway'){c.strokeStyle="#ffd23f"; c.lineWidth=Math.max(2,rd.width_m*sx);}
   else if(rd.class==='main'){c.strokeStyle="#f5f5f5"; c.lineWidth=Math.max(1.5,rd.width_m*sx);}
   else{c.strokeStyle="rgba(230,225,210,0.45)"; c.lineWidth=1; c.setLineDash([4,4]);}
   strokePath(c,smooth(rd.polyline),sx,sy); c.setLineDash([]);
  }
 }
 if(opts.pois){ const rad=Math.max(4,W*0.008); for(const p of w.pois){ const x=p.at[0]*sx,y=p.at[1]*sy;
   c.fillStyle=POI_COLORS[p.type]||"#ffd23f"; c.strokeStyle="#191919"; c.lineWidth=1.2;
   c.beginPath(); c.arc(x,y,rad,0,7); c.fill(); c.stroke();
   if(W>=500){c.fillStyle="#191919"; c.font=`bold ${Math.max(7,rad*1.1)}px system-ui`; c.textAlign="center"; c.textBaseline="middle"; c.fillText(POI_CODE[p.type]||"?",x,y+0.5);}
   if(opts.labels&&W>=500){c.font=`11px system-ui`; c.textAlign="left"; const label=p.label; c.lineWidth=3; c.strokeStyle="rgba(20,20,20,0.85)"; c.strokeText(label,x+rad+3,y); c.fillStyle="#fff"; c.fillText(label,x+rad+3,y);}
 }}
 if(opts.labels){ c.textAlign="center"; c.textBaseline="middle";
  for(const s of w.settlements){ const x=s.centre[0]*sx,y=s.centre[1]*sy; const title=s.name; const fs=W>=500?14:8;
   c.font=`bold ${fs}px system-ui`; c.lineWidth=4; c.strokeStyle="rgba(20,20,20,0.85)"; c.strokeText(title,x,y);
   c.fillStyle="#ffffff"; c.fillText(title,x,y);
  }
 }
 // scale bar (1 km) and north arrow
 const kmPx=1000*sx, bx=14, by=H-22;
 c.fillStyle="#f6f1e9"; c.fillRect(bx,by,kmPx,7); c.fillStyle="#222"; c.fillRect(bx+kmPx/2,by,kmPx/2,7);
 c.strokeStyle="#f6f1e9"; c.strokeRect(bx,by,kmPx,7);
 c.fillStyle="#f6f1e9"; c.font="12px system-ui"; c.textAlign="left"; c.fillText("1 km",bx,by-4);
 const nx=W-34,ny=34; c.strokeStyle="#f6f1e9"; c.beginPath(); c.arc(nx,ny,17,0,7); c.stroke();
 c.fillStyle="#f6f1e9"; c.beginPath(); c.moveTo(nx,ny-14); c.lineTo(nx-5,ny+4); c.lineTo(nx+5,ny+4); c.closePath(); c.fill();
 c.font="bold 12px system-ui"; c.textAlign="center"; c.fillText("N",nx,ny-23);
 c.strokeStyle="rgba(246,241,233,0.55)"; c.strokeRect(0.5,0.5,W-1,H-1);
}
function currentLayers(){return {terrain:layerOn.terrain,water:layerOn.water,forest:layerOn.forest,farms:layerOn.farms,city:layerOn.city,roads:layerOn.roads,pois:layerOn.pois,labels:layerOn.labels};}
function pct(v){return (Math.round(v*10)/10)+"%";}
function pl(n,w){return n+" "+w+(n===1?"":"s");}
function kv(k,v){return `<div class="kv"><span>${k}</span><b>${v}</b></div>`;}
function panelHTML(w){
 const s=w.summary, ty=RULES.settlements.types, pois=RULES.pois;
 let h=`<h2>Seed ${w.seed} · ${w.region_name}</h2>`;
 h+=`<p class="note">${pl(s.settlement_total,'settlement')} · ${pl(w.rivers.length,'river')} · ${pl(w.lakes.length,'lake')} · coast ${s.coast_edges.join(', ')||'none'} · ${s.mountains.present?('mountains '+s.mountains.side):'no mountains'}</p>`;
 h+=`<h3>Settlements by type (rolled / rule range)</h3>`;
 for(const t of Object.keys(ty).filter(k=>typeof ty[k]==='object')){const c=ty[t].count; h+=kv(t.replaceAll('_',' '), `${s.settlements_by_type[t]||0} <span style="color:#c4bdc0">/ ${c[0]}–${c[1]}</span>`);}
 h+=kv("total", `${s.settlement_total} <span style="color:#c4bdc0">/ ${RULES.settlements.total_count[0]}–${RULES.settlements.total_count[1]}</span>`);
 h+=`<h3>Districts (% of settled area)</h3>`;
 for(const [k,v] of Object.entries(s.districts_pct_of_settled).sort((a,b)=>b[1]-a[1])) h+=kv(k.replaceAll('_',' '), pct(v));
 h+=`<h3>POIs (rolled / rule range)</h3>`;
 for(const t of Object.keys(pois)){const c=pois[t].count; const n=s.poi_counts[t]||0; h+=kv(pois[t].label||t, `${n} <span style="color:#c4bdc0">/ ${c[0]}–${c[1]}</span>`);}
 h+=`<h3>Land use</h3>`;
 h+=kv("water", pct(s.land_use_pct.water)+" (sea "+pct(s.land_use_pct.sea)+", lakes "+pct(s.land_use_pct.lakes)+", rivers "+pct(s.land_use_pct.rivers)+")");
 h+=kv("forest", pct(s.land_use_pct.forest));
 h+=kv("farms", pct(s.land_use_pct.farms)+" of map · "+pct(s.land_use_pct.farms_of_flat_open)+" of flat open <span style=\"color:#c4bdc0\">/ "+RULES.farms.coverage_of_flat_open_pct[0]+"–"+RULES.farms.coverage_of_flat_open_pct[1]+"%</span>");
 h+=kv("farm fields / farmsteads", `${s.farm_field_count} / ${s.farm_stead_count}`);
 h+=kv("settlements", pct(s.land_use_pct.settlements));
 h+=kv("highest ground", s.max_height_m+" m");
 if(w.clamped_rules&&w.clamped_rules.length){h+=`<h3>Rules clamped / relaxed</h3>`; for(const c of w.clamped_rules)h+=`<p class="note">${c}</p>`;}
 h+=`<p class="note">District shares are rolled per settlement inside the mixes in world_rules.json, then grown as contiguous patches.</p>`;
 return h;
}
function legendHTML(){
 let h="";
 const sw=(col,txt)=>`<span><span class="sw" style="background:${col}"></span>${txt}</span>`;
 h+=sw("#2e7f8f","sea / lake")+sw("#8aa66a","low land")+sw("#9a7a5a","high land")+sw("#1f4d2a","forest")+sw("#c9c27a","crop (hatched)")+sw("#a8c686","pasture (hatched)")+sw("#e8d9a0","beach");
 for(const [k,v] of Object.entries(DIST_COLORS))h+=sw(v,k.replaceAll('_',' '));
 h+=sw("#ffd23f","highway")+sw("#f5f5f5","main road")+sw("#cccccc","local street hint")+sw("#4db6d9","river");
 h+=`<span>POIs: circles with initials (H hospital, Po police, Mi military, Br bridge, Ha harbour…), label beside the symbol when Labels is on.</span>`;
 return h;
}
function show(i){
 cur=i; const w=WORLDS[i];
 document.querySelectorAll('#seedNav button').forEach((b,j)=>b.setAttribute('aria-pressed', j===i?'true':'false'));
 document.getElementById('seedTitle').textContent=`Seed ${w.seed} · ${w.region_name}: ${pl(w.summary.settlement_total,'settlement')}, largest ${w.summary.largest_settlement?w.summary.largest_settlement.name+' ('+w.summary.largest_settlement.type+')':'none'}, ${pl(w.rivers.length,'river')}, ${pl(w.lakes.length,'lake')}`;
 document.getElementById('panel').innerHTML=panelHTML(w);
 document.getElementById('legend').innerHTML=legendHTML();
 drawWorld(ctx,w,canvas.width,canvas.height,currentLayers());
}
function setCompare(on){
 comparing=on;
 document.getElementById('compareBtn').setAttribute('aria-pressed',on?'true':'false');
 document.getElementById('mainView').hidden=on;
 document.getElementById('compareView').hidden=!on;
 if(on)buildCompare();
}
function buildCompare(){
 const grid=document.getElementById('compareGrid'); grid.replaceChildren();
 WORLDS.forEach((w,i)=>{
  const f=document.createElement('figure');
  const cv=document.createElement('canvas'); cv.width=320; cv.height=320;
  drawWorld(cv.getContext('2d'),w,320,320,{terrain:true,water:true,forest:true,farms:false,city:true,roads:true,pois:false,labels:false});
  const cap=document.createElement('figcaption');
  cap.innerHTML=`<span>Seed ${w.seed}</span><span>${w.summary.largest_settlement?w.summary.largest_settlement.name:''}</span>`;
  f.append(cv,cap);
  f.title=`Open seed ${w.seed}`;
  f.onclick=()=>{setCompare(false); show(i); window.scrollTo({top:0});};
  grid.append(f);
 });
}
WORLDS.forEach((w,i)=>{const b=document.createElement('button'); b.textContent=w.seed; b.setAttribute('aria-pressed',i===0?'true':'false'); b.onclick=()=>{setCompare(false); show(i);}; seedNav.append(b);});
LAYERS.forEach(([key,label])=>{const b=document.createElement('button'); b.textContent=label; b.setAttribute('aria-pressed','true'); b.onclick=()=>{layerOn[key]=!layerOn[key]; b.setAttribute('aria-pressed',layerOn[key]?'true':'false'); if(!comparing)drawWorld(ctx,WORLDS[cur],canvas.width,canvas.height,currentLayers());}; layerNav.append(b);});
document.getElementById('compareBtn').onclick=()=>setCompare(!comparing);
function hoverText(w,col,row){
 const cell=row*w.map.cols+col, cache=cacheFor(w), ch=w.grid.water[row][col], h=w.grid.height_m[row][col];
 const si=cache.settle[cell];
 let txt="";
 if(si>=0){const s=w.settlements[si]; txt=`${s.name} · ${s.type.replaceAll('_',' ')} · district: ${(cache.dist[cell]||'settlement').replaceAll('_',' ')}`;}
 else if(cache.farm[cell]>=0){const f=w.farms[cache.farm[cell]]; txt=`Farm field · ${f.kind}${f.farmstead?' · farmstead':''}`;}
 else if(ch==='S')txt="Sea";
 else if(ch==='L')txt="Lake";
 else if(ch==='R')txt="River";
 else if(w.coast.beach_cells.includes(cell))txt=`Beach · ${h} m`;
 else if(w.grid.forest[row][col]==='1')txt=`Forest · ${h} m`;
 else txt=`Land · ${h} m`;
 return txt;
}
canvas.addEventListener('mousemove',ev=>{
 const w=WORLDS[cur], rect=canvas.getBoundingClientRect();
 const x=(ev.clientX-rect.left)*(canvas.width/rect.width), y=(ev.clientY-rect.top)*(canvas.height/rect.height);
 const sx=canvas.width/(w.map.width_km*1000), sy=canvas.height/(w.map.height_km*1000);
 let best=null,bd=1e18;
 if(layerOn.pois)for(const p of w.pois){const dx=p.at[0]*sx-x,dy=p.at[1]*sy-y; const d=dx*dx+dy*dy; if(d<bd){bd=d;best=p;}}
 let txt;
 if(best&&bd<220){txt=`${best.name} · ${best.label} (${best.type})`;}
 else{
  const col=Math.floor(x/(canvas.width/w.map.cols)), row=Math.floor(y/(canvas.height/w.map.rows));
  if(col<0||row<0||col>=w.map.cols||row>=w.map.rows){tip.style.display='none'; return;}
  txt=hoverText(w,col,row);
 }
 hoverInfo.textContent=txt;
 tip.textContent=txt; tip.style.display='block';
 const wx=ev.clientX-rect.left, wy=ev.clientY-rect.top;
 tip.style.left=Math.min(wx+14,rect.width-180)+'px'; tip.style.top=(wy+14)+'px';
});
canvas.addEventListener('mouseleave',()=>{tip.style.display='none';});
show(0);
</script>
</body>
"""


def write_html(worlds, rules, out_path):
    worlds_json = json.dumps(worlds, separators=(",", ":"), ensure_ascii=True).replace("<", "\\u003c")
    rules_json = json.dumps(rules, separators=(",", ":"), ensure_ascii=True).replace("<", "\\u003c")
    html = HTML_TEMPLATE.replace("@@WORLDS@@", worlds_json).replace("@@RULES@@", rules_json)
    out_path.write_text(html, encoding="utf-8")
    return out_path


# ------------------------------------------------------------------ CLI

def parse_seeds(spec):
    seeds = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b)
            step = 1 if hi >= lo else -1
            seq = range(lo, hi + step, step)
        else:
            seq = [int(part)]
        for s in seq:
            if s not in seeds:
                seeds.append(s)
    return seeds


def main(argv=None):
    ap = argparse.ArgumentParser(description="P271 world roll: seeded worlds + HTML preview")
    ap.add_argument("--seeds", default="1-10", help="seed or range, e.g. 1-10 or 2,5,9")
    ap.add_argument("--rules", default=str(HERE / "world_rules.json"))
    ap.add_argument("--out", default=str(ROOT / "library" / "gated" / "world_roll"))
    ap.add_argument("--check", action="store_true", help="run world checks and print failures per seed")
    args = ap.parse_args(argv)
    rules = json.loads(Path(args.rules).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    seeds = parse_seeds(args.seeds)
    worlds = []
    any_fail = False
    for seed in seeds:
        world = roll_world(seed, rules)
        path = out / ("world_%d.json" % seed)
        path.write_text(json.dumps(world, indent=1), encoding="utf-8")
        worlds.append(world)
        print(describe(world))
        if world["clamped_rules"]:
            for c in world["clamped_rules"]:
                print("  clamped: %s" % c)
        if args.check:
            failures = check_world(world, rules)
            if failures:
                any_fail = True
                print("seed %d: CHECK FAILURES" % seed)
                for f in failures:
                    print("  FAIL: %s" % f)
            else:
                print("seed %d: check OK" % seed)
    html_path = write_html(worlds, rules, out / "world_roll.html")
    print("wrote %s (%d worlds embedded)" % (html_path, len(worlds)))
    return 1 if (args.check and any_fail) else 0


if __name__ == "__main__":
    sys.exit(main())
