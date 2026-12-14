"""Planar DXF interchange with explicit units and orientation."""
from math import atan2, cos, degrees, hypot, radians, sin, tau
from pathlib import Path, PureWindowsPath
from dataclasses import replace
from uuid import uuid4

import ezdxf
from ezdxf import units
from ezdxf.colors import int2rgb

from cnc_lathe.appearance import Appearance, WEIGHTS
from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.project import Dimension, Layer, Line
from cnc_lathe.lettering import Lettering, outlined
from cnc_lathe.reference_image import ReferenceImage, image_to_png, load_image


def read_drawing(path: Path, *, assume_inches: bool, flip_y: bool):
    drawing = ezdxf.readfile(path)
    source_units = drawing.units or (units.IN if assume_inches else 0)
    if source_units == 0:
        raise ValueError("Drawing units are unspecified. Select Assume inches to proceed.")
    factor = units.conversion_factor(source_units, units.IN)
    layers = {}
    mapped_names = {}
    entities = []

    def planar(point):
        if abs(point.z) > 1e-9:
            raise ValueError("Only DXF geometry in the XY plane is supported.")
        return point.x * factor, point.y * factor

    def layer_name(name):
        key = name.casefold()
        if key in mapped_names:
            return mapped_names[key]
        mapped = "Drawing" if key == "0" else name
        stem = mapped
        suffix = 2
        while mapped.casefold() in {layer.casefold() for layer in layers}:
            mapped = f"{stem} ({suffix})"
            suffix += 1
        mapped_names[key] = mapped
        if mapped not in layers:
            definition = drawing.layers.get(name)
            color = definition.rgb
            layers[mapped] = Layer(mapped, visible=not definition.is_off() and not definition.is_frozen(),
                                   locked=definition.is_locked(),
                                   color="#%02x%02x%02x" % tuple(color) if color else None,
                                   style={"DASHED": "Dash", "DOTTED": "Dot"}.get(
                                       definition.dxf.linetype.upper(), "Solid"),
                                   weight=definition.dxf.lineweight if definition.dxf.lineweight in WEIGHTS else 0)
        return mapped

    def add_segment(start, end, layer):
        a, b = planar(start), planar(end)
        sign = -1 if flip_y else 1
        entities.append(Line(a[0], a[1] * sign, b[0], b[1] * sign, layer=layer))

    def add_polyline_segment(part, layer):
        if part.dxftype() == "LINE":
            add_segment(part.dxf.start, part.dxf.end, layer)
        elif part.dxftype() == "ARC" and part.dxf.extrusion.isclose((0, 0, 1)):
            x, y = planar(part.dxf.center)
            radius = part.dxf.radius * factor
            start = part.dxf.start_angle
            span = (part.dxf.end_angle - start) % 360
            entity = Curve(x, y, radius, radius, start=start, sweep=span, layer=layer)
            entities.append(entity.mirror() if flip_y else entity)
        else:
            raise ValueError(f"Unsupported {part.dxftype()} segment in polyline.")

    def expand(items, inherited="0", stack=()):
        for item in items:
            layer = inherited if item.dxf.layer == "0" else item.dxf.layer
            if item.dxftype() != "INSERT":
                yield item,layer
                continue
            name = item.dxf.name.casefold()
            if name in stack or len(stack) >= 32:
                raise ValueError("DXF contains a recursive or excessively nested block reference.")
            if item.block() is None:
                raise ValueError(f"Missing DXF block: {item.dxf.name}")

            def skipped(entity,reason):
                raise ValueError(f"Unsupported transformation for DXF block entity {entity.dxftype()}: {reason}")

            instances = item.multi_insert() if item.mcount > 1 else (item,)
            for instance in instances:
                yield from expand(instance.virtual_entities(skipped_entity_callback=skipped),layer,(*stack,name))

    for item, source_layer in expand(drawing.modelspace()):
        prior_count = len(entities)
        kind = item.dxftype()
        layer = layer_name(source_layer)
        if kind == "LINE":
            add_segment(item.dxf.start, item.dxf.end, layer)
        elif kind in ("POLYLINE", "LWPOLYLINE"):
            for part in item.virtual_entities():
                add_polyline_segment(part, layer)
        elif kind == "SPLINE":
            spline = item.construction_tool()
            if spline.degree not in (1,2,3) or spline.is_rational:
                raise ValueError("Only nonrational DXF splines of degree one through three are supported.")
            try:
                spans = list(spline.bezier_decomposition())
            except (TypeError, ValueError) as error:
                raise ValueError("DXF spline must be clamped for exact cubic decomposition.") from error
            for span in spans:
                sign = -1 if flip_y else 1
                points = [(x,sign*y) for x,y in map(planar,span)]
                if len(points) == 2:
                    entities.append(Line(*points[0],*points[1],layer=layer))
                    continue
                if len(points) == 3:
                    a,b,c = points
                    points = [a,tuple(x+2*(y-x)/3 for x,y in zip(a,b)),
                              tuple(x+2*(y-x)/3 for x,y in zip(c,b)),c]
                entities.append(Bezier(*(value for point in points for value in point),layer=layer))
        elif kind in ("CIRCLE", "ARC", "ELLIPSE"):
            normal = item.dxf.extrusion
            if not (normal.isclose((0,0,1)) or normal.isclose((0,0,-1))):
                raise ValueError("Only planar DXF curves parallel to XY are supported.")
            direction = 1 if normal.z > 0 else -1
            if kind == "ELLIPSE":
                x,y = planar(item.dxf.center)
                u, v = planar(item.dxf.major_axis)
                major = hypot(u, v)
                start = degrees(item.dxf.start_param)
                span = degrees((item.dxf.end_param - item.dxf.start_param) % tau) or 360
                entity = Curve(x, y, major, major * item.dxf.ratio, degrees(atan2(v, u)), start*direction, span*direction, layer)
            else:
                x,y = planar(item.ocs().to_wcs(item.dxf.center))
                radius = item.dxf.radius * factor
                start = item.dxf.start_angle if kind == "ARC" else 0
                span = ((item.dxf.end_angle - start) % 360 or 360) if kind == "ARC" else 360
                if direction < 0:
                    start = 180-start
                entity = Curve(x, y, radius, radius, start=start, sweep=span*direction, layer=layer)
            entities.append(entity.mirror() if flip_y else entity)
        elif kind == "IMAGE":
            from PySide6.QtGui import QImageReader

            filename = item.image_def.dxf.filename
            relative = Path(filename.replace(chr(92), "/"))
            base = path.parent.resolve()
            image_path = (base / relative).resolve()
            if relative.is_absolute() or PureWindowsPath(filename).drive or not image_path.is_relative_to(base):
                raise ValueError("DXF references must be stored beside the drawing or in a subfolder.")
            reader = QImageReader(str(image_path))
            size = reader.size()
            if not size.isValid() or size.width()*size.height() > 16_000_000:
                raise ValueError(f"Missing, unreadable or oversized DXF image: {relative}")
            image = reader.read()
            if image.isNull():
                raise ValueError(f"Could not read DXF image: {relative}")
            if item.dxf.clipping:
                raise ValueError("Clipped DXF images must be cropped in their source drawing first.")
            ax, ay = planar(item.dxf.u_pixel)
            bx, by = planar(item.dxf.v_pixel)
            a, b = hypot(ax,ay), hypot(bx,by)
            if not a or not b or abs(ax*bx+ay*by) > 1e-9*a*b:
                raise ValueError("Only orthogonal placed DXF images are supported.")
            count_x, count_y, _ = item.dxf.image_size
            x, y = planar(item.dxf.insert)
            reference = ReferenceImage(x+bx*count_y, y+by*count_y, a*count_x, b*count_y, image_to_png(image),
                                       rotation=degrees(atan2(ay,ax)), flipped=ax*by-ay*bx < 0, layer=layer)
            entities.append(reference.mirror() if flip_y else reference)
        elif kind == "DIMENSION":
            sign = -1 if flip_y else 1

            def dimension_point(point):
                x, y = planar(point)
                return x, y*sign

            mode = item.dimtype
            if mode in (3, 4):
                a, b = dimension_point(item.dxf.defpoint), dimension_point(item.dxf.defpoint4)
                if mode == 3:
                    a = tuple((x+y)/2 for x,y in zip(a,b))
                entities.append(Dimension(*a, *b, layer=layer, mode="diameter" if mode == 3 else "radius"))
            elif mode == 5:
                a, b = dimension_point(item.dxf.defpoint2), dimension_point(item.dxf.defpoint3)
                vertex = dimension_point(item.dxf.defpoint4)
                anchor = dimension_point(item.dxf.defpoint)
                offset = hypot(anchor[0]-vertex[0], anchor[1]-vertex[1])
                entities.append(Dimension(*a, *b, layer=layer, offset=offset, mode="angular", vertex=vertex))
            else:
                start, end, anchor = (planar(point) for point in (item.dxf.defpoint2, item.dxf.defpoint3, item.dxf.defpoint))
                dx, dy = end[0] - start[0], end[1] - start[1]
                length = hypot(dx, dy)
                angle = radians(item.dxf.angle)
                if mode not in (0, 1) or length == 0 or abs(dx * sin(angle) - dy * cos(angle)) > 1e-8 * length:
                    raise ValueError("Unsupported nonaligned DXF dimension.")
                offset = ((anchor[1] - start[1]) * dx - (anchor[0] - start[0]) * dy) / length
                entities.append(Dimension(start[0], sign * start[1], end[0], sign * end[1], layer, sign * offset))
        else:
            raise ValueError(f"Unsupported DXF entity: {kind}.")
        color = item.rgb
        lineweight = item.dxf.lineweight
        style = {"CONTINUOUS": "Solid", "DASHED": "Dash", "DOTTED": "Dot"}.get(item.dxf.linetype.upper())
        appearance = Appearance("#%02x%02x%02x" % tuple(color) if color else None, style,
                                lineweight if lineweight in WEIGHTS else None)
        group = uuid4().hex if kind in ("POLYLINE", "LWPOLYLINE") and len(entities)-prior_count > 1 else None
        entities[prior_count:] = [replace(entity, appearance=appearance, group=group) for entity in entities[prior_count:]]
    for definition in drawing.layers:
        name = definition.dxf.name
        if name.casefold() not in ("0", "defpoints"):
            layer_name(name)
    return entities, list(layers.values())


def read_lines(path: Path, *, assume_inches: bool, flip_y: bool):
    entities, _ = read_drawing(path, assume_inches=assume_inches, flip_y=flip_y)
    return [replace(entity, group=None) if entity.group else entity for entity in entities]


def write_lines(path: Path, lines, layers=()):
    drawing = ezdxf.new(setup=True)
    drawing.units = units.IN
    model = drawing.modelspace()
    for style, pattern in (("DASHED", [0.45, 0.3, -0.15]), ("DOTTED", [0.2, 0, -0.2])):
        if style not in drawing.linetypes:
            drawing.linetypes.new(style, dxfattribs={"description": style, "pattern": pattern})
    by_name = {layer.name: layer for layer in layers}
    for name in dict.fromkeys([*by_name, *(entity.layer for entity in lines)]):
        layer = by_name.get(name, Layer(name))
        dxf_name = "0" if name == "Drawing" else name
        entry = drawing.layers.get(dxf_name) if dxf_name in drawing.layers else drawing.layers.new(dxf_name)
        if layer.color:
            entry.rgb = int2rgb(int(layer.color[1:], 16))
        entry.dxf.linetype = {"Solid": "CONTINUOUS", "Dash": "DASHED", "Dot": "DOTTED"}[layer.style]
        if layer.weight:
            entry.dxf.lineweight = layer.weight
        if not layer.visible:
            entry.off()
        if layer.locked:
            entry.lock()
    expanded = [item for entity in lines for item in (outlined(entity) if isinstance(entity, Lettering) else [entity])]
    from cnc_lathe.geometry import bulged_chain
    grouped = {}
    for entity in expanded:
        if entity.group is not None:
            grouped.setdefault(entity.group, []).append(entity)
    emitted = set()
    for entity in expanded:
        if entity.group in emitted:
            continue
        attributes = {"layer": "0" if entity.layer == "Drawing" else entity.layer}
        appearance = entity.appearance
        if appearance.color:
            attributes["true_color"] = int(appearance.color[1:], 16)
        if appearance.weight is not None:
            attributes["lineweight"] = appearance.weight
        if appearance.style:
            attributes["linetype"] = {"Solid": "CONTINUOUS", "Dash": "DASHED", "Dot": "DOTTED"}[appearance.style]
        members = grouped.get(entity.group, [])
        if len(members) > 1 and all(member.layer == entity.layer and member.appearance == appearance
                                    for member in members):
            try:
                points, closed = bulged_chain(members)
            except ValueError:
                pass
            else:
                model.add_lwpolyline(points, format="xyb", close=closed, dxfattribs=attributes)
                emitted.add(entity.group)
                continue
        if isinstance(entity, ReferenceImage):
            import base64
            from hashlib import sha256

            image = load_image(entity)
            data = base64.b64decode(entity.png, validate=True)
            filename = sha256(data).hexdigest() + ".png"
            folder = path.parent / f"{path.stem}-images"
            if folder.is_symlink():
                raise OSError(f"Refusing to write through a linked image folder: {folder}")
            folder.mkdir(exist_ok=True)
            sidecar = folder / filename
            if sidecar.is_symlink():
                raise OSError(f"Refusing to use a linked DXF companion image: {sidecar}")
            try:
                with sidecar.open("xb") as stream:
                    stream.write(data)
            except FileExistsError:
                if sidecar.read_bytes() != data:
                    raise OSError(f"Refusing to replace a different image: {sidecar}")
            image_name = (Path(folder.name) / filename).as_posix()
            definition = drawing.add_image_def(image_name, (image.width(), image.height()), filename)
            placed = model.add_image(definition, insert=entity.point(0,1), size_in_units=(entity.width,entity.height),
                                     rotation=entity.rotation, dxfattribs=attributes)
            if entity.flipped:
                placed.dxf.v_pixel *= -1
            continue
        if isinstance(entity, Bezier):
            model.add_open_spline([(*point, 0.0) for point in entity.points], degree=3, dxfattribs=attributes)
        elif isinstance(entity, Curve):
            start = entity.start if entity.sweep > 0 else entity.start + entity.sweep
            span = abs(entity.sweep)
            center = (entity.z1, entity.x1)
            if entity.major == entity.minor:
                if span == 360:
                    model.add_circle(center, entity.major, dxfattribs=attributes)
                else:
                    angle = start + entity.rotation
                    model.add_arc(center, entity.major, angle % 360, (angle + span) % 360, dxfattribs=attributes)
            else:
                swapped = entity.major < entity.minor
                major, minor = sorted((entity.major, entity.minor), reverse=True)
                rotation = radians(entity.rotation + (90 if swapped else 0))
                parameter = radians(start - (90 if swapped else 0)) % tau if span < 360 else 0
                model.add_ellipse(center, (major * cos(rotation), major * sin(rotation), 0),
                                  ratio=minor / major, start_param=parameter,
                                  end_param=(parameter + radians(span)) % tau if span < 360 else tau,
                                  dxfattribs=attributes)
        elif isinstance(entity, Dimension):
            a, b = (entity.z1, entity.x1), (entity.z2, entity.x2)
            if entity.mode in ("radius", "diameter"):
                factory = model.add_radius_dim if entity.mode == "radius" else model.add_diameter_dim
                factory(a, b, dxfattribs=attributes).render()
            elif entity.mode == "angular":
                x, y = entity.vertex
                start, sweep = entity.angles
                middle = radians(start+sweep/2)
                base = (x+abs(entity.offset)*cos(middle), y+abs(entity.offset)*sin(middle))
                p1, p2 = (a,b) if sweep >= 0 else (b,a)
                model.add_angular_dim_3p(base, entity.vertex, p1, p2, dxfattribs=attributes).render()
            else:
                model.add_aligned_dim(p1=a, p2=b, distance=entity.offset, dxfattribs=attributes).render()
        else:
            model.add_line((entity.z1, entity.x1), (entity.z2, entity.x2), dxfattribs=attributes)
    drawing.saveas(path)


def merge_layers(project, entities, incoming):
    """Merge a DXF drawing without changing existing layer settings or lock state."""
    from dataclasses import replace

    layers = project.layers[:]
    by_name = {layer.name.casefold(): layer for layer in layers}
    mapping = {}
    for source in incoming:
        existing = by_name.get(source.name.casefold())
        if existing and existing == source and not existing.locked:
            mapping[source.name] = existing.name
            continue
        name = source.name
        suffix = 2
        while name.casefold() in by_name:
            name = f"{source.name} ({suffix})"
            suffix += 1
        target = replace(source, name=name)
        layers.append(target)
        by_name[name.casefold()] = target
        mapping[source.name] = name
    return replace(project, lines=[*project.lines, *(replace(entity, layer=mapping[entity.layer]) for entity in entities)],
                   layers=layers)
