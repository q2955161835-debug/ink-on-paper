"""Ordered pen ribbons from Hanzi Writer Data 2.0.1 or local pen samples.

Standard data: https://github.com/chanind/hanzi-writer-data (Arphic Public
License, see package/ARPHICPL.TXT in the unmodified downloaded archive).
"""
import hashlib
import json
import math
import os
import random
import tarfile
import tempfile
import urllib.request

import numpy as np

URL = "https://registry.npmjs.org/hanzi-writer-data/-/hanzi-writer-data-2.0.1.tgz"
DIGEST = "72baf3d82b114e60d6e40ea05f24d2262a05cd39d544e2f322ba2fceb7beff15"


def archive(cache, offline):
    target = cache / "hanzi.tgz"
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == DIGEST:
        return target
    if offline:
        raise ValueError("Missing stroke data. Run --prefetch --strokes online or use --trace-file.")
    with urllib.request.urlopen(URL, timeout=60) as response:
        payload = response.read(18 * 1024 * 1024)
    if hashlib.sha256(payload).hexdigest() != DIGEST:
        raise ValueError("Stroke package checksum mismatch.")
    cache.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as f:
        f.write(payload)
    os.replace(f.name, target)
    return target


def load(args, chars):
    wanted = {c for c in chars if '㐀' <= c <= '鿿' or 0xf900 <= ord(c) <= 0xfaff
              or 0x20000 <= ord(c) <= 0x323af}
    result = {}
    if args.trace_file:
        # Local captures use a unit square with origin at upper left, optional pressure.
        if args.trace_file.stat().st_size > 64 * 1024**2:
            raise ValueError("Trace file exceeds 64 MiB")
        raw = json.loads(args.trace_file.read_text(encoding="utf-8-sig"))
        if not isinstance(raw, dict):
            raise ValueError("Expected a dictionary of Hanzi trajectories")
        for ch in wanted.intersection(raw):
            strokes = raw[ch]
            if not isinstance(strokes, list) or not 0 < len(strokes) <= 128:
                raise ValueError(f"Invalid stroke count for {ch}")
            result[ch] = []
            for stroke in strokes:
                try:
                    a = np.asarray(stroke, dtype=float)
                except (ValueError, TypeError) as exc:
                    raise ValueError(f"Invalid trajectory for {ch}") from exc
                if (a.ndim != 2 or a.shape[1] not in (2, 3) or not 2 <= len(a) <= 8192
                        or not np.isfinite(a).all() or a.min() < 0 or a.max() > 1
                        or not np.diff(a[:, :2], axis=0).any()):
                    raise ValueError(f"Expected distinct x,y[,pressure] samples in [0,1] for {ch}")
                a[:, 1] = 1 - a[:, 1]
                result[ch].append(a)
    elif wanted:
        with tarfile.open(archive(args.cache, args.offline), 'r|gz') as files:
            names = {f"package/{c}.json": c for c in wanted}
            for member in files:
                if member.name in names and member.isfile():
                    medians = json.load(files.extractfile(member))["medians"]
                    result[names.pop(member.name)] = [
                        (np.asarray(line, dtype=float) + [0, 124]) / 1024 for line in medians]
                    if not names:
                        break
    if not args.trace_file:
        result = {ch: seat_ends(lines) for ch, lines in result.items()}
    missing = sorted(wanted - result.keys())
    if missing:
        print(f"Outline fallback for {len(missing)} unique characters: {''.join(missing[:30])}")
    return result


def seat_ends(lines):
    """Close small structural gaps where the source brush outlines originally met."""
    samples = [np.vstack([np.linspace(a, b, 1+max(1, int(np.linalg.norm(a-b)*65)))
                           for a, b in zip(line[:-1], line[1:])]) for line in lines]
    result = [line.copy() for line in lines]
    for i, line in enumerate(lines):
        if len(lines) == 1 or np.linalg.norm(np.diff(line, axis=0), axis=1).sum() < .185:
            continue
        others = np.vstack(samples[:i]+samples[i+1:])
        for tip, j in [(0, 1), (-1, -2)]:
            delta = others - line[tip]
            dist = np.linalg.norm(delta, axis=1)
            ix = dist.argmin()
            if .011 < dist[ix] < .059 and np.dot(unit(delta[ix]), unit(line[tip]-line[j])) > .36:
                result[i][tip] += delta[ix]*.88
    return result


def unit(v):
    return v / np.maximum(1e-8, np.linalg.norm(v, axis=-1, keepdims=True))


def smooth(p):
    # Round bends without overshooting, then sample at equal distances.
    for _ in range(2):
        q = p[1:] - p[:-1]
        p = np.vstack((p[0], np.stack((p[:-1]+.22*q, p[1:]-.22*q), axis=1).reshape(-1, 2), p[-1]))
    s = np.r_[0, np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum()]
    n = min(160, max(10, math.ceil(s[-1]*42)))
    t = np.linspace(0, 1, n)
    return np.column_stack([np.interp(s[-1]*t, s, col) for col in p.T]), t, s[-1]


def polygon(path, points):
    pts = points.tolist()
    path.moveTo(*pts[0])
    for point in pts[1:]:
        path.lineTo(*point)
    path.close()


def ribbon(c, p, radii, rgb, holes=()):
    tangent = unit(np.gradient(p, axis=0))
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    edge = normal * radii[:, None]
    path = c.beginPath()
    polygon(path, np.vstack((p+edge, p[-1]+tangent[-1]*radii[-1]*.6,
                             (p-edge)[::-1], p[0]-tangent[0]*radii[0]*.7)))
    # Negative subpaths expose the actual paper, including any lines underneath.
    for center, offset, width in holes:
        polygon(path, np.vstack((center+offset+width, (center+offset-width)[::-1])))
    c.setFillColorRGB(*rgb)
    c.drawPath(path, stroke=0, fill=1, fillMode=0 if holes else 1)


def channels(p, radii, amount, rng):
    """Short, tapered ink gaps aligned to the shaft, clear of both tips and tight bends."""
    t = np.linspace(0, 1, len(p))
    tangent = unit(np.gradient(p, axis=0))
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    bend = np.linalg.norm(np.gradient(tangent, axis=0), axis=1)
    best = np.argmax(radii * (1 - np.minimum(1, bend*3)) * np.sin(np.pi*t))
    span = rng.uniform(.11, .21) * (.6 + amount)
    holes = []
    for k in range(1 + int(amount > .54) + int(amount > .87)):
        middle = t[best] + rng.uniform(-.085, .085)
        mask = np.where((np.abs(t-middle) <= span*rng.uniform(.64, 1.12)) &
                        (t > .085) & (t < .92))[0]
        if len(mask) < 4:
            continue
        mask = mask[bend[mask] < .36]
        if len(mask) < 4:
            continue
        mask = max(np.split(mask, np.where(np.diff(mask) != 1)[0]+1), key=len)
        if len(mask) < 4:
            continue
        u = np.linspace(0, 1, len(mask))
        edge = normal[mask] * radii[mask, None]
        offset = edge * ([-.20, .24, -.58][k] + .07*np.sin(5*u + k))[:, None]
        width = edge * ((.053+.12*amount) * np.sin(np.pi*u) *
                        np.array([rng.uniform(.48, 1.18) for _ in u]))[:, None]
        holes.append((p[mask], offset, width))
    return holes


def bridge(c, start, end, scale, rgb, across):
    a, b = start[-1], end[0]
    dist = np.linalg.norm(b-a)
    reach = min(.34*dist, .115*scale)
    first = a + unit(a-start[-2])*reach
    last = b - unit(end[1]-b)*reach
    t = np.linspace(0, 1, 16)[:, None]
    p = (1-t)**3*a + 3*t*(1-t)**2*first + 3*t*t*(1-t)*last + t**3*b
    radius = scale * (.0032 + .0076 * (2*t[:, 0]-1)**2) * (.90 if across else 1)
    ribbon(c, p, radius, rgb)


class Trajectories:
    def __init__(self, args, chars):
        self.data = load(args, chars)
        self.join = args.join / 100
        self.dry = args.dry / 100
        self.custom = bool(args.trace_file)
        self.style = args.style
        self.seed = args.seed
        self.number = 0
        self.stats = dict(characters=0, strokes=0, links=0, across=0, dry=0)
        self.previous = None
        self.linked = False

    def draw(self, c, char, mag, rgb, weight, force, variation, pressure, lean, grid):
        self.number += 1
        self.stats["characters"] += 1
        rng = random.Random(self.seed + self.number*10939)
        links = random.Random(self.seed + self.number*22777)
        raw = self.data[char]
        slant, width = {"neat": (0, .033), "casual": (.046, .036),
                        "running": (.115, .049), "cursive": (.18, .043)}[self.style]
        if self.custom:
            slant = 0
            lean = 0
        width *= min(1.22, max(.77, (9 / len(raw))**.18))
        base = (width * (1 + (force-.5)*.48*pressure) + weight/mag) * mag / 2
        phases = [rng.random()*math.tau for _ in range(4)]
        last = None
        connected = False
        for k, stroke in enumerate(raw):
            self.stats["strokes"] += 1
            p, t, length = smooth(stroke[:, :2])
            x, y = p[:, 0]-.5, p[:, 1]-.5
            a, b, d, e = phases
            dx = lean*y + .024*np.sin(6*x+a) + .016*np.sin(8*y+b) + rng.uniform(-.009, .009)
            dy = .025*np.sin(6*y+d) + .016*np.sin(7*x+e) + rng.uniform(-.008, .008)
            p = np.column_stack((.94*x + slant*y + variation*dx,
                                 .36 + .94*y + variation*dy)) * mag
            if k == 0 and self.previous is not None and not grid:
                start = self.previous
                head = np.array([c.absolutePosition(*q) for q in p[:2]])
                gap = head[0]-start[-1]
                direction = unit(start[-1]-start[-2])
                natural = abs(gap[1]) > .13*mag or direction[0] < .66
                if (not self.linked and natural and .10*mag < gap[0] < .69*mag
                        and -.18*mag < gap[1] < .65*mag and np.linalg.norm(gap) < .78*mag
                        and links.random() < self.join*.78):
                    connected = True
                    c.saveState()
                    c.resetTransforms()
                    bridge(c, start, head, mag, rgb, True)
                    c.restoreState()
                    self.stats["across"] += 1
            if last is not None:
                dist = np.linalg.norm(p[0]-last[-1])/mag
                if .042 < dist < .20+.24*self.join and links.random() < self.join*(1-.95*dist):
                    bridge(c, last, p, mag, rgb, False)
                    self.stats["links"] += 1
            last = p
            # Nib loading: downstrokes are firmer; lifted ends taper faster.
            direction = unit(np.gradient(p, axis=0))
            down = np.maximum(0, -direction[:, 1])
            load_curve = .88 + .26*down + .14*np.sin(5*t+rng.uniform(-1.8, 1.8))
            if length < .17:
                load_curve *= .63 + .88*t
            if stroke.shape[1] == 3:
                arc = np.r_[0, np.linalg.norm(np.diff(stroke[:, :2], axis=0), axis=1).cumsum()]
                load_curve = .25+1.35*np.interp(t*arc[-1], arc, stroke[:, 2])
            taper = (1-.53*np.exp(-t*14)) * (1-rng.uniform(.53, .93)*np.exp((t-1)*10))
            radii = base * taper * (1+pressure*(load_curve-1))
            holes = []
            dry_rng = random.Random(self.seed + self.number*10103 + k)
            if length >= .28 and dry_rng.random() < self.dry*min(1, length*1.4):
                holes = channels(p, radii, self.dry, dry_rng)
                self.stats["dry"] += bool(holes)
            ribbon(c, p, radii, rgb, holes)
        self.linked = connected
        self.previous = np.array([c.absolutePosition(*q) for q in last[-2:]]) if not grid else None
