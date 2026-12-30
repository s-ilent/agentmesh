"""Dimension-driven architectural components. All input lengths are metres.
Host-side profile construction; generated meshes are local, reusable sources.
Visual representations only, not structural/airflow/fastener engineering.
"""
import math
import numpy as np
from shapely.geometry import Polygon, box, LineString
from .profiles import polygon, extrude


def _positive(*values):
    if not all(math.isfinite(v) and v > 0 for v in values):
        raise ValueError('Expected positive finite dimensions')


def structural_profile(kind, width, height, wall, *, lip=None):
    """Cross section centred in XY, extrusion runs along Z."""
    _positive(width, height, wall)
    if 2*wall >= min(width, height):
        raise ValueError('Wall closes profile')
    x, y = width/2, height/2
    t = wall
    if kind == 'tube':
        return polygon([(-x, -y), (x, -y), (x, y), (-x, y)], [[(-x+t, -y+t), (x-t, -y+t), (x-t, y-t), (-x+t, y-t)]])
    if kind == 'angle':
        return polygon([(-x, -y), (x, -y), (x, -y+t), (-x+t, -y+t), (-x+t, y), (-x, y)])
    if kind == 'i':
        return polygon([
            (-x, -y),
            (x, -y),
            (x, -y+t),
            (t/2, -y+t),
            (t/2, y-t),
            (x, y-t),
            (x, y),
            (-x, y),
            (-x, y-t),
            (-t/2, y-t),
            (-t/2, -y+t),
            (-x, -y+t)
        ])
    if kind == 'channel':
        l = 0.
    elif kind == 'slotted_rail':
        if lip is None:
            raise ValueError('Rail lip required')
        l = float(lip)
        _positive(l)
        if 2*(t+l) >= width:
            raise ValueError('Rail lips close slot')
    else:
        raise ValueError('Unknown structural profile')
    if not l:
        return polygon([(-x, -y), (x, -y), (x, y), (x-t, y), (x-t, -y+t), (-x+t, -y+t), (-x+t, y), (-x, y)])
    return polygon([
        (-x, -y),
        (x, -y),
        (x, y),
        (x-t-l, y),
        (x-t-l, y-t),
        (x-t, y-t),
        (x-t, -y+t),
        (-x+t, -y+t),
        (-x+t, y-t),
        (-x+t+l, y-t),
        (-x+t+l, y),
        (-x, y)
    ])


def tongue_joint(width, thickness, gap, engagement, tongue, clearance, gasket_height):
    """Two panel edge sections in XY, along Z. Tongue extends past seam.
    Engagement is depth inside receiver; gasket sits above tongue, between shoulders.
    """
    _positive(width, thickness, gap, engagement, tongue, clearance, gasket_height)
    h = thickness/2
    k = tongue/2
    g = gap
    d = g+engagement
    if k+clearance >= h or d+clearance >= g+width or gasket_height >= h-k-clearance:
        raise ValueError('Joint geometry exceeds panel envelope')
    left = polygon([(-width, -h), (0, -h), (0, -k), (d, -k), (d, k), (0, k), (0, h), (-width, h)])
    right = polygon([
        (g, -h),
        (g+width, -h),
        (g+width, h),
        (g, h),
        (g, k+clearance),
        (d+clearance, k+clearance),
        (d+clearance, -k-clearance),
        (g, -k-clearance)
    ])
    gasket = box(0, h-gasket_height, g, h)
    if any(a.intersection(b).area > 1e-14 for a, b in [(left, right), (left, gasket), (right, gasket)]):
        raise ValueError('Joint parts overlap')
    return left, right, gasket


def bracket_shape(foot, height, width, wall, slot_length, slot_width, slot_center, *, quarter_segments):
    """L angle with capsule through-slot in foot. X runs along foot, Y up, Z width."""
    _positive(foot, height, width, wall, slot_length, slot_width, slot_center)
    if type(quarter_segments) is not int or not 4 <= quarter_segments <= 64:
        raise ValueError('Invalid slot resolution')
    if (
        wall >= min(foot, height)
        or slot_length <= slot_width
        or slot_width >= width
        or slot_center-slot_length/2 <= wall
        or slot_center+slot_length/2 >= foot
    ):
        raise ValueError('Slot or flange exceeds bracket envelope')
    r = slot_width/2
    half = (slot_length-slot_width)/2
    aperture = LineString([(-half, 0), (half, 0)]).buffer(r, quad_segs=quarter_segments)
    return dict(
        kind='extrude',
        outline=[[0, 0], [foot, 0], [foot, wall], [wall, wall], [wall, height], [0, height]],
        depth=width,
        cuts=[dict(
            shape=dict(kind='extrude', outline=[list(p) for p in list(aperture.exterior.coords)[:-1]], depth=wall*3),
            position=[slot_center, wall/2, 0],
            rotation_deg=[90, 0, 0]
        )]
    ), float(aperture.area)


def build(spec):
    """Return (assembly manifest, named local mesh payloads, analytic receipt).
    Separate component groups retain authored placement; geometry files are
    content-independent named sources, reused by high and low when exact.
    """
    if spec.get('schema') != 1 or spec.get('units') != 'm':
        raise ValueError('Expected metre component spec')
    rows = spec['components']
    if not 1 <= len(rows) <= 64:
        raise ValueError('Component count exceeds budget')
    parts = []
    groups = []
    meshes = {}
    reports = {}
    materials = spec.get('materials', {'metal':{'recipe':'powder_coat'}, 'seal':{'recipe':'rubber'}})
    from .manifest import ID, resolve
    def mesh_part(key, region, depth, material, parent, **kw):
        mesh = extrude(region, depth)
        meshes[key+'.json'] = mesh
        parts.append(dict(
            id=key,
            parent=parent,
            shape=dict(kind='mesh_file', file='meshes/'+key+'.json'),
            material=material,
            **kw
        ))
        return mesh
    for row in rows:
        key = row['id']
        kind = row['kind']
        mat = row.get('material', 'metal')
        if not ID.fullmatch(key) or len(key) > 56 or key in reports:
            raise ValueError('Invalid/duplicate component id')
        groups.append(dict(id=key, position=row.get('position', [0, 0, 0]), rotation_deg=row.get('rotation_deg', [0, 0, 0])))
        if kind == 'profile':
            w, h, t, L = [float(row[k]) for k in ('width_m', 'height_m', 'wall_m', 'length_m')]
            _positive(L)
            region = structural_profile(row['profile'], w, h, t, lip=row.get('lip_m'))
            m = mesh_part(key+'.section', region, L, mat, key)
            reports[key] = dict(
                kind=kind,
                profile=row['profile'],
                area_m2=region.area,
                volume_m3=m['volume_m3'],
                triangles=m['triangle_count'],
                slot_width_m=w-2*(t+row['lip_m']) if row['profile'] == 'slotted_rail' else None
            )
        elif kind == 'joint':
            w, h, g, e, t, c, gh, L = [float(row[k]) for k in (
                'panel_width_m',
                'thickness_m',
                'gap_m',
                'engagement_m',
                'tongue_m',
                'clearance_m',
                'gasket_height_m',
                'length_m'
            )]
            _positive(L)
            a, b, s = tongue_joint(w, h, g, e, t, c, gh)
            for label, region, material in [
                ('tongue', a, mat),
                ('receiver', b, mat),
                ('gasket', s, row.get('gasket_material', 'seal'))
            ]:
                mesh_part(key+'.'+label, region, L, material, key)
            reports[key] = dict(
                kind=kind,
                shoulder_gap_m=g,
                engagement_m=e,
                side_clearance_m=c,
                tip_clearance_m=c,
                gasket_height_m=gh,
                section_overlap_m2=0.
            )
        elif kind == 'bracket':
            args = [float(row[k]) for k in (
                'foot_m',
                'height_m',
                'width_m',
                'wall_m',
                'slot_length_m',
                'slot_width_m',
                'slot_center_m'
            )]
            low, al = bracket_shape(*args, quarter_segments=8)
            high, ah = bracket_shape(*args, quarter_segments=32)
            parts.append(dict(id=key+'.angle', parent=key, shape=low, low_shape=low, high_shape=high, material=mat))
            foot, h, w, t, sl, sw, sc = args
            reports[key] = dict(
                kind=kind,
                slot_length_m=sl,
                slot_width_m=sw,
                slot_area_low_m2=al,
                slot_area_high_m2=ah,
                foot_end_margin_m=foot-sc-sl/2,
                flange_margin_m=sc-sl/2-t,
                side_margin_m=(w-sw)/2,
                inscribed_end_circle_diameter_low_m=sw*math.cos(math.pi/32)
            )
        elif kind == 'louvre':
            w, h, d, border, chord, th, angle, gap = [float(row[k]) for k in (
                'width_m',
                'height_m',
                'depth_m',
                'border_m',
                'blade_chord_m',
                'blade_thickness_m',
                'angle_deg',
                'min_gap_m'
            )]
            _positive(w, h, d, border, chord, th, gap)
            n = row['blade_count']
            a = math.radians(angle)
            if (
                type(n) is not int
                or not 1 <= n <= 128
                or not math.isfinite(angle)
                or abs(angle) >= 89
                or 2*border >= min(w, h)
            ):
                raise ValueError('Invalid louvre frame/count/angle')
            iw, ih = w-2*border, h-2*border
            projected = chord*abs(math.cos(a))+th*abs(math.sin(a))
            depth = chord*abs(math.sin(a))+th*abs(math.cos(a))
            pitch = ih/(n+1)
            edge_gap = pitch-projected/2
            between = pitch-projected
            if depth > d or edge_gap < gap or n > 1 and between < gap:
                raise ValueError('Louvre blades exceed depth or gap budget')
            region = polygon(
                [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)],
                [[(-iw/2, -ih/2), (iw/2, -ih/2), (iw/2, ih/2), (-iw/2, ih/2)]]
            )
            mesh_part(key+'.frame', region, d, mat, key)
            for i in range(n):
                parts.append(dict(
                    id=f'{key}.blade.{i:03d}',
                    parent=key,
                    shape=dict(kind='box', dimensions=[iw, chord, th]),
                    position=[0, -ih/2+(i+1)*pitch, 0],
                    rotation_deg=[angle, 0, 0],
                    material=mat
                ))
            reports[key] = dict(
                kind=kind,
                blade_count=n,
                opening_m=[iw, ih],
                pitch_m=pitch,
                blade_projected_width_m=projected,
                blade_depth_m=depth,
                edge_gap_m=edge_gap,
                interblade_gap_m=between if n > 1 else None,
                frontal_open_fraction=(ih-n*projected)/ih,
                frontal_open_area_m2=iw*(ih-n*projected),
                blade_ends_contact_frame=True
            )
        else:
            raise ValueError('Unknown component kind')
    if len(parts) > 512:
        raise ValueError('Part budget exceeded')
    manifest = dict(
        schema=1,
        units='m',
        id=spec.get('id', 'component-assembly'),
        parameters={},
        groups=groups,
        parts=parts,
        materials=materials,
        reference={'status':'authored-design', 'note':'Visual dimensional components, not engineered load/airflow ratings'}
    )
    resolve(manifest)
    if any(p['material'] not in materials for p in parts):
        raise ValueError('Missing component material')
    return manifest, meshes, dict(components=reports, part_count=len(parts), mesh_files=len(meshes))
