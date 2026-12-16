"""P271: the world roll - a seeded top-level world builder with an HTML preview.

    python tools/P242_City_WaveFour/world/world_roll.py --seeds 1-10 --check
    python tools/P242_City_WaveFour/world/world_roll.py --seeds 3 --rules tools/P242_City_WaveFour/world/world_rules.json --out work/gated/world_roll

Plain Python 3.12, standard library only. Deterministic: every subsystem draws
from its own random.Random(int seed stream), candidate lists are always walked
in sorted cell order, and no decision ever depends on set/dict iteration order.

Writes one JSON per seed (grid, height, rivers, lakes, coast, forest,
settlements with districts as cell sets, farms, POIs, roads, summary,
clamped rules) plus one self-contained offline HTML preview
(world_roll.html) in the style of tools/P155_Hair_WaveThree/hair/hair_gallery.html.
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
ROOT = HERE.parent.parent.parent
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


def chaikin_smooth(points, iterations, factor):
    """Chaikin corner-cutting. Endpoints are preserved exactly, so a smoothed
    river still ends at its routed mouth (sea / lake / river / map edge)."""
    if len(points) < 3 or iterations <= 0:
        return [[float(x), float(y)] for x, y in points]
    pts = [[float(x), float(y)] for x, y in points]
    f = clamp(float(factor), 0.01, 0.49)
    for _ in range(int(iterations)):
        out = [pts[0]]
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            out.append([ax + (bx - ax) * f, ay + (by - ay) * f])
            out.append([ax + (bx - ax) * (1.0 - f), ay + (by - ay) * (1.0 - f)])
        out.append(pts[-1])
        pts = out
    return [[round(x, 1), round(y, 1)] for x, y in pts]


def labelled_components(cell_set, cols, rows, use8):
    """Connected components of a cell set, walked in sorted order (deterministic)."""
    nbrs = neighbours8 if use8 else neighbours4
    seen = set()
    comps = []
    for start in sorted(cell_set):
        if start in seen:
            continue
        comp = []
        stack = [start]
        seen.add(start)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in nbrs(cur, cols, rows):
                if nb in cell_set and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        comp.sort()
        comps.append(comp)
    return comps


def trace_boundary_loops(mask, cols, rows, want_cells=False):
    """Boundary loops of a boolean cell mask, as ordered grid-vertex polygons.

    Directed edges run clockwise around mask cells (same convention as the
    preview's woodland tracing). Deterministic: starts are walked in sorted
    order and pinch choices follow a fixed preference. With want_cells, each
    loop also returns the interior cell beside each edge, in edge order.
    """
    def is_m(cc, rr):
        return 0 <= cc < cols and 0 <= rr < rows and mask[rr * cols + cc]

    edge_map = {}

    def add(x1, y1, x2, y2, cell):
        edge_map.setdefault((x1, y1), []).append((x2, y2, cell))

    for r in range(rows):
        for c in range(cols):
            if not is_m(c, r):
                continue
            cell = idx_of(c, r, cols)
            if not is_m(c, r - 1):
                add(c, r, c + 1, r, cell)
            if not is_m(c + 1, r):
                add(c + 1, r, c + 1, r + 1, cell)
            if not is_m(c, r + 1):
                add(c + 1, r + 1, c, r + 1, cell)
            if not is_m(c - 1, r):
                add(c, r + 1, c, r, cell)

    def choose(lst, dx, dy):
        for pr in ((-dy, dx), (dy, -dx), (dx, dy), (-dx, -dy)):
            for i, e in enumerate(lst):
                if (e[0] - cur_x, e[1] - cur_y) == pr:
                    return lst.pop(i)
        return lst.pop(0)

    loops = []
    for start in sorted(edge_map):
        while edge_map.get(start):
            ex, ey, cell = edge_map[start].pop(0)
            pts = [start]
            cells = [cell]
            cur_x, cur_y = ex, ey
            guard = 0
            while guard < 400000:
                guard += 1
                pts.append((cur_x, cur_y))
                if (cur_x, cur_y) == start:
                    break
                lst = edge_map.get((cur_x, cur_y)) or []
                if not lst:
                    break
                nxt = choose(lst, cur_x - pts[-2][0], cur_y - pts[-2][1])
                cells.append(nxt[2])
                cur_x, cur_y = nxt[0], nxt[1]
            if len(pts) > 4 and pts[-1] == start:
                # cells holds one interior cell per edge (len == len(pts) - 1).
                loops.append((pts[:-1], cells) if want_cells else pts[:-1])
    return loops


def largest_rectangle_cells(mask, cols, rows):
    """Area (cells) of the largest axis-aligned all-true rectangle (histogram)."""
    heights = [0] * cols
    best = 0
    for r in range(rows):
        base = r * cols
        for c in range(cols):
            heights[c] = heights[c] + 1 if mask[base + c] else 0
        stack = []
        for i, h in enumerate(heights + [0]):
            while stack and stack[-1][1] > h:
                idx, hh = stack.pop()
                area = hh * (i - idx)
                if area > best:
                    best = area
            stack.append((i, h))
    return best


def sea_depth_profiles(sea, cols, rows, edges):
    """Per-edge shoreline penetration: consecutive sea cells from that edge.

    north/south profiles are indexed by column, west/east by row. A depth of
    0 means the sea does not touch that edge at that position (a headland
    reaching the border); the map dimension means it crosses the whole map.
    """
    profiles = {}
    chosen = set(edges or [])
    if "north" in chosen:
        profiles["north"] = [next((r for r in range(rows) if not sea[idx_of(c, r, cols)]), rows)
                             for c in range(cols)]
    if "south" in chosen:
        profiles["south"] = [next((k for k in range(rows) if not sea[idx_of(c, rows - 1 - k, cols)]), rows)
                             for c in range(cols)]
    if "west" in chosen:
        profiles["west"] = [next((c for c in range(cols) if not sea[idx_of(c, r, cols)]), cols)
                            for r in range(rows)]
    if "east" in chosen:
        profiles["east"] = [next((k for k in range(cols) if not sea[idx_of(cols - 1 - k, r, cols)]), cols)
                            for r in range(rows)]
    return profiles


def coast_depth_stats(sea, cols, rows, edges, cell_m=50):
    """Shoreline penetration stats, in cells.

    Samples are the per-edge penetration profiles. For a two-edge corner sea
    the 2.4 km of each profile nearest the shared corner is excluded: there
    the other edge's strip inflates consecutive counts (a column inside the
    west strip reads as a full-height south depth), which is not shoreline
    penetration. The corner diagonal penetration (axis steps from the corner
    to the first dry diagonal cell) still counts toward the deepest bay.
    On a straight band every sample is the band depth; on a wandering coast
    the samples spread from pinched headlands (0) to bay bottoms.
    """
    chosen = set(edges or [])
    profiles = sea_depth_profiles(sea, cols, rows, edges)
    exclude = int(round(2400 / cell_m)) if len(chosen) == 2 else 0
    depths = []
    for e, prof in profiles.items():
        vals = prof
        if exclude and len(chosen) == 2:
            if e in ("north", "south"):
                vals = prof[exclude:] if "west" in chosen else prof[:len(prof) - exclude]
            else:
                vals = prof[exclude:] if "north" in chosen else prof[:len(prof) - exclude]
        depths.extend(vals)
    max_cells = max(depths) if depths else 0
    if len(chosen) == 2:
        pairs = {(("north", "west"), (0, 0, 1, 1)), (("north", "east"), (cols - 1, 0, -1, 1)),
                 (("south", "west"), (0, rows - 1, 1, -1)), (("south", "east"), (cols - 1, rows - 1, -1, -1))}
        for pair, (cx, cy, dx, dy) in pairs:
            if set(pair) <= chosen:
                t = 0
                while (0 <= cx + dx * t < cols and 0 <= cy + dy * t < rows
                       and sea[idx_of(cx + dx * t, cy + dy * t, cols)]):
                    t += 1
                max_cells = max(max_cells, t)
    if not depths:
        return {"range_cells": 0, "std_cells": 0.0, "mean_cells": 0.0,
                "max_cells": max_cells, "count": 0}
    mean = sum(depths) / len(depths)
    var = sum((v - mean) ** 2 for v in depths) / len(depths)
    return {"range_cells": max(depths) - min(depths), "std_cells": math.sqrt(var),
            "mean_cells": mean, "max_cells": max_cells, "count": len(depths)}

def corner_turn_max(mask, cols, rows, edges, window=12, box_cells=80):
    """Sharpest shoreline turn (degrees) inside any sea-edge corner box.

    For each boundary point, the angle between the incoming chord (window
    cells back) and the outgoing chord (window cells ahead). A square L
    corner turns ~90 degrees at its single inner point; a curved bay shore
    spreads its turn out and stays low. Points on the map border (where the
    shore meets the edge, and the map's own corners) are excluded.
    """
    edge_set = set(edges or [])
    corners = []
    for hname, vname, corner in (("north", "west", (0, 0)), ("north", "east", (cols, 0)),
                                  ("south", "west", (0, rows)), ("south", "east", (cols, rows))):
        if hname in edge_set and vname in edge_set:
            corners.append(corner)
    if not corners:
        return 0.0
    best = 0.0
    for lp in trace_boundary_loops(mask, cols, rows):
        nn = len(lp)
        if nn < 2 * window + 1:
            continue
        for i in range(nn):
            p = lp[i]
            if not (0 < p[0] < cols and 0 < p[1] < rows):
                continue
            if not any(math.hypot(p[0] - cx, p[1] - cy) <= box_cells for cx, cy in corners):
                continue
            a = lp[(i - window) % nn]
            c = lp[(i + window) % nn]
            if not (0 < a[0] < cols and 0 < a[1] < rows and 0 < c[0] < cols and 0 < c[1] < rows):
                continue
            v1 = (p[0] - a[0], p[1] - a[1])
            v2 = (c[0] - p[0], c[1] - p[1])
            n1 = math.hypot(*v1)
            n2 = math.hypot(*v2)
            if not n1 or not n2:
                continue
            cosv = clamp((v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2), -1.0, 1.0)
            ang = math.degrees(math.acos(cosv))
            if ang > best:
                best = ang
    return best


def max_straight_run_cells(mask, cols, rows):
    """Longest straight run along the mask boundary, excluding map-border runs."""
    best = 0
    for lp0 in trace_boundary_loops(mask, cols, rows):
        # Rotate to a corner so a straight run crossing the trace start is seen whole.
        nn0 = len(lp0)
        lp = lp0
        for i0 in range(nn0):
            a = lp0[i0 - 1]
            b = lp0[i0]
            d = lp0[(i0 + 1) % nn0]
            if (b[0] - a[0], b[1] - a[1]) != (d[0] - b[0], d[1] - b[1]):
                lp = lp0[i0:] + lp0[:i0]
                break
        nn = len(lp)
        run = 0
        direction = None
        for i in range(nn):
            a = lp[i]
            b = lp[(i + 1) % nn]
            if (a[0] == b[0] and a[0] in (0, cols)) or (a[1] == b[1] and a[1] in (0, rows)):
                run = 0
                direction = None
                continue
            d = (b[0] - a[0], b[1] - a[1])
            if d == direction:
                run += 1
            else:
                direction = d
                run = 1
            if run > best:
                best = run
    return best


def cleanup_forest(forest, water_kind, cols, rows, cell_m, rules, protected=None, scores=None):
    """Remove tiny woods and fill tiny enclosed clearings, in place.

    Patches under min_patch_km2 go (8-connectivity: diagonal touches count as
    one wood). Dry clearings under fill_hole_under_km2 that are fully surrounded
    by forest are filled; a clearing touching the map border, water or a
    protected cell (settlement / farm field) is deliberate open ground and is
    never filled. Two passes, because filling can merge patches.

    Third pass rules (Nez, 12-14): no wood over max_single_wood_pct_of_map
    (trimmed lowest-score cells first, so the wood shrinks from its fringes),
    and no boundary straight run over max_straight_run_m (notches are bitten
    out of the longest run, one pass at a time, until none remains). Straight
    runs along the map border itself are not notched in - a wood may end at
    the border, but its inland edge must wander.
    """
    fcfg = rules["terrain"]["forest"]
    cell_km2 = cell_m * cell_m / 1e6
    min_patch = max(1, int(round(float(fcfg.get("min_patch_km2", 0.1)) / cell_km2)))
    min_hole = max(1, int(round(float(fcfg.get("fill_hole_under_km2", 0.05)) / cell_km2)))
    protected = set(protected) if protected else set()

    def patch_pass():
        changed = False
        forest_set = set(i for i, v in enumerate(forest) if v)
        for comp in labelled_components(forest_set, cols, rows, use8=True):
            if len(comp) < min_patch:
                for c in comp:
                    forest[c] = False
                changed = True
        background = set(i for i in range(cols * rows)
                         if water_kind[i] == "." and not forest[i] and i not in protected)
        for comp in labelled_components(background, cols, rows, use8=False):
            if len(comp) >= min_hole:
                continue
            touches_outside = False
            for c in comp:
                cc, rr = col_row(c, cols)
                if cc in (0, cols - 1) or rr in (0, rows - 1):
                    touches_outside = True
                    break
                for nb in neighbours4(c, cols, rows):
                    if water_kind[nb] != "." or nb in protected:
                        touches_outside = True
                        break
                if touches_outside:
                    break
            if touches_outside:
                continue
            for c in comp:
                forest[c] = True
            changed = True
        return changed

    for _ in range(2):
        if not patch_pass():
            break
    # No single wood over the cap: trim lowest-score cells (the fringes,
    # where the field barely crossed the threshold) until it fits.
    max_wood_cells = int(float(fcfg.get("max_single_wood_pct_of_map", 20)) / 100.0 * cols * rows)
    if max_wood_cells > 0:
        forest_set = set(i for i, v in enumerate(forest) if v)
        for comp in labelled_components(forest_set, cols, rows, use8=True):
            if len(comp) <= max_wood_cells:
                continue
            if scores is not None:
                ordered = sorted(comp, key=lambda j: (scores[j], j))
            else:
                mc = sum(col_row(j, cols)[0] for j in comp) / len(comp)
                mr = sum(col_row(j, cols)[1] for j in comp) / len(comp)
                ordered = sorted(comp, key=lambda j: (-dist_cells(j, idx_of(int(round(mc)), int(round(mr)), cols), cols), j))
            for j in ordered[:len(comp) - max_wood_cells]:
                forest[j] = False
    # No long straight boundary runs: bite a tapering notch out of the middle
    # of the longest interior run, then re-trace. Border runs are left alone.
    max_run = max(3, int(round(float(fcfg.get("max_straight_run_m", 700)) / cell_m)))
    inward_of = {(1, 0): (0, 1), (0, 1): (-1, 0), (-1, 0): (0, -1), (0, -1): (1, 0)}
    for _ in range(60):
        best_run = None
        for pts0, cells0 in trace_boundary_loops(forest, cols, rows, want_cells=True):
            # Rotate to a corner so a straight run crossing the trace start is seen whole.
            nn0 = len(pts0)
            pts, cells = pts0, cells0
            for i0 in range(nn0):
                a = pts0[i0 - 1]
                b = pts0[i0]
                d = pts0[(i0 + 1) % nn0]
                if (b[0] - a[0], b[1] - a[1]) != (d[0] - b[0], d[1] - b[1]):
                    pts = pts0[i0:] + pts0[:i0]
                    cells = cells0[i0:] + cells0[:i0]
                    break
            nn = len(pts)
            direction = None
            run_start = 0
            for k in range(nn + 1):
                a = pts[k % nn]
                b = pts[(k + 1) % nn]
                d = (b[0] - a[0], b[1] - a[1])
                border_seg = (a[0] == b[0] and a[0] in (0, cols)) or (a[1] == b[1] and a[1] in (0, rows))
                if border_seg or d != direction or k == nn:
                    if direction is not None and k - run_start > max_run:
                        cand = (k - run_start, direction,
                                [cells[(run_start + t) % nn] for t in range(k - run_start)])
                        if best_run is None or cand[0] > best_run[0]:
                            best_run = cand
                    direction = None if border_seg else d
                    run_start = k
                    if border_seg:
                        continue
        if best_run is None:
            break
        length, direction, run_cells = best_run
        dc, dr = inward_of[direction]
        centre = (length - 1) / 2.0
        span = max(length // 3, 1)
        for t, cell in enumerate(run_cells):
            off = abs(t - centre)
            if off > span:
                continue
            depth = max(1, 3 - int(off / max(span / 3.0, 1.0)))
            cc, rr = col_row(cell, cols)
            for s in range(depth):
                nc, nr = cc + dc * s, rr + dr * s
                if 0 <= nc < cols and 0 <= nr < rows:
                    forest[idx_of(nc, nr, cols)] = False
    for _ in range(2):
        if not patch_pass():
            break
    return forest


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
    """Sea as a level set of a smooth shore field - never an edge band.

    Each chosen edge gets a smooth 1-D depth field along it (a few sine
    harmonics over the whole edge, so penetration wanders hundreds of metres
    to kilometres between bays and headlands). A cell's sea score is its
    edge depth minus its distance inland from that edge. Two adjacent edges
    share a Gaussian depth peak at their corner (falling about one cell per
    cell near the diagonal), which makes the two shore curves tangent where
    they meet - one continuous bend around the corner, never an L. The sea is
    exactly the top sea_fraction_pct of cells by score, so the area lands
    on the roll whatever the field does; if the resulting shoreline does
    not wander enough (range / spread / deepest bay), the field amplitude
    is scaled up and recalibrated. Sea components that never touch a
    chosen edge are removed; tiny sea-surrounded land islets are filled.
    """
    water = rules["water"]
    n = cols * rows
    sea = [False] * n
    coast = [False] * n
    beach = [False] * n
    edges = []
    if rng.random() >= float(water["sea_chance"]):
        return sea, coast, beach, edges
    canon = ["north", "south", "west", "east"]
    k = rng.randint(int(water["sea_edge_count"][0]), int(water["sea_edge_count"][1]))
    k = clamp(k, 0, 2)
    if k == 2:
        pairs = [("north", "west"), ("north", "east"), ("south", "west"), ("south", "east")]
        chosen = set(rng.choice(pairs))
    elif k == 1:
        chosen = {rng.choice(canon)}
    else:
        chosen = set()
    edges = [e for e in canon if e in chosen]
    if not edges:
        return sea, coast, beach, edges

    target_cells = max(1, int(round(float(rng.uniform(
        float(water["sea_fraction_pct"][0]), float(water["sea_fraction_pct"][1]))) / 100.0 * n)))

    def make_field(dim):
        comps = []
        for cyc, amp in ((1, 0.65), (2, 0.35)):
            comps.append((cyc, amp, rng.uniform(0.0, 2.0 * math.pi)))

        def field(s, comps=comps, dim=dim):
            u = (s + 0.5) / dim
            return sum(a * math.sin(2.0 * math.pi * cy * u + ph) for cy, a, ph in comps)

        return field

    fields = {}
    for e in edges:
        fields[e] = make_field(cols if e in ("north", "south") else rows)
    # One guaranteed bay: a Gaussian depth bump on the first edge, grown
    # attempt by attempt in the calibration loop below if the rolled field
    # happens to have no bay deep enough for a port inside the margin.
    bay_edge = edges[0]
    bay_dim = cols if bay_edge in ("north", "south") else rows
    bay_w = 22.0
    bay_s = bay_dim // 2

    corner = None
    corner_s = {}
    if len(edges) == 2:
        west_side = "west" in edges
        north_side = "north" in edges
        h_edge = "north" if north_side else "south"
        v_edge = "west" if west_side else "east"
        corner = (h_edge, v_edge)
        corner_s = {h_edge: (0 if west_side else cols - 1),
                    v_edge: (0 if north_side else rows - 1)}
    # Bay centre: away from the ends, and (on a corner pair) at least 95 cells
    # from the shared corner so the bay's flanks stay out of the corner box.
    bay_lo, bay_hi = bay_dim // 4, bay_dim - bay_dim // 4
    if bay_edge in corner_s:
        if corner_s[bay_edge] == 0:
            bay_lo = max(bay_lo, 95)
        else:
            bay_hi = min(bay_hi, bay_dim - 1 - 95)
    if bay_lo > bay_hi:
        bay_lo, bay_hi = bay_dim // 4, bay_dim - bay_dim // 4
    bay_s = rng.randint(bay_lo, bay_hi)

    def clean_sea(mask):
        sea_set = set(i for i, v in enumerate(mask) if v)
        for comp in labelled_components(sea_set, cols, rows, use8=False):
            touches = False
            for cell in comp:
                c, r = col_row(cell, cols)
                if (("north" in edges and r == 0) or ("south" in edges and r == rows - 1)
                        or ("west" in edges and c == 0) or ("east" in edges and c == cols - 1)):
                    touches = True
                    break
            if not touches:
                for cell in comp:
                    mask[cell] = False
        max_island = int(round(float(water.get("sea_max_island_km2", 0.2)) * 1e6 / (cell_m * cell_m)))
        land_set = set(i for i, v in enumerate(mask) if not v)
        for comp in labelled_components(land_set, cols, rows, use8=False):
            if len(comp) >= max_island:
                continue
            touches = False
            for cell in comp:
                c, r = col_row(cell, cols)
                if c in (0, cols - 1) or r in (0, rows - 1):
                    touches = True
                    break
            if not touches:
                for cell in comp:
                    mask[cell] = True
        return mask

    edge_len_total = sum(cols if e in ("north", "south") else rows for e in edges)
    mean0 = target_cells / max(edge_len_total, 1)
    amp0 = 0.42 * mean0 + 8.0
    min_bay_m = float(water.get("sea_deepest_bay_min_m", 2000))
    min_range_m = float(water.get("coast_min_depth_range_m", 900))
    min_std_m = float(water.get("coast_min_depth_std_m", 250))
    desired_range_m = max(min_range_m, float(water.get("sea_shore_range_to_mean", 0.75)) * mean0 * cell_m)
    soft_k = 0.07
    best = None
    for attempt in range(10):
        amp = amp0 * (1.2 ** attempt)
        bay_peak = attempt * 9.0
        # Corner blend: both edge depth fields get the same Gaussian peak at
        # the shared corner. A peak falling at roughly one cell per cell near
        # the diagonal crossing makes the two shore curves tangent there, so
        # they meet as one continuous bend instead of an L's square corner.
        corner_w = clamp(1.2 * amp, 28.0, 44.0)
        corner_peak = 1.15 * corner_w

        def depth_e(e, s, amp=amp, corner_w=corner_w, corner_peak=corner_peak, bay_peak=bay_peak):
            v = amp * fields[e](s)
            if e in corner_s:
                t = (s - corner_s[e]) / corner_w
                v += corner_peak * math.exp(-t * t)
            if e == bay_edge and bay_peak:
                t = (s - bay_s) / bay_w
                v += bay_peak * math.exp(-t * t)
            return v

        scores = [0.0] * n
        for r in range(rows):
            for c in range(cols):
                vals = []
                for e in edges:
                    if e == "north":
                        vals.append(depth_e(e, c) - r)
                    elif e == "south":
                        vals.append(depth_e(e, c) - (rows - 1 - r))
                    elif e == "west":
                        vals.append(depth_e(e, r) - c)
                    else:
                        vals.append(depth_e(e, r) - (cols - 1 - c))
                if corner:
                    # Wide-temperature logsumexp union of the two strip
                    # scores: where the two shore lines cross, the level set
                    # is rounded over ~1/(k * |gradient difference|) cells
                    # (tens of cells here), so the corner reads as one
                    # continuous bay curve, never an L's square corner.
                    mx = max(vals)
                    combined = mx + math.log(sum(math.exp(0.035 * (x - mx)) for x in vals)) / 0.035
                elif len(vals) > 1:
                    mx = max(vals)
                    combined = mx + math.log(sum(math.exp(soft_k * (x - mx)) for x in vals)) / soft_k
                else:
                    combined = vals[0]
                scores[idx_of(c, r, cols)] = combined
        order = sorted(range(n), key=lambda i: (-scores[i], i))
        cand = [False] * n
        for i in order[:target_cells]:
            cand[i] = True
        cand = clean_sea(cand)
        best = cand
        stats = coast_depth_stats(cand, cols, rows, edges, cell_m)
        wandered = (stats["max_cells"] * cell_m >= min_bay_m
                    and stats["range_cells"] * cell_m >= desired_range_m
                    and stats["std_cells"] * cell_m >= min_std_m)
        absurd = (stats["max_cells"] > 0.62 * min(cols, rows)
                  and stats["range_cells"] * cell_m >= min_range_m
                  and stats["max_cells"] * cell_m >= min_bay_m)
        if wandered or absurd:
            break
    sea = best if best is not None else sea
    if corner:
        # Round the corner bend: Gaussian-smooth the sea mask inside the
        # corner box (border cells frozen) and re-threshold. The two strip
        # shores otherwise meet around a land wedge tip within a few cells,
        # reading as a square corner however wiggly the strips are.
        h_edge, v_edge = corner
        west_side = v_edge == "west"
        north_side = h_edge == "north"
        sigma = max(1.0, float(water.get("sea_corner_smooth_sigma_m", 400)) / cell_m)
        box = int(round(float(water.get("sea_corner_box_m", 4000)) / cell_m))
        c_lo = 0 if west_side else cols - 1 - box
        c_hi = box if west_side else cols - 1
        r_lo = 0 if north_side else rows - 1 - box
        r_hi = box if north_side else rows - 1
        rad = int(math.ceil(3.0 * sigma))
        kern = [math.exp(-(k * k) / (2.0 * sigma * sigma)) for k in range(-rad, rad + 1)]
        ksum = sum(kern)
        tmp = [0.0] * n
        for r in range(max(0, r_lo - rad), min(rows - 1, r_hi + rad) + 1):
            for c in range(max(0, c_lo - rad), min(cols - 1, c_hi + rad) + 1):
                s = 0.0
                for ki, kw in enumerate(kern):
                    cc = clamp(c + ki - rad, 0, cols - 1)
                    s += kw * (1.0 if sea[idx_of(cc, r, cols)] else 0.0)
                tmp[idx_of(c, r, cols)] = s / ksum
        smoothed = sea[:]
        for r in range(r_lo, r_hi + 1):
            for c in range(c_lo, c_hi + 1):
                if (west_side and c == 0) or (not west_side and c == cols - 1):
                    continue
                if (north_side and r == 0) or (not north_side and r == rows - 1):
                    continue
                s = 0.0
                for ki, kw in enumerate(kern):
                    rr = clamp(r + ki - rad, 0, rows - 1)
                    s += kw * tmp[idx_of(c, rr, cols)]
                smoothed[idx_of(c, r, cols)] = (s / ksum) >= 0.5
        sea = smoothed

    seg_cells = max(4, int(round(float(water.get("beach_stretch_m", 1200)) / cell_m)))
    beach_segs = {}
    for e in edges:
        dim = cols if e in ("north", "south") else rows
        nseg = max(1, int(math.ceil(dim / seg_cells)))
        beach_segs[e] = [rng.random() < float(water["beach_chance"]) for _ in range(nseg)]
    for i in range(n):
        if sea[i]:
            continue
        if not any(sea[nb] for nb in neighbours4(i, cols, rows)):
            continue
        coast[i] = True
        c, r = col_row(i, cols)
        best_edge = None
        best_d = None
        for e in edges:
            if e == "north":
                d, along = r, c
            elif e == "south":
                d, along = rows - 1 - r, c
            elif e == "west":
                d, along = c, r
            else:
                d, along = cols - 1 - c, r
            if best_d is None or d < best_d:
                best_d = d
                best_edge = (e, along)
        if best_edge is not None:
            e, along = best_edge
            seg = min(int(along / seg_cells), len(beach_segs[e]) - 1)
            if beach_segs[e][seg]:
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
    any_sea = any(sea)

    def ensure_mouth(path):
        """Extend a routed path until it provably ends in the sea, a lake,
        another river, or (sea-less maps only) the map edge. Returns
        (path, mouth) or None. Flood parents always lead to a sink, so the
        extension following them terminates; stepping onto another river's
        cell is a tributary mouth, recorded as 'river', never a dead end."""
        if not path:
            return None
        path = list(path)
        seen = set(path)
        cur = path[-1]

        def sink_kind(cell):
            if sea[cell]:
                return "sea"
            if lake[cell]:
                return "lake"
            if not any_sea:
                c, r = col_row(cell, cols)
                if c in (0, cols - 1) or r in (0, rows - 1):
                    return "edge"
            return None

        for _ in range(3000):
            kind = sink_kind(cur)
            if kind:
                return path, kind
            adj_sinks = [nb for nb in neighbours8(cur, cols, rows) if sea[nb] or lake[nb]]
            if adj_sinks:
                nxt = sorted(adj_sinks, key=lambda j: (filled[j], j))[0]
                path.append(nxt)
                return path, ("sea" if sea[nxt] else "lake")
            adj_rivers = sorted(nb for nb in neighbours8(cur, cols, rows) if nb in river_cells_all)
            if adj_rivers:
                path.append(adj_rivers[0])
                return path, "river"
            p = parent[cur]
            if p < 0 or p in seen:
                cands = sorted((filled[nb], nb) for nb in neighbours8(cur, cols, rows) if nb not in seen)
                if not cands:
                    return None
                nxt = cands[0][1]
            else:
                nxt = p
            path.append(nxt)
            seen.add(nxt)
            if nxt in river_cells_all:
                return path, "river"
            cur = nxt
        return None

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
            finished = ensure_mouth(path)
            if finished is None:
                continue
            placed = (source, finished[0], finished[1])
            break
        if placed is None:
            break
        source, path, mouth_value = placed
        used_sources.append(source)
        body = []
        for cell in path:
            if water_kind[cell] != ".":
                continue
            body.append(cell)
            water_kind[cell] = "R"
            river_cells_all.add(cell)
        w0 = rng.uniform(float(wr["river_width_m"][0]), float(wr["river_width_m"][1]))
        seeded.append({"path": path, "cells": body, "width_m": w0,
                       "width_downstream_m": w0 * rng.uniform(1.1, 1.5),
                       "mouth": mouth_value,
                       "source_cell": source})
    if len(seeded) < want:
        clamped.append("river: placed %d of %d rolled" % (len(seeded), want))
    return seeded, river_cells_all


# ------------------------------------------------------------------ forest

def build_forest(seed, cols, rows, rules, rng, heights, water_kind):
    """Contiguous woods: threshold a smooth low-frequency field.

    The combined field (mostly a coarse 9x9 lattice, lightly mixed with a finer
    one for organic edges) is ranked cell by cell; each dry cell scores its
    field rank plus a smooth height-band bonus, and the top N cells - N set by
    the summed band targets - become forest. Level sets of a smooth field are
    areas with soft edges and clearings where the field dips, never per-cell
    salt-and-pepper. cleanup_forest then removes patches under the rule size
    and fills enclosed clearings under the rule size. No per-cell random draws:
    the same seed gives the same woods on any PC.
    """
    fcfg = rules["terrain"]["forest"]
    bands = sorted(fcfg["by_height"], key=lambda b: float(b["max_m"]))
    low = ValueNoise(stream(seed, 220), int(fcfg.get("field_grid", 9)), int(fcfg.get("field_grid", 9)))
    mid_grid = int(fcfg.get("mid_field_grid", 25))
    mid = ValueNoise(stream(seed, 221), mid_grid, mid_grid)
    wob_grid = int(fcfg.get("wobble_field_grid", 41))
    wobble = ValueNoise(stream(seed, 222), wob_grid, wob_grid)
    mid_w = clamp(float(fcfg.get("mid_field_weight", 0.3)), 0.0, 0.85)
    wob_w = clamp(float(fcfg.get("wobble_field_weight", 0.15)), 0.0, 0.5)
    if mid_w + wob_w > 0.9:
        mid_w = 0.9 - wob_w
    trans = float(fcfg.get("height_transition_m", 100))

    def chance_at(h):
        for bi, band in enumerate(bands):
            if h <= float(band["max_m"]):
                if bi == 0:
                    return float(band["chance"])
                prev = bands[bi - 1]
                lo = float(prev["max_m"]) - trans / 2.0
                if h <= lo:
                    return float(prev["chance"])
                t = clamp((h - lo) / max(trans, 1e-6), 0.0, 1.0)
                t = t * t * (3.0 - 2.0 * t)
                return float(prev["chance"]) + (float(band["chance"]) - float(prev["chance"])) * t
        return float(bands[-1]["chance"])

    dry = [i for i in range(cols * rows) if water_kind[i] == "."]
    forest = [False] * (cols * rows)
    scores = [0.0] * (cols * rows)
    if not dry:
        return forest, scores
    raw = {}
    for i in dry:
        c, r = col_row(i, cols)
        u, v = c / max(cols - 1, 1), r / max(rows - 1, 1)
        raw[i] = ((1.0 - mid_w - wob_w) * low.sample(u, v) + mid_w * mid.sample(u, v)
                  + wob_w * wobble.sample(u, v))
    rank = {}
    for pos, i in enumerate(sorted(dry, key=lambda j: (raw[j], j))):
        rank[i] = pos / max(len(dry) - 1, 1)
    chances = {i: chance_at(float(heights[i])) for i in dry}
    target_total = int(round(sum(chances.values())))
    avg_chance = target_total / max(len(dry), 1)
    bonus_w = float(fcfg.get("height_bonus_weight", 0.5))
    for i in dry:
        scores[i] = rank[i] + bonus_w * (chances[i] - avg_chance)
    scored = sorted(dry, key=lambda i: (-scores[i], i))
    for i in scored[:target_total]:
        forest[i] = True
    cleanup_forest(forest, water_kind, cols, rows, int(rules["cell_m"]), rules, scores=scores)
    return forest, scores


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
                      allowed, slopes, forest, cell_m, clamped, edges=None):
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
    # Playable margin (third pass): every side, every type - no port-city
    # exception. A port centre sits inside the margin on a deep bay shore;
    # its footprint reaches toward the water but stays inside the margin.
    edge_margin = float(rules.get("playable_margin_m", scfg.get("edge_margin_m", 800)))
    map_w_m = cols * cell_m
    map_h_m = rows * cell_m
    _fallback_class = {"port_city": "city", "river_town": "town", "industrial_town": "town",
                       "market_town": "town", "mountain_village": "village",
                       "suburb": "village", "coastal_village": "village"}

    def size_class_of(pname):
        return cfg_of[pname].get("size_class", _fallback_class.get(pname, "town"))

    def side_distances(cell):
        c, r = col_row(cell, cols)
        return {"west": (c + 0.5) * cell_m, "east": map_w_m - (c + 0.5) * cell_m,
                "north": (r + 0.5) * cell_m, "south": map_h_m - (r + 0.5) * cell_m}

    def edge_ok(name, cell, radius_m, max_sector):
        # Footprint (centre distance minus worst-case sector reach) must clear
        # edge_margin_m on EVERY side, coast side included: the sea reaching
        # deep inland is what makes room for a port inside the margin.
        for side, d in side_distances(cell).items():
            need = radius_m * max_sector + edge_margin
            if d < need:
                return False
        return True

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
    # Size order, planned half: the largest planned settlement must be able to
    # reach largest_vs_town_factor (x safety, for coastal shrinkage) times any
    # town, towns are capped to that, and villages are capped below the
    # smallest town. Only the placement trim below can guarantee the placed
    # version; this keeps the trim small instead of savage.
    planned = [list(p) for p in planned]
    size_factor = float(scfg.get("largest_vs_town_factor", 2.0))
    planned_safety = float(scfg.get("largest_planned_safety", 1.15))
    if planned:
        li = max(range(len(planned)), key=lambda i: (planned[i][1], -planned[i][2]))
        town_idx = [i for i, p in enumerate(planned) if size_class_of(p[0]) == "town"]
        other_towns = [i for i in town_idx if i != li]
        adjusted = False
        if other_towns:
            want_largest = max(planned[li][1],
                               size_factor * planned_safety * max(planned[i][1] for i in other_towns))
            cap_largest = float(scfg.get("largest_boost_cap_km2", 5.0))
            if want_largest > cap_largest:
                want_largest = cap_largest
                for i in other_towns:
                    capped = cap_largest / (size_factor * planned_safety)
                    if planned[i][1] > capped:
                        planned[i][1] = capped
                        adjusted = True
            if abs(want_largest - planned[li][1]) > 1e-9:
                planned[li][1] = want_largest
                adjusted = True
        town_cap = planned[li][1] / (size_factor * planned_safety)
        for i in town_idx:
            if i != li and planned[i][1] > town_cap:
                planned[i][1] = town_cap
                adjusted = True
        town_areas = [planned[i][1] for i in town_idx]
        village_cap = float(scfg.get("village_max_km2", 0.3))
        if town_areas:
            village_cap = min(village_cap, 0.9 * min(town_areas))
        village_cap = max(village_cap, 0.05)
        for i, p in enumerate(planned):
            if i != li and size_class_of(p[0]) == "village" and p[1] > village_cap:
                p[1] = village_cap
                adjusted = True
        if adjusted:
            clamped.append("settlements.size_order: planned areas boosted/capped so the largest "
                           "settlement can reach %.1fx any town and villages stay smallest" % size_factor)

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
    placed_cells = set()  # FLASH-10: footprints must stay pairwise disjoint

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
        base_ratio = 0.55 if coastal_type else 0.72
        configs = []
        if is_suburb:
            configs = [(0, 1.0, base_ratio), (0, 1.8, base_ratio), (1, 1.8, base_ratio - 0.15)]
        else:
            configs = [(0, 1.0, base_ratio), (1, 1.0, base_ratio - 0.1), (1, 1.0, 0.35)]
            if name == "port_city":
                # A big port disc centred on a wiggly shore can fail the land
                # ratios above at every headland candidate; one last relaxed
                # pass (still edge-margin and spacing clean) keeps the city.
                configs.append((1, 1.0, 0.25))
        chosen = None
        for ci, (relaxed, gap_scale, ratio) in enumerate(configs):
            # Score every spacing-valid candidate, best first.
            scored = []
            for cell in sorted(allowed):
                if water_kind[cell] != ".":
                    continue
                if not needs_ok(name, cell, bool(relaxed)):
                    continue
                if not edge_ok(name, cell, radius_m, max(sector_factors)):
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
            for _neg, cand in scored[:900 if coastal_type else 400]:
                cells, geom = footprint(cand, radius_cells, sector_factors, cols, rows,
                                        [water_kind[i] == "." for i in range(cols * rows)])
                if geom <= 0:
                    continue
                cells_inside = True
                for j in cells:
                    for side, d in side_distances(j).items():
                        if d < edge_margin:
                            cells_inside = False
                            break
                    if not cells_inside:
                        break
                if not cells_inside:
                    continue
                # FLASH-10: nominal-radius spacing misses irregular sector
                # arms (up to 1.22x) and the suburb-parent skip, so reject
                # any footprint sharing a cell with a placed settlement.
                if placed_cells.intersection(cells):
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
        placed_cells.update(cells)
    # Size order, placed half (the guarantee): trimming keeps the cells nearest
    # each centre, so footprints stay compact discs. First every non-largest
    # settlement is capped to largest/factor; then villages are capped below
    # the smallest town. Runs before districts/roads, which read _cells.
    if placed:
        def apply_trim(rec, cap_cells):
            if cap_cells < 5 or len(rec["_cells"]) <= cap_cells:
                return False
            centre = rec["_centre_cell"]
            keep = sorted(rec["_cells"], key=lambda j: (dist_cells(j, centre, cols), j))[:cap_cells]
            if centre not in keep:
                keep.append(centre)
            keep.sort()
            rec["_cells"] = keep
            rec["_area_actual"] = len(keep) * cell_m * cell_m / 1e6
            rec["_radius_m"] = math.sqrt(max(len(keep), 1) * cell_m * cell_m / math.pi)
            return True

        largest_rec = max(placed, key=lambda s: (len(s["_cells"]), -s["_centre_cell"]))
        largest_cells = len(largest_rec["_cells"])
        trimmed = False
        for rec in placed:
            if rec is not largest_rec:
                trimmed = apply_trim(rec, int(largest_cells / size_factor)) or trimmed
        town_cells = [len(rec["_cells"]) for rec in placed if size_class_of(rec["type"]) == "town"]
        if town_cells:
            village_cap_cells = int(float(scfg.get("village_max_km2", 0.3)) * 1e6 / (cell_m * cell_m))
            village_cap_cells = min(village_cap_cells, int(0.95 * min(town_cells)))
            for rec in placed:
                if rec is not largest_rec and size_class_of(rec["type"]) == "village":
                    trimmed = apply_trim(rec, village_cap_cells) or trimmed
        if trimmed:
            clamped.append("settlements.size_order: placed footprints trimmed so the largest is at "
                           "least %.1fx any other settlement and villages are smallest" % size_factor)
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
    # Roads stay inside the playable margin (no exit roads are rolled): the
    # band within playable_margin_m of any edge is uncrossable for roads.
    playable_margin = float(rules.get("playable_margin_m", 800))
    margin_ok = []
    for i in range(n):
        c, r = col_row(i, cols)
        margin_ok.append(min((c + 0.5) * cell_m, (cols - c - 0.5) * cell_m,
                             (r + 0.5) * cell_m, (rows - r - 0.5) * cell_m) >= playable_margin)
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
            if not margin_ok[nb]:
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

def _farm_poly_area(pts):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2.0


def _farm_poly_bbox(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def _farm_point_in_poly(p, poly):
    px, py = p
    hit = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > py) != (b[1] > py) and px < a[0] + (py - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            hit = not hit
    return hit


def _farm_point_seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _farm_segments_cross(a, b, c, d):
    def side(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def within(p, q, r):
        return (min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9
                and min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9)

    s1, s2, s3, s4 = side(a, b, c), side(a, b, d), side(c, d, a), side(c, d, b)
    if s1 * s2 < 0 and s3 * s4 < 0:
        return True
    return ((s1 == 0 and within(a, b, c)) or (s2 == 0 and within(a, b, d))
            or (s3 == 0 and within(c, d, a)) or (s4 == 0 and within(c, d, b)))


def _farm_seg_dist(a, b, c, d):
    if _farm_segments_cross(a, b, c, d):
        return 0.0
    return min(_farm_point_seg_dist(a, c, d), _farm_point_seg_dist(b, c, d),
               _farm_point_seg_dist(c, a, b), _farm_point_seg_dist(d, a, b))


def _farm_poly_seg_dist(poly, a, b):
    if _farm_point_in_poly(a, poly) or _farm_point_in_poly(b, poly):
        return 0.0
    return min(_farm_seg_dist(p, q, a, b) for p, q in zip(poly, poly[1:] + poly[:1]))


def _farm_poly_poly_dist(pa, pb):
    if _farm_point_in_poly(pa[0], pb) or _farm_point_in_poly(pb[0], pa):
        return 0.0
    return min(_farm_seg_dist(a, b, c, d)
               for a, b in zip(pa, pa[1:] + pa[:1])
               for c, d in zip(pb, pb[1:] + pb[:1]))


def _farm_poly_rect_overlap(poly, x0, y0, x1, y1):
    for p in poly:
        if x0 + 1e-9 < p[0] < x1 - 1e-9 and y0 + 1e-9 < p[1] < y1 - 1e-9:
            return True
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if any(_farm_point_in_poly(c, poly) for c in corners):
        return True
    for a, b in zip(poly, poly[1:] + poly[:1]):
        for c, d in zip(corners, corners[1:] + corners[:1]):
            if _farm_segments_cross(a, b, c, d):
                return True
    return False


def _farm_convex_hull(points):
    pts = sorted(set((round(float(x), 6), round(float(y), 6)) for x, y in points))
    if len(pts) <= 1:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 1e-9:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 1e-9:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _farm_norm_angle(deg):
    a = float(deg)
    while a <= -90.0:
        a += 180.0
    while a > 90.0:
        a -= 180.0
    return a


def _farm_field_shape(w, h, angle_deg, rng):
    """Seeded irregular convex field outline in local coords around (0, 0).

    The long axis follows angle_deg (from +x toward +y/+z). Corners jitter and
    two road-parallel edges get an outward bulge, then the hull is scaled back
    to the rolled w*h area so field size/coverage stays calibrated.
    """
    hw, hh = float(w) / 2.0, float(h) / 2.0
    jx, jy = hw * rng.uniform(0.05, 0.13), hh * rng.uniform(0.05, 0.13)
    corners = [
        (-hw + rng.uniform(-jx, jx), -hh + rng.uniform(-jy, jy)),
        (hw + rng.uniform(-jx, jx), -hh + rng.uniform(-jy, jy)),
        (hw + rng.uniform(-jx, jx), hh + rng.uniform(-jy, jy)),
        (-hw + rng.uniform(-jx, jx), hh + rng.uniform(-jy, jy)),
    ]
    pts = list(corners)
    sides = [0, 1, 2, 3]
    for _ in range(2):
        side = sides.pop(rng.randrange(len(sides)))
        a, b = corners[side], corners[(side + 1) % 4]
        t = rng.uniform(0.28, 0.72)
        mx, my = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1.0
        out_mag = rng.uniform(0.05, 0.12) * min(w, h)
        pts.append((mx + dy / length * out_mag, my - dx / length * out_mag))
    hull = _farm_convex_hull(pts)
    if len(hull) < 5:
        cx0 = sum(p[0] for p in hull) / max(len(hull), 1)
        cy0 = sum(p[1] for p in hull) / max(len(hull), 1)
        a, b = hull[0], hull[1]
        mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        vx, vy = mx - cx0, my - cy0
        length = math.hypot(vx, vy) or 1.0
        hull = _farm_convex_hull(hull + [(mx + vx / length * min(w, h) * 0.15,
                                          my + vy / length * min(w, h) * 0.15)])
    area = abs(_farm_poly_area(hull))
    scale = math.sqrt(max(float(w) * float(h), 1.0) / max(area, 1e-9))
    gx = sum(p[0] for p in hull) / len(hull)
    gy = sum(p[1] for p in hull) / len(hull)
    ca, sa = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    return [((x - gx) * scale * ca - (y - gy) * scale * sa,
             (x - gx) * scale * sa + (y - gy) * scale * ca) for x, y in hull]


def build_farms(seed, cols, rows, rules, rng, heights, water_kind, forest, slopes,
                dist_settlement, dist_road, settlement_cells, cell_m, clamped, mountains=None,
                roads=None):
    fcfg = rules["farms"]
    n = cols * rows
    eligible = []
    eligible_set = set()
    forest_ps = prefix_sums(forest, cols, rows)
    playable_margin = float(rules.get("playable_margin_m", 800))
    for i in range(n):
        if water_kind[i] != "." or forest[i] or i in settlement_cells:
            continue
        # Playable margin: no farm cell within playable_margin_m of any edge.
        ci, ri = col_row(i, cols)
        if min((ci + 0.5) * cell_m, (cols - ci - 0.5) * cell_m,
               (ri + 0.5) * cell_m, (rows - ri - 0.5) * cell_m) < playable_margin:
            continue
        if heights[i] > float(fcfg["max_height_m"]) or slopes[i] > float(fcfg["max_slope_m_per_cell"]):
            continue
        if dist_settlement[i] * cell_m > float(fcfg["max_dist_to_settlement_m"]):
            continue
        if dist_road[i] * cell_m > float(fcfg["max_dist_to_road_m"]):
            continue
        # Open enough land, not one lucky cell - but loosened: the old 0.35
        # neighbourhood cap (with the old distances) left some maps with zero
        # eligible cells at all. Blocks still may not be planted in woods:
        # see max_field_forest_frac in try_fields.
        c, r = col_row(i, cols)
        c0, r0 = max(0, c - 2), max(0, r - 2)
        c1, r1 = min(cols - 1, c + 2), min(rows - 1, r + 2)
        local_forest = rect_sum(forest_ps, c0, r0, c1, r1) / max((c1 - c0 + 1) * (r1 - r0 + 1), 1)
        if local_forest > float(fcfg.get("max_local_forest_frac", 0.55)):
            continue
        eligible.append(i)
        eligible_set.add(i)
    # Target is a percent of the WHOLE map now (the number a reviewer sees),
    # scaled down smoothly when little land is eligible and capped as a share
    # of the eligible pool, so flat maps reach coverage_of_map_pct while
    # mountain-heavy maps stay at a few percent. See the _why keys in rules.
    land_cells = sum(1 for i in range(n) if water_kind[i] in (".", "R"))
    elig_land_frac = len(eligible) / max(land_cells, 1)
    full_at = float(fcfg.get("flatness_full_at_eligible_land_pct", 45)) / 100.0
    flat_power = float(fcfg.get("flatness_power", 2.0))
    flat_factor = clamp(elig_land_frac / max(full_at, 1e-6), 0.0, 1.0) ** flat_power
    coverage_roll = rng.uniform(float(fcfg["coverage_of_map_pct"][0]),
                                  float(fcfg["coverage_of_map_pct"][1]))
    desired_map_pct = coverage_roll * flat_factor
    cap_cells = len(eligible) * float(fcfg.get("coverage_of_eligible_cap_pct", 65)) / 100.0
    target = int(min(desired_map_pct / 100.0 * n, cap_cells))
    if mountains and mountains.get("present"):
        target = min(target, int(float(fcfg.get("mountain_map_cap_pct", 5)) / 100.0 * n))
    desired_map_pct = target / max(n, 1) * 100.0
    claimed = {}
    fields = []
    # Road geometry: every field's long axis follows its nearest road segment
    # and its polygon stays clear of all road corridors, water and settlements.
    road_cells = set()
    road_segs = []
    if roads is None:
        road_cells.update(i for i, d in enumerate(dist_road) if d == 0)
    else:
        for rd in roads:
            road_cells.update(rd.get("_cells", []))
            pts = rd.get("polyline") or []
            width = float(rd.get("width_m", 14.0))
            clearance = max(width / 2.0 + 3.0, 5.0)
            for a, b in zip(pts, pts[1:]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                if math.hypot(dx, dy) < 1e-6:
                    continue
                road_segs.append((float(a[0]), float(a[1]), float(b[0]), float(b[1]),
                                  math.degrees(math.atan2(dy, dx)), clearance,
                                  min(a[0], b[0]), min(a[1], b[1]),
                                  max(a[0], b[0]), max(a[1], b[1]),
                                  rd.get("class") != "local"))
    heading_segs = [seg for seg in road_segs if seg[10]] or road_segs
    hard_cell = [(water_kind[i] != "." or i in settlement_cells or i in road_cells)
                 for i in range(n)]
    square_bad = [(water_kind[i] != "." or i in settlement_cells) for i in range(n)]

    def nearest_road_seg(px, py, segs=None):
        best = None
        for seg in (road_segs if segs is None else segs):
            d = _farm_point_seg_dist((px, py), (seg[0], seg[1]), (seg[2], seg[3]))
            if best is None or d < best[0] - 1e-12:
                best = (d, seg)
        return best

    def poly_clear_of_roads(poly):
        minx, miny, maxx, maxy = _farm_poly_bbox(poly)
        for seg in road_segs:
            lim = seg[5]
            if (seg[6] > maxx + lim or seg[8] < minx - lim
                    or seg[7] > maxy + lim or seg[9] < miny - lim):
                continue
            if _farm_poly_seg_dist(poly, (seg[0], seg[1]), (seg[2], seg[3])) < lim - 1e-9:
                return False
        return True
    # Farmstead anchors first: eligible cells beside a road (with jitter),
    # greedily spaced apart. Field clusters are then planted around each
    # anchor in turn, so fields form belts at farmsteads along roads instead
    # of scattering evenly over every eligible clearing.
    anchor_jitter = {i: rng.uniform(0.0, 6.0) for i in eligible}
    anchor_order = sorted(eligible, key=lambda i: (dist_road[i] + anchor_jitter[i], dist_settlement[i], i))
    spacing_cells = float(fcfg.get("farmstead_anchor_spacing_m", 800)) / cell_m
    max_anchor_road = float(fcfg.get("farmstead_max_dist_to_road_m", 800)) / cell_m
    anchors = []
    for cand in anchor_order:
        if dist_road[cand] > max_anchor_road:
            continue
        if any(dist_cells(cand, a, cols) < spacing_cells for a in anchors):
            continue
        anchors.append(cand)
    cluster_cfg = fcfg.get("fields_per_farmstead", [3, 6])
    if isinstance(cluster_cfg, (list, tuple)):
        cluster_fields = rng.randint(int(cluster_cfg[0]), int(cluster_cfg[1]))
    else:
        cluster_fields = max(1, int(cluster_cfg))
    avg_field_cells = max(((float(fcfg["field_size_m"][0]) + float(fcfg["field_size_m"][1])) / 2.0 / cell_m) ** 2, 1.0)
    anchors_needed = int(target / max(avg_field_cells * cluster_fields, 1.0)) + 12 if target else 0
    anchors = anchors[:anchors_needed] if anchors_needed else []

    def try_fields(start_list, size_lo, size_hi, stop_fraction=1.0, anchor="center", min_eligible_frac=1.0,
                   max_fields=None, cluster_id=None, max_forest_frac=None):
        placed_here = 0
        jitter_deg = float(fcfg.get("row_jitter_deg", 6.0))
        gap_m = float(fcfg.get("field_gap_m", 50))
        for start in start_list:
            if len(claimed) >= target * stop_fraction:
                break
            if max_fields is not None and placed_here >= max_fields:
                break
            if start in claimed:
                continue
            wm = rng.uniform(size_lo, size_hi)
            hm = clamp(rng.uniform(size_lo, size_hi), wm * 0.6, wm * 1.4)
            sc, sr = col_row(start, cols)
            start_x, start_y = (sc + 0.5) * cell_m, (sr + 0.5) * cell_m
            near = nearest_road_seg(start_x, start_y, heading_segs)
            if anchor == "corner":
                wc = clamp(int(round(wm / cell_m)), 2, 12)
                hc = clamp(int(round(hm / cell_m)), 2, 12)
                base_x = start_x + (wc / 2.0 - 0.5) * cell_m
                base_y = start_y + (hc / 2.0 - 0.5) * cell_m
            else:
                base_x, base_y = start_x, start_y
            centers = [(base_x, base_y)]
            if near is not None:
                seg = near[1]
                ax, ay, bx, by = seg[0], seg[1], seg[2], seg[3]
                length = math.hypot(bx - ax, by - ay) or 1.0
                nx, ny = -(by - ay) / length, (bx - ax) / length
                t = clamp(((start_x - ax) * (bx - ax) + (start_y - ay) * (by - ay)) / (length * length), 0.0, 1.0)
                qx, qy = ax + (bx - ax) * t, ay + (by - ay) * t
                side_val = (start_x - qx) * nx + (start_y - qy) * ny
                sides = [1.0 if side_val >= 0 else -1.0] if abs(side_val) > 1e-6 else [1.0, -1.0]
                seg_rad = math.radians(seg[4])
                ux, uy = math.cos(seg_rad), math.sin(seg_rad)
                vx, vy = -uy, ux
                ext = 0.5 * (abs(nx * ux + ny * uy) * wm + abs(nx * vx + ny * vy) * hm) * 1.12
                for side in sides:
                    dist_c = seg[5] + ext + 1.0
                    for extra in (0.0, 0.35 * min(wm, hm)):
                        cx_c = qx + nx * side * (dist_c + extra)
                        cy_c = qy + ny * side * (dist_c + extra)
                        if all(math.hypot(cx_c - px, cy_c - py) > 0.5 for px, py in centers):
                            centers.append((cx_c, cy_c))
            placed = False
            for cx_c, cy_c in centers:
                near_c = nearest_road_seg(cx_c, cy_c, heading_segs)
                if near_c is not None:
                    angle_deg = _farm_norm_angle(near_c[1][4] + rng.uniform(-jitter_deg, jitter_deg))
                else:
                    angle_deg = _farm_norm_angle(rng.uniform(-90.0, 90.0))
                shape = _farm_field_shape(wm, hm, angle_deg, rng)
                poly = [(cx_c + px, cy_c + py) for px, py in shape]
                minx, miny, maxx, maxy = _farm_poly_bbox(poly)
                if (minx < playable_margin - 1e-9 or maxx > cols * cell_m - playable_margin + 1e-9
                        or miny < playable_margin - 1e-9 or maxy > rows * cell_m - playable_margin + 1e-9):
                    continue
                if road_segs and not poly_clear_of_roads(poly):
                    continue
                pc0 = max(0, int(math.floor(minx / cell_m)))
                pc1 = min(cols - 1, int(math.floor(maxx / cell_m)))
                pr0 = max(0, int(math.floor(miny / cell_m)))
                pr1 = min(rows - 1, int(math.floor(maxy / cell_m)))
                bad = False
                for r0 in range(pr0, pr1 + 1):
                    for c0 in range(pc0, pc1 + 1):
                        j0 = idx_of(c0, r0, cols)
                        if square_bad[j0]:
                            pad = 10.0 if j0 in settlement_cells else 0.25
                            if _farm_poly_rect_overlap(
                                    poly, c0 * cell_m - pad, r0 * cell_m - pad,
                                    (c0 + 1) * cell_m + pad, (r0 + 1) * cell_m + pad):
                                bad = True
                                break
                    if bad:
                        break
                if bad:
                    continue
                cells = []
                n_eligible = 0
                n_forest = 0
                for r0 in range(pr0, pr1 + 1):
                    for c0 in range(pc0, pc1 + 1):
                        j0 = idx_of(c0, r0, cols)
                        if not _farm_point_in_poly(((c0 + 0.5) * cell_m, (r0 + 0.5) * cell_m), poly):
                            continue
                        # Hard exclusions in every pass: claimed cells, water,
                        # settlements, road cells and the playable margin.
                        if j0 in claimed or hard_cell[j0]:
                            bad = True
                            break
                        if min((c0 + 0.5) * cell_m, (cols - c0 - 0.5) * cell_m,
                               (r0 + 0.5) * cell_m, (rows - r0 - 0.5) * cell_m) < playable_margin:
                            bad = True
                            break
                        cells.append(j0)
                        if j0 in eligible_set:
                            n_eligible += 1
                        if forest[j0]:
                            n_forest += 1
                    if bad:
                        break
                if bad or len(cells) < 4:
                    continue
                if n_eligible / max(len(cells), 1) < min_eligible_frac:
                    continue
                forest_cap = float(fcfg.get("max_field_forest_frac", 0.35)) if max_forest_frac is None else max_forest_frac
                if n_forest / max(len(cells), 1) > forest_cap:
                    continue
                gap_ok = True
                if fields and gap_m > 0:
                    for other in fields:
                        ox0, oy0, ox1, oy1 = _farm_poly_bbox(other["polygon"])
                        if (maxx + gap_m < ox0 or minx - gap_m > ox1
                                or maxy + gap_m < oy0 or miny - gap_m > oy1):
                            continue
                        if _farm_poly_poly_dist(poly, other["polygon"]) < gap_m - 1e-9:
                            gap_ok = False
                            break
                if not gap_ok:
                    continue
                if len(claimed) + len(cells) > target and len(claimed) >= target * 0.85:
                    continue
                cs = [col_row(j0, cols) for j0 in cells]
                rect = [min(c for c, _r0 in cs), min(r for _c, r in cs),
                        max(c for c, _r0 in cs), max(r for _c, r in cs)]
                fi = len(fields)
                for j0 in cells:
                    claimed[j0] = fi
                fields.append({"rect": rect, "_cells": cells, "cluster": cluster_id,
                               "kind": "crop" if rng.random() < float(fcfg["crop_chance"]) else "pasture",
                               "polygon": poly, "row_angle_deg": _farm_norm_angle(angle_deg)})
                placed_here += 1
                placed = True
                break
            if placed:
                continue

    cluster_radius = max(float(fcfg.get("farmstead_anchor_spacing_m", 800)), 900.0) / cell_m
    for ci, anch in enumerate(anchors):
        if len(claimed) >= target * 0.98:
            break
        local_starts = sorted(
            (i for i in eligible if dist_cells(i, anch, cols) <= cluster_radius),
            key=lambda i: (dist_cells(i, anch, cols), dist_road[i], i))
        try_fields(local_starts, float(fcfg["field_size_m"][0]), float(fcfg["field_size_m"][1]),
                   max_fields=cluster_fields, cluster_id=ci)
    if eligible and target and len(claimed) < target * 0.98:
        # Second pass at full field size but anchored on the start cell, to fill
        # gaps the centred rectangles skipped. (Tiny filler fields were tried in
        # v1 and read as confetti squares, with absurd farmstead counts.)
        rest = [i for i in eligible if i not in claimed]
        rest.sort(key=lambda i: (dist_road[i], dist_settlement[i], i))
        # Later passes keep full field sizes but tolerate rectangles that are
        # only mostly eligible (forest/date speckle inside the field is fine).
        try_fields(rest, float(fcfg["field_size_m"][0]), float(fcfg["field_size_m"][1]),
                   anchor="corner", min_eligible_frac=0.7, max_forest_frac=0.5)
        if len(claimed) < target * 0.98:
            rest = [i for i in eligible if i not in claimed]
            rest.sort(key=lambda i: (dist_road[i], dist_settlement[i], i))
            try_fields(rest, float(fcfg["field_size_m"][0]), float(fcfg["field_size_m"][1]),
                       anchor="center", min_eligible_frac=0.55, max_forest_frac=0.65)
    # One farmstead per planted cluster, on its first field (the field centred
    # on the anchor, so the farmstead sits in the middle of its belt). Spare
    # fallback fields (cluster None) get one farmstead per cluster-size fields.
    farmstead_fields = []
    seen_clusters = set()
    fallback_n = 0
    for fi, f in enumerate(fields):
        cid = f.get("cluster")
        if cid is not None:
            if cid not in seen_clusters:
                seen_clusters.add(cid)
                farmstead_fields.append(fi)
        else:
            if fallback_n % max(cluster_fields, 1) == 0:
                farmstead_fields.append(fi)
            fallback_n += 1
    if fields and not farmstead_fields:
        farmstead_fields = [len(fields) // 2]
    for fi in farmstead_fields:
        f = fields[fi]
        poly = f["polygon"]
        cx = sum(p[0] for p in poly) / len(poly)
        cy = sum(p[1] for p in poly) / len(poly)
        best_j = None
        best_d = None
        for j0 in f["_cells"]:
            cc, rr = col_row(j0, cols)
            d = math.hypot((cc + 0.5) * cell_m - cx, (rr + 0.5) * cell_m - cy)
            if best_d is None or d < best_d - 1e-12 or (abs(d - best_d) <= 1e-12 and j0 < best_j):
                best_d = d
                best_j = j0
        f["farmstead_cell"] = best_j
    actual_pct = (len(claimed) / len(eligible) * 100.0) if eligible else 0.0
    actual_map_pct = len(claimed) / max(n, 1) * 100.0
    if desired_map_pct > 0 and actual_map_pct < desired_map_pct * 0.9:
        clamped.append("farms.coverage: placed %.1f%% of the map (target %.1f%% after flatness scaling "
                       "of rolled %.1f%%; eligible %.1f%% of land)"
                       % (actual_map_pct, desired_map_pct, coverage_roll, elig_land_frac * 100.0))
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
    # Hard prerequisites for the "requires" POI rules. Absent prerequisite =
    # the POI is rolled as not present (count zero, no clamped note): a
    # lighthouse with no coast and a dam with no lake-fed river are not
    # compromises, they are impossibilities.
    any_coast = any(water_kind[i] == "." and dist_sea[i] <= 1 for i in range(n))
    _lake_set = set(lake_cells)
    dam_prereq = any(any(cell in _lake_set or any(nb in _lake_set for nb in neighbours8(cell, cols, rows))
                         for cell in riv["path"]) for riv in rivers_internal)
    req_ok = {"coast": any_coast, "lake_river": dam_prereq}
    forest_ps = prefix_sums(forest, cols, rows)
    open_flags = [(water_kind[i] == "." and not forest[i] and i not in settlement_cell_set and slopes[i] <= 20)
                  for i in range(n)]
    open_ps = prefix_sums(open_flags, cols, rows)

    playable_margin = float(rules.get("playable_margin_m", 800))

    def in_playable_margin(cell):
        c, r = col_row(cell, cols)
        return min((c + 0.5) * cell_m, (cols - c - 0.5) * cell_m,
                   (r + 0.5) * cell_m, (rows - r - 0.5) * cell_m) >= playable_margin

    def can_place(cell, min_sep=2):
        if water_kind[cell] != "." or cell in used or cell in farm_claimed:
            return False
        if not in_playable_margin(cell):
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
        # FLASH-11: suffix until unused. Counting only the exact base name
        # made the 3rd POI reuse "Name II".
        used_names = {p["name"] for p in pois}
        roman = {2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI",
                 7: "VII", 8: "VIII", 9: "IX", 10: "X"}
        n = 2
        candidate = name
        while candidate in used_names:
            candidate = "%s %s" % (name, roman.get(n, str(n)))
            n += 1
        return candidate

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
    def bridge_ok(c):
        # FLASH-09: a bridge landing must not sit on a farm field (normal
        # POIs already go through can_place, which rejects farm_claimed).
        return (water_kind[c] == "." and c not in used and c not in farm_claimed
                and in_playable_margin(c))

    for b in bridges:
        cell = b["at_cell"]
        if water_kind[cell] != ".":
            # Step to a dry neighbour of the first crossing cell.
            first = b["crosses_cells"][0] if b["crosses_cells"] else cell
            dry_nb = [nb for nb in neighbours4(first, cols, rows) if water_kind[nb] == "."]
            cell = dry_nb[0] if dry_nb else first
        if not bridge_ok(cell):
            # Landing in a farm / used / outside the margin: nearest dry
            # non-farm cell to the middle crossing cell, ties by cell id.
            crossings_b = b["crosses_cells"] or [cell]
            anchor = crossings_b[len(crossings_b) // 2]
            ac, ar = col_row(anchor, cols)
            cands = []
            for rr in range(max(0, ar - 3), min(rows, ar + 4)):
                for cc in range(max(0, ac - 3), min(cols, ac + 4)):
                    cand = idx_of(cc, rr, cols)
                    if bridge_ok(cand):
                        cands.append((dist_cells(cand, anchor, cols), cand))
            if not cands:
                continue
            cands.sort()
            cell = cands[0][1]
        if cell in used or not in_playable_margin(cell):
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
        req = cfg.get("requires")
        if req in req_ok and not req_ok[req]:
            want = 0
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
                # placed_n == 0 with the prerequisite present is a silent miss;
                # with it absent the roll above already set want = 0 (not present).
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
    sea_mask = [w == "S" for w in water_kind]
    cstats = coast_depth_stats(sea_mask, cols, rows, world_internal["edges"], cell_m)
    forest_set = set(i for i, v in enumerate(forest) if v)
    wood_sizes = [len(comp) for comp in labelled_components(forest_set, cols, rows, use8=True)]
    farm_mask = [False] * n
    for f in fields:
        for j in f["_cells"]:
            farm_mask[j] = True
    cell_km2 = cell_m * cell_m / 1e6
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
        "farms_of_map_pct": r2(farm_cells / n * 100.0),
        "farm_eligible_pct_of_map": r2(world_internal.get("farm_eligible_count", 0) / n * 100.0),
        "farm_eligible_pct_of_land": r2(world_internal.get("farm_eligible_count", 0)
                                         / max(n - sea_n - lake_n, 1) * 100.0),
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
        "coast_depth_range_m": int(round(cstats["range_cells"] * cell_m)),
        "coast_depth_std_m": int(round(cstats["std_cells"] * cell_m)),
        "coast_deepest_bay_m": int(round(cstats["max_cells"] * cell_m)),
        "largest_wood_pct_of_map": r2(max(wood_sizes, default=0) / max(n, 1) * 100.0),
        "largest_forest_rect_km2": r2(largest_rectangle_cells(forest, cols, rows) * cell_km2),
        "largest_farm_rect_km2": r2(largest_rectangle_cells(farm_mask, cols, rows) * cell_km2),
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
        raw_pts = [cell_centre(c, cols, cell_m) for c in rv["path"]]
        pts = chaikin_smooth(raw_pts,
                             int(rules["water"].get("river_smoothing_iterations", 2)),
                             float(rules["water"].get("river_smoothing_factor", 0.25)))
        length_m = sum(math.hypot(pts[j + 1][0] - pts[j][0], pts[j + 1][1] - pts[j][1]) for j in range(len(pts) - 1))
        rivers_out.append({
            "id": "river%d" % (i + 1),
            "polyline": pts,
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
        poly = [[r2(p[0]), r2(p[1])] for p in f["polygon"]]
        farms_out.append({
            "id": "farm%02d" % (i + 1), "kind": f["kind"], "rect_cells": f["rect"],
            "cells": sorted(f["_cells"]),
            "polygon": poly, "row_angle_deg": r2(f["row_angle_deg"]),
            "area_km2": r2(len(f["_cells"]) * cell_m * cell_m / 1e6),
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
    forest, forest_scores = build_forest(seed, cols, rows, rules, stream(seed, 50), heights, water_kind)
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
                               dist_sea, dist_river, allowed, slopes, forest, cell_m, clamped, edges)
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
        dist_settlement, dist_road_main, settlement_cells, cell_m, clamped, mountains,
        roads=roads)
    for cell in farm_claimed:
        forest[cell] = False
    # Settlement and farm clearing can shave woods into sub-minimum fragments;
    # clean again so the exported forest still has no patch under the rule
    # size and no tiny enclosed clearing (farm/settlement clearings are
    # protected and never filled).
    cleanup_forest(forest, water_kind, cols, rows, cell_m, rules,
                   protected=settlement_cells | set(farm_claimed.keys()), scores=forest_scores)
    pois = build_pois(seed, cols, rows, rules, stream(seed, 80), heights, water_kind, forest, slopes,
                      placed, roads, bridges, set(farm_claimed.keys()), dist_settlement, dist_road_main,
                      dist_sea, river_cells, rivers_internal, lake_cells, cell_m, clamped)
    internal = {
        "heights": heights, "water_kind": water_kind, "forest": forest,
        "edges": edges, "coast_cells": coast_cells, "beach_cells": beach_cells,
        "mountains": mountains, "lakes": lakes_internal, "rivers": rivers_internal,
        "placed": placed, "roads": roads, "fields": fields, "pois": pois,
        "farm_pct_flat_open": farm_pct, "farm_eligible_count": len(_elig),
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
    # FLASH-11: POI display names are unique.
    seen_poi_names = set()
    for p in world["pois"]:
        if p["name"] in seen_poi_names:
            failures.append("duplicate POI name %r (%s)" % (p["name"], p["id"]))
            break
        seen_poi_names.add(p["name"])
    # FLASH-09: no POI (bridge landings included) on a farm cell; farm cells
    # vs road cells are asserted again with the farms below.
    farm_cells_all = set()
    for f in world["farms"]:
        farm_cells_all.update(f.get("cells") or [])
    for p in world["pois"]:
        if p["cell"] in farm_cells_all:
            failures.append("POI %s (%s) is on a farm cell %d" % (p["name"], p["type"], p["cell"]))
            break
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
    # Every river ends in the sea, a lake, another river or the map edge.
    for rv in world["rivers"]:
        pts = rv.get("polyline") or []
        if len(pts) < 2:
            failures.append("river %s has no polyline" % rv.get("id"))
            continue
        ec = clamp(int(pts[-1][0] // cell_m), 0, cols - 1)
        er = clamp(int(pts[-1][1] // cell_m), 0, rows - 1)
        ecell = idx_of(ec, er, cols)
        mouth = rv.get("mouth")
        nb_water = [water_at(nb) for nb in neighbours4(ecell, cols, rows)]
        if mouth == "sea":
            ok = water_at(ecell) == "S" or "S" in nb_water
        elif mouth == "lake":
            ok = water_at(ecell) == "L" or "L" in nb_water
        elif mouth == "river":
            ok = water_at(ecell) == "R" or "R" in nb_water
        elif mouth == "edge":
            ok = ec in (0, cols - 1) or er in (0, rows - 1)
        else:
            ok = False
        if not ok:
            failures.append("river %s mouth '%s' does not end in sea/lake/river/edge (end cell %d)"
                            % (rv.get("id"), mouth, ecell))
    # Playable margin (Nez, third pass): the map edge is the playable limit.
    # No settlement, district, farm or POI cell within playable_margin_m of
    # ANY edge - coast side included, no exceptions - and highway/main roads
    # stay inside it too (no exit roads are rolled).
    scfg = rules["settlements"]
    margin = float(rules.get("playable_margin_m", scfg.get("edge_margin_m", 800)))

    def margin_violation(cells):
        for cell in cells:
            c, r = col_row(cell, cols)
            if min((c + 0.5) * cell_m, (cols - c - 0.5) * cell_m,
                   (r + 0.5) * cell_m, (rows - r - 0.5) * cell_m) < margin - 1e-9:
                return cell
        return None

    for s in world["settlements"]:
        bad = margin_violation(s["cells"])
        if bad is not None:
            failures.append("settlement %s violates playable margin %.0f m (cell %d)" % (s["name"], margin, bad))
        for d in s["districts"]:
            bad = margin_violation(d["cells"])
            if bad is not None:
                failures.append("district %s of %s violates playable margin %.0f m (cell %d)"
                                % (d["type"], s["name"], margin, bad))
                break
    farm_road_cells = set()
    for rd in world["roads"]:
        farm_road_cells.update(rd.get("cells", []))
    farm_settlement_cells = set()
    for s in world["settlements"]:
        farm_settlement_cells.update(s.get("cells", []))
    for f in world["farms"]:
        poly = [tuple(p) for p in f.get("polygon", [])]
        if len(poly) < 3:
            failures.append("farm %s has no polygon" % f["id"])
            continue
        margin_ok = True
        for p in poly:
            if (p[0] < margin - 1e-9 or p[0] > cols * cell_m - margin + 1e-9
                    or p[1] < margin - 1e-9 or p[1] > rows * cell_m - margin + 1e-9):
                failures.append("farm %s violates playable margin %.0f m" % (f["id"], margin))
                margin_ok = False
                break
        cells = f.get("cells")
        if cells:
            bad = margin_violation(cells)
            if bad is not None and margin_ok:
                failures.append("farm %s violates playable margin %.0f m (cell %d)" % (f["id"], margin, bad))
            for cell in cells:
                if water_at(cell) != ".":
                    failures.append("farm %s covers water cell %d" % (f["id"], cell))
                    break
                if cell in farm_settlement_cells or cell in farm_road_cells:
                    failures.append("farm %s covers road/settlement cell %d" % (f["id"], cell))
                    break
        angle = f.get("row_angle_deg")
        if (not isinstance(angle, (int, float)) or isinstance(angle, bool) or not math.isfinite(angle)):
            failures.append("farm %s has no numeric row_angle_deg" % f["id"])
        if len(poly) == 4 and all(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9
                                 for a, b in zip(poly, poly[1:] + poly[:1])):
            failures.append("farm %s is still an axis-aligned rectangle" % f["id"])
        for rd in world["roads"]:
            pts = rd.get("polyline") or []
            lim = float(rd.get("width_m", 0.0)) / 2.0 - 0.05
            if lim <= 0:
                continue
            hit = False
            for a, b in zip(pts, pts[1:]):
                if _farm_poly_seg_dist(poly, a, b) < lim:
                    failures.append("farm %s touches road %s" % (f["id"], rd["id"]))
                    hit = True
                    break
            if hit:
                break
    for p in world["pois"]:
        if margin_violation([p["cell"]]) is not None:
            failures.append("POI %s (%s) violates playable margin %.0f m" % (p["name"], p["type"], margin))
    for rd in world["roads"]:
        if rd["class"] == "local":
            continue
        bad = margin_violation(rd["cells"])
        if bad is not None:
            failures.append("road %s (%s) enters the playable margin %.0f m (cell %d); no exit roads are rolled"
                            % (rd["id"], rd["class"], margin, bad))
    # Coast shape: sea fraction in range, shoreline wandering (range/spread/
    # deepest bay), and no square corner where two sea edges meet.
    sea_edges = world["coast"].get("edges", [])
    sea_mask = [water_rows[r][c] == "S" for r in range(rows) for c in range(cols)]
    if sea_edges:
        wrules = rules["water"]
        sea_pct = sum(sea_mask) / max(cols * rows, 1) * 100.0
        flo, fhi = [float(v) for v in wrules["sea_fraction_pct"]]
        if sea_pct < flo - 1.5 or sea_pct > fhi + 1.5:
            failures.append("sea fraction %.1f%% of map outside rule range [%.0f, %.0f]%%" % (sea_pct, flo, fhi))
        cstats = coast_depth_stats(sea_mask, cols, rows, sea_edges, cell_m)
        if cstats["range_cells"] * cell_m < float(wrules["coast_min_depth_range_m"]):
            failures.append("coastline too straight: shoreline penetration range %.0f m < %.0f m"
                            % (cstats["range_cells"] * cell_m, float(wrules["coast_min_depth_range_m"])))
        if cstats["std_cells"] * cell_m < float(wrules["coast_min_depth_std_m"]):
            failures.append("coastline too straight: shoreline penetration std %.0f m < %.0f m"
                            % (cstats["std_cells"] * cell_m, float(wrules["coast_min_depth_std_m"])))
        if cstats["max_cells"] * cell_m < float(wrules["sea_deepest_bay_min_m"]):
            failures.append("no bay deep enough for a port inside the margin: deepest penetration %.0f m < %.0f m"
                            % (cstats["max_cells"] * cell_m, float(wrules["sea_deepest_bay_min_m"])))
        turn = corner_turn_max(sea_mask, cols, rows, sea_edges)
        if turn > float(wrules["coast_corner_max_turn_deg"]):
            failures.append("square coast corner: shoreline turns %.0f degrees in the corner box (max %.0f)"
                            % (turn, float(wrules["coast_corner_max_turn_deg"])))
    # Forest shape: no giant wood, no box-filling wood, no big forest
    # rectangle, no long straight wood edge. Farms: no merged super-rectangle.
    forest_mask = [world["grid"]["forest"][r][c] == "1" for r in range(rows) for c in range(cols)]
    fcfg = rules["terrain"]["forest"]
    cell_km2 = cell_m * cell_m / 1e6
    forest_set = set(i for i, v in enumerate(forest_mask) if v)
    wood_cap_pct = float(fcfg.get("max_single_wood_pct_of_map", 20))
    for comp in labelled_components(forest_set, cols, rows, use8=True):
        pct = len(comp) / max(cols * rows, 1) * 100.0
        if pct > wood_cap_pct:
            failures.append("single wood %.1f%% of map exceeds %.1f%% cap (%d cells)" % (pct, wood_cap_pct, len(comp)))
        cs = [col_row(j, cols)[0] for j in comp]
        rs = [col_row(j, cols)[1] for j in comp]
        bbox_cells = (max(cs) - min(cs) + 1) * (max(rs) - min(rs) + 1)
        if bbox_cells * cell_km2 >= 1.0 and len(comp) / max(bbox_cells, 1) > float(fcfg.get("max_component_fill_ratio", 0.88)):
            failures.append("wood fills its bounding box (fill %.2f over %.1f km2): rectangular block"
                            % (len(comp) / max(bbox_cells, 1), bbox_cells * cell_km2))
    frect = largest_rectangle_cells(forest_mask, cols, rows) * cell_km2
    if frect > float(fcfg.get("max_rect_km2", 4.0)):
        failures.append("largest forest rectangle %.2f km2 exceeds %.1f km2" % (frect, float(fcfg.get("max_rect_km2", 4.0))))
    frun = max_straight_run_cells(forest_mask, cols, rows) * cell_m
    if frun > float(fcfg.get("max_straight_run_m", 700)):
        failures.append("straight wood edge run %.0f m exceeds %.0f m" % (frun, float(fcfg.get("max_straight_run_m", 700))))
    farm_mask = [False] * (cols * rows)
    for f in world["farms"]:
        if f.get("cells") is not None:
            for j0 in f["cells"]:
                if 0 <= j0 < cols * rows:
                    farm_mask[j0] = True
            continue
        poly = [tuple(p) for p in f.get("polygon", [])]
        if len(poly) < 3:
            continue
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        c0 = max(0, int(math.floor(min(xs) / cell_m)))
        c1 = min(cols - 1, int(math.floor(max(xs) / cell_m)))
        r0 = max(0, int(math.floor(min(ys) / cell_m)))
        r1 = min(rows - 1, int(math.floor(max(ys) / cell_m)))
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                if _farm_point_in_poly(((c + 0.5) * cell_m, (r + 0.5) * cell_m), poly):
                    farm_mask[idx_of(c, r, cols)] = True
    farm_rect = largest_rectangle_cells(farm_mask, cols, rows) * cell_km2
    if farm_rect > float(rules["farms"].get("max_rect_km2", 0.8)):
        failures.append("largest farm rectangle %.2f km2 exceeds %.1f km2 (fields merged into a block)"
                        % (farm_rect, float(rules["farms"].get("max_rect_km2", 0.8))))
    # Size order: largest >= factor x every other settlement; villages smallest.
    if world["settlements"]:
        factor = float(scfg.get("largest_vs_town_factor", 2.0))
        fallback = {"port_city": "city", "river_town": "town", "industrial_town": "town",
                    "market_town": "town", "mountain_village": "village",
                    "suburb": "village", "coastal_village": "village"}
        def klass(t):
            return rules["settlements"]["types"].get(t, {}).get("size_class", fallback.get(t, "town"))
        sizes = sorted(((len(s["cells"]), s) for s in world["settlements"]), key=lambda t: (-t[0], t[1]["centre_cell"]))
        top_cells, top_s = sizes[0]
        for ncells, s in sizes[1:]:
            if top_cells < factor * ncells:
                failures.append("size order: largest %s (%d cells) is not %.1fx %s (%d cells)"
                                % (top_s["name"], top_cells, factor, s["name"], ncells))
                break
        town_sizes = [n for n, s in sizes if klass(s["type"]) == "town"]
        if town_sizes:
            smallest_town = min(town_sizes)
            for n, s in sizes:
                if klass(s["type"]) == "village" and n >= smallest_town:
                    failures.append("size order: village %s (%d cells) is not smaller than the smallest town (%d cells)"
                                    % (s["name"], n, smallest_town))
                    break
    # FLASH-10: settlement cell sets are pairwise disjoint.
    owner = {}
    for s in world["settlements"]:
        shared = None
        for c in s["cells"]:
            if c in owner:
                shared = (owner[c], s["name"], c)
                break
            owner[c] = s["name"]
        if shared:
            failures.append("settlements %s and %s share cell %d" % shared)
            break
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
    farm_map_pct = world["summary"]["land_use_pct"]["farms"]
    flo, fhi = rules["farms"]["coverage_of_map_pct"]
    if farm_map_pct > float(fhi) + 2.0:
        failures.append("farm coverage %.1f%% of map exceeds rule maximum %s%%" % (farm_map_pct, fhi))
    if world["terrain"].get("mountains", {}).get("present"):
        mcap = float(rules["farms"].get("mountain_map_cap_pct", 5))
        if farm_map_pct > mcap + 1.0:
            failures.append("farm coverage %.1f%% of map exceeds mountain-map cap %s%%" % (farm_map_pct, mcap))
    elig_land_pct = world["summary"].get("farm_eligible_pct_of_land", 0.0)
    full_at = float(rules["farms"].get("flatness_full_at_eligible_land_pct", 45))
    if (elig_land_pct >= full_at and not world["terrain"].get("mountains", {}).get("present")
            and farm_map_pct < float(flo) - 1.0 and "farms.coverage" not in clamped_tokens):
        failures.append("farm coverage %.1f%% of map below flat-map minimum %s%% (eligible land %.1f%%)"
                        % (farm_map_pct, flo, elig_land_pct))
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
 w.farms.forEach((f,fi)=>{ if(Array.isArray(f.cells)){ for(const cell of f.cells) farm[cell]=fi; return; } const [c0,r0,c1,r1]=f.rect_cells; for(let r=r0;r<=r1;r++)for(let c=c0;c<=c1;c++)farm[r*w.map.cols+c]=fi;});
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
    /* forest drawn below as filled woodland areas, not per-cell dots */
    if(chw==='R'&&opts.water){c.fillStyle="#4db6d9"; c.fillRect(x,y,cw+1,ch+1);}
   }
  }
 }
 if(opts.forest){
  // Filled woodland areas: trace each wood's boundary loop on the cell grid
  // (directed edges with forest on the inside), drop collinear points, then
  // fill all loops in one path with midpoint-quadratic smoothing, so edges
  // read as soft contour lines instead of a mosaic of square dots.
  const isF=(cc,rr)=>cc>=0&&rr>=0&&cc<w.map.cols&&rr<w.map.rows&&w.grid.forest[rr][cc]==='1';
  const edgeMap=new Map();
  const addEdge=(x1,y1,x2,y2)=>{const k=x1+','+y1; if(!edgeMap.has(k))edgeMap.set(k,[]); edgeMap.get(k).push([x1,y1,x2,y2]);};
  for(let r=0;r<w.map.rows;r++)for(let col=0;col<w.map.cols;col++){ if(!isF(col,r))continue;
   if(!isF(col,r-1))addEdge(col,r,col+1,r);
   if(!isF(col+1,r))addEdge(col+1,r,col+1,r+1);
   if(!isF(col,r+1))addEdge(col+1,r+1,col,r+1);
   if(!isF(col-1,r))addEdge(col,r+1,col,r);
  }
  const chooseEdge=(list,dx,dy)=>{ const prefs=[[-dy,dx],[dy,-dx],[dx,dy],[-dx,-dy]];
   for(const pr of prefs){ const ix=list.findIndex(e=>e[2]-e[0]===pr[0]&&e[3]-e[1]===pr[1]); if(ix>=0)return list.splice(ix,1)[0]; }
   return list.shift(); };
  const fpath=new Path2D();
  for(;;){
   let first=null;
   for(const list of edgeMap.values()){ if(list.length){first=list.shift(); break;} }
   if(!first)break;
   const sx0=first[0], sy0=first[1], pts=[[sx0,sy0]]; let e=first, guard=0;
   while(e&&guard++<100000){
    pts.push([e[2],e[3]]);
    if(e[2]===sx0&&e[3]===sy0)break;
    const lst=edgeMap.get(e[2]+','+e[3])||[];
    if(!lst.length){e=null; break;}
    e=chooseEdge(lst,e[2]-e[0],e[3]-e[1]);
   }
   if(pts.length<5||pts[pts.length-1][0]!==sx0||pts[pts.length-1][1]!==sy0)continue;
   pts.pop();
   const nn=pts.length, simp=[];
   for(let i=0;i<nn;i++){ const a=pts[(i+nn-1)%nn], b=pts[i], d=pts[(i+1)%nn];
    if((b[0]-a[0])*(d[1]-b[1])!==(b[1]-a[1])*(d[0]-b[0]))simp.push(b); }
   const use=simp.length>=4?simp:pts;
   if(use.length<4)continue;
   const P=use.map(q=>[q[0]*cw,q[1]*ch]);
   fpath.moveTo((P[P.length-1][0]+P[0][0])/2,(P[P.length-1][1]+P[0][1])/2);
   for(let i=0;i<P.length;i++){ const v=P[i], nx2=P[(i+1)%P.length]; fpath.quadraticCurveTo(v[0],v[1],(v[0]+nx2[0])/2,(v[1]+nx2[1])/2); }
   fpath.closePath();
  }
  c.fillStyle="rgba(25,66,36,0.88)"; c.fill(fpath,'evenodd');
 }
 if(opts.farms){ for(const f of w.farms){ const pts=f.polygon; if(!pts||pts.length<3) continue;
   const path=new Path2D(); path.moveTo(pts[0][0]*sx,pts[0][1]*sy);
   for(let i=1;i<pts.length;i++) path.lineTo(pts[i][0]*sx,pts[i][1]*sy);
   path.closePath();
   c.fillStyle=f.kind==='crop'?"#c9c27a":"#a8c686"; c.fill(path);
   c.save(); c.clip(path);
   const ang=(Number(f.row_angle_deg)||0)*Math.PI/180, ux=Math.cos(ang), uy=Math.sin(ang), nx=-uy, ny=ux;
   let minN=Infinity,maxN=-Infinity,minU=Infinity,maxU=-Infinity;
   for(const p of pts){const n0=p[0]*nx+p[1]*ny,u0=p[0]*ux+p[1]*uy; if(n0<minN)minN=n0; if(n0>maxN)maxN=n0; if(u0<minU)minU=u0; if(u0>maxU)maxU=u0;}
   const wstep=Math.max(4,cw*1.6)/Math.max(sx,1e-6);
   c.strokeStyle=f.kind==='crop'?"rgba(120,105,40,0.55)":"rgba(70,110,55,0.55)"; c.lineWidth=1; c.beginPath();
   for(let n0=minN+wstep*0.5;n0<maxN;n0+=wstep){
     c.moveTo((n0*nx+minU*ux)*sx,(n0*ny+minU*uy)*sy); c.lineTo((n0*nx+maxU*ux)*sx,(n0*ny+maxU*uy)*sy);
   }
   c.stroke(); c.restore();
   c.strokeStyle="rgba(60,60,40,0.7)"; c.lineWidth=1; c.stroke(path);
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
 if(opts.pois){ const rad=Math.max(4,W*0.008);
  // Town names win: measure every town label's box at this zoom first, and
  // skip any POI label that would collide with one (the POI symbol still
  // draws; only its text is dropped). Boxes already drawn for earlier POI
  // labels are avoided too, so centre POIs stop knotting into each other.
  let townBoxes=[];
  if(opts.labels&&W>=500){ c.font=`bold 14px system-ui`;
   for(const s of w.settlements){ const tx=s.centre[0]*sx, ty=s.centre[1]*sy, tw=c.measureText(s.name).width;
    townBoxes.push([tx-tw/2-3,ty-10,tx+tw/2+3,ty+10]); } }
  const poiBoxes=[];
  const hits=(b,boxes)=>boxes.some(o=>!(b[2]<o[0]||b[0]>o[2]||b[3]<o[1]||b[1]>o[3]));
  for(const p of w.pois){ const x=p.at[0]*sx,y=p.at[1]*sy;
   c.fillStyle=POI_COLORS[p.type]||"#ffd23f"; c.strokeStyle="#191919"; c.lineWidth=1.2;
   c.beginPath(); c.arc(x,y,rad,0,7); c.fill(); c.stroke();
   if(W>=500){c.fillStyle="#191919"; c.font=`bold ${Math.max(7,rad*1.1)}px system-ui`; c.textAlign="center"; c.textBaseline="middle"; c.fillText(POI_CODE[p.type]||"?",x,y+0.5);}
   if(opts.labels&&W>=500){c.font=`11px system-ui`; c.textAlign="left"; const label=p.label; const lw=c.measureText(label).width;
    const box=[x+rad+3,y-7,x+rad+3+lw,y+7];
    if(!hits(box,townBoxes)&&!hits(box,poiBoxes)){ poiBoxes.push(box);
     c.lineWidth=3; c.strokeStyle="rgba(20,20,20,0.85)"; c.strokeText(label,x+rad+3,y); c.fillStyle="#fff"; c.fillText(label,x+rad+3,y); } }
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
 h+=kv("forest", pct(s.land_use_pct.forest)+" · largest wood "+pct(s.largest_wood_pct_of_map||0)+" of map · forest rect "+(s.largest_forest_rect_km2||0)+" km²");
 h+=kv("coast (bay depth / wander)", (s.coast_deepest_bay_m||0)+" m deep · "+(s.coast_depth_range_m||0)+" m range · "+(s.coast_depth_std_m||0)+" m std");
 h+=kv("farms", pct(s.land_use_pct.farms)+" of map · "+pct(s.land_use_pct.farms_of_flat_open)+" of eligible <span style=\"color:#c4bdc0\">/ "+RULES.farms.coverage_of_map_pct[0]+"–"+RULES.farms.coverage_of_map_pct[1]+"% of map on flat land, cap "+RULES.farms.mountain_map_cap_pct+"% with mountains</span>");
 h+=kv("eligible farm land", pct(s.farm_eligible_pct_of_land)+" of land");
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
    ap.add_argument("--out", default=str(ROOT / "work" / "gated" / "world_roll"))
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
