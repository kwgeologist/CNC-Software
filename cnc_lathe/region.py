"""Planar region operations that retain the original parametric boundary types."""
from dataclasses import dataclass, replace
from math import ceil, cos, dist, hypot, radians, sin, ulp
from uuid import uuid4

from shapely.geometry import LineString, Point, Polygon

from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.project import Line


def point(edge, t):
    if isinstance(edge, Curve):
        return edge.point(edge.start + edge.sweep*t)
    if isinstance(edge, Bezier):
        return edge.point(t)
    return edge.z1 + (edge.z2-edge.z1)*t, edge.x1 + (edge.x2-edge.x1)*t


def tangent(edge, t):
    if isinstance(edge, Curve):
        angle, rotation = radians(edge.start + edge.sweep*t), radians(edge.rotation)
        x, y = -edge.major*sin(angle), edge.minor*cos(angle)
        sweep = radians(edge.sweep)
        return sweep*(x*cos(rotation)-y*sin(rotation)), sweep*(x*sin(rotation)+y*cos(rotation))
    if isinstance(edge, Bezier):
        u = 1-t
        return tuple(3*(u*u*(b-a)+2*u*t*(c-b)+t*t*(d-c)) for a,b,c,d in zip(*edge.points))
    return edge.z2-edge.z1, edge.x2-edge.x1


def portion(edge, a, b, group):
    start, end = point(edge,a), point(edge,b)
    if isinstance(edge, Curve):
        return replace(edge, start=edge.start+a*edge.sweep, sweep=(b-a)*edge.sweep, uid=None, group=group)
    if isinstance(edge, Bezier):
        s, e = tangent(edge,a), tangent(edge,b)
        factor = (b-a)/3
        c1 = tuple(x+factor*d for x,d in zip(start,s))
        c2 = tuple(x-factor*d for x,d in zip(end,e))
        return Bezier(*start,*c1,*c2,*end,layer=edge.layer,appearance=edge.appearance,group=group)
    return replace(edge,z1=start[0],x1=start[1],z2=end[0],x2=end[1],uid=None,group=group)


def ordered_wires(entities, tolerance, *, require_closed=True):
    """Follow endpoints in drawing order and honor explicit group boundaries."""
    remaining = list(entities)
    wires = []
    while remaining:
        if require_closed:
            seed = remaining.pop(0)
        else:
            # Start at a free endpoint if possible so open chunks stay connected.
            seed = None
            for index,candidate in enumerate(remaining):
                for side in (0,1):
                    candidate_end = point(candidate,side)
                    if not any(j != index and dist(candidate_end,point(other,vertex)) <= tolerance
                               for j,other in enumerate(remaining) for vertex in (0,1)):
                        remaining.pop(index)
                        seed = candidate if side == 0 else portion(candidate,1,0,candidate.group)
                        break
                if seed is not None:
                    break
            if seed is None:
                seed = remaining.pop(0)
        wire = [seed]
        start, end = point(seed,0), point(seed,1)
        while dist(start,end) > tolerance:
            candidates = [(dist(end,point(edge,side)), index, side)
                          for index,edge in enumerate(remaining) if edge.group == seed.group
                          for side in (0,1)]
            if not candidates or min(candidates)[0] > tolerance:
                if require_closed:
                    raise ValueError("Every Boolean profile must be a closed chain of connected edges.")
                break
            _, index, side = min(candidates)
            edge = remaining.pop(index)
            if side:
                edge = portion(edge,1,0,edge.group)
            wire.append(edge)
            end = point(edge,1)
        wires.append(wire)
    return wires


def sample(edge, tolerance):
    if isinstance(edge, Curve):
        count = max(2,ceil(abs(radians(edge.sweep))*(max(edge.major,edge.minor)/(8*tolerance))**.5))
    elif isinstance(edge, Bezier):
        # A bound on the second derivative gives a conservative chord error.
        a,b,c,d = edge.points
        count = max(2,ceil((6*max(hypot(a[0]-2*b[0]+c[0],a[1]-2*b[1]+c[1]),
                                   hypot(b[0]-2*c[0]+d[0],b[1]-2*c[1]+d[1]))/(8*tolerance))**.5))
    else:
        count = 1
    if count > 20000:
        raise ValueError("Profile exceeds the Boolean kernel's geometric resolution.")
    return LineString([point(edge,i/count) for i in range(count+1)])


@dataclass
class Boundary:
    edge: Line | Curve | Bezier
    shape: LineString

    def ray_crosses(self, x, y):
        from math import atan2, degrees

        if not hasattr(self, "_monotone"):
            edge = self.edge
            stops = {0.0,1.0}
            if isinstance(edge,Curve):
                angle = radians(edge.rotation)
                extreme = degrees(atan2(edge.minor*cos(angle),edge.major*sin(angle)))
                direction = 1 if edge.sweep > 0 else -1
                for candidate in (extreme,extreme+180):
                    t = ((candidate-edge.start)*direction % 360)/abs(edge.sweep)
                    if 0 < t < 1:
                        stops.add(t)
            elif isinstance(edge,Bezier):
                _, height = _polynomial_coordinates(edge)
                stops.update(t for t in _real_roots(height.deriv()) if 0<t<1)
            stops = sorted(stops)
            self._monotone = [(a,b,point(edge,a)[1],point(edge,b)[1]) for a,b in zip(stops,stops[1:])]
        parity = False
        for a,b,low,high in self._monotone:
            if (low > y) == (high > y):
                continue
            ascending = high > low
            for _ in range(45):
                middle = (a+b)/2
                if (point(self.edge,middle)[1] < y) == ascending:
                    a = middle
                else:
                    b = middle
            if point(self.edge,(a+b)/2)[0] > x:
                parity = not parity
        return parity

    def parameter(self, target):
        # Return a seed in native curve parameter space, using the local chord.
        from bisect import bisect_right

        if not hasattr(self, "_lengths"):
            coordinates = list(self.shape.coords)
            self._lengths = [0.0]
            for a,b in zip(coordinates,coordinates[1:]):
                self._lengths.append(self._lengths[-1]+dist(a,b))
        lengths = self._lengths
        length = self.shape.project(Point(target))
        index = min(len(lengths)-2,max(0,bisect_right(lengths,length)-1))
        span = lengths[index+1]-lengths[index]
        return (index + ((length-lengths[index])/span if span else 0))/(len(lengths)-1)


def polish(first, second, t, u, tolerance):
    for _ in range(20):
        a,b = point(first,t),point(second,u)
        dx,dy = b[0]-a[0],b[1]-a[1]
        if hypot(dx,dy) <= tolerance:
            return t,u
        x,y = tangent(first,t)
        z,w = tangent(second,u)
        determinant = y*z-x*w
        if abs(determinant) <= hypot(x,y)*hypot(z,w)*1e-12:
            break
        dt,du = (-w*dx+z*dy)/determinant, (x*dy-y*dx)/determinant
        t,u = min(1,max(0,t+dt)),min(1,max(0,u+du))
    return None


def contact_points(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == "Point":
        yield tuple(geometry.coords[0])
    elif geometry.geom_type == "LineString":
        yield tuple(geometry.coords[0])
        yield tuple(geometry.coords[-1])
    else:
        for component in geometry.geoms:
            yield from contact_points(component)


def project_parameter(boundary, target):
    t = boundary.parameter(target)
    for _ in range(16):
        q = point(boundary.edge,t)
        dx,dy = tangent(boundary.edge,t)
        length_squared = dx*dx+dy*dy
        if not length_squared:
            break
        step = ((target[0]-q[0])*dx+(target[1]-q[1])*dy)/length_squared
        t = min(1,max(0,t+step))
        if abs(step) <= 1e-13:
            break
    return t


def _polynomial_coordinates(edge):
    from numpy.polynomial import Polynomial

    if isinstance(edge, Bezier):
        return [Polynomial((a,3*(b-a),3*(a-2*b+c),d-3*c+3*b-a)) for a,b,c,d in zip(*edge.points)]
    return [Polynomial((edge.z1,edge.z2-edge.z1)), Polynomial((edge.x1,edge.x2-edge.x1))]


def _real_roots(polynomial):
    return [float(root.real) for root in polynomial.roots() if abs(root.imag) <= 1e-7]


def _curve_parameter(edge,target):
    from math import atan2, degrees

    theta = radians(edge.rotation)
    x,y = target[0]-edge.z1,target[1]-edge.x1
    angle = degrees(atan2((-x*sin(theta)+y*cos(theta))/edge.minor,
                          (x*cos(theta)+y*sin(theta))/edge.major))
    offset = (angle-edge.start)*(1 if edge.sweep > 0 else -1) % 360
    if offset >= 360-1e-9:
        offset = 0
    return offset/abs(edge.sweep)


def _implicit_conic(edge,x,y,d):
    angle = radians(edge.rotation)
    dx,dy = x-edge.z1*d,y-edge.x1*d
    u = (dx*cos(angle)+dy*sin(angle))/edge.major
    v = (-dx*sin(angle)+dy*cos(angle))/edge.minor
    return u*u+v*v-d*d


def _analytic_seeds(first,second):
    from math import atan, degrees
    from numpy.polynomial import Polynomial

    a,b = first.edge,second.edge
    if isinstance(b,Curve):
        if isinstance(a,Curve):
            # Rational sine/cosine substitution on the complete first ellipse.
            d = Polynomial((1,0,1))
            c,s = Polynomial((1,0,-1)),Polynomial((0,2))
            angle = radians(a.rotation)
            x = a.z1*d+a.major*cos(angle)*c-a.minor*sin(angle)*s
            y = a.x1*d+a.major*sin(angle)*c+a.minor*cos(angle)*s
            equation = _implicit_conic(b,x,y,d)
            if max(abs(value) for value in equation.coef) <= 1e-10:
                return []
            targets = [a.point(degrees(2*atan(t))) for t in _real_roots(equation)]
            targets.append(a.point(180))
            return [(_curve_parameter(a,p),_curve_parameter(b,p)) for p in targets]
        x,y = _polynomial_coordinates(a)
        equation = _implicit_conic(b,x,y,Polynomial((1,)))
        return [(t,_curve_parameter(b,point(a,t))) for t in _real_roots(equation) if -1e-8 <= t <= 1+1e-8]
    if isinstance(a,Curve):
        return [(u,t) for t,u in _analytic_seeds(second,first)]
    if type(a) is Line and isinstance(b,Bezier):
        x,y = _polynomial_coordinates(b)
        dx,dy = a.z2-a.z1,a.x2-a.x1
        equation = dx*(y-a.x1)-dy*(x-a.z1)
        return [(first.parameter(point(b,t)),t) for t in _real_roots(equation) if -1e-8 <= t <= 1+1e-8]
    if type(b) is Line and isinstance(a,Bezier):
        return [(u,t) for t,u in _analytic_seeds(second,first)]
    return None


def _cubic_seeds(first, second, resolution, accuracy):
    """Disjoint control boxes exclude crossings even when the chords miss them."""
    def limits(edge):
        xs,ys = zip(*edge.points)
        return min(xs),min(ys),max(xs),max(ys)

    pending = [(first,0.0,1.0,limits(first),second,0.0,1.0,limits(second))]
    visited = 0
    while pending:
        visited += 1
        if visited > 50000:
            raise ValueError("A nearly coincident cubic intersection could not be resolved at this tolerance.")
        left,a,b,L,right,c,d,R = pending.pop()
        if (L[2]+accuracy < R[0] or R[2]+accuracy < L[0] or
                L[3]+accuracy < R[1] or R[3]+accuracy < L[1]):
            continue
        first_size = max(L[2]-L[0],L[3]-L[1])
        second_size = max(R[2]-R[0],R[3]-R[1])
        if max(first_size,second_size) <= resolution:
            yield (a+b)/2,(c+d)/2
        elif first_size >= second_size:
            span = (a+b)/2
            for t,u,x,y in ((0,.5,a,span),(.5,1,span,b)):
                child = portion(left,t,u,None)
                pending.append((child,x,y,limits(child),right,c,d,R))
        else:
            span = (c+d)/2
            for t,u,x,y in ((0,.5,c,span),(.5,1,span,d)):
                child = portion(right,t,u,None)
                pending.append((left,a,b,L,child,x,y,limits(child)))


def _monotone_collinear(first, second, accuracy):
    """Cubic lines can share a locus with different parameter speeds."""
    a,b,c,d = first.points
    dx,dy = d[0]-a[0],d[1]-a[1]
    length = hypot(dx,dy)
    if length <= accuracy:
        return False

    def projection(p):
        return ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/length

    if any(abs((p[0]-a[0])*dy-(p[1]-a[1])*dx)/length > accuracy
           for p in (b,c,*second.points)):
        return False
    t = [projection(p) for p in first.points]
    u = [projection(p) for p in second.points]
    return t == sorted(t) and (u == sorted(u) or u == sorted(u,reverse=True))


def intersections(first, second, chord, accuracy):
    if not first.shape.envelope.buffer(chord*3).intersects(second.shape.envelope):
        return []
    left,right = first.edge,second.edge
    result = []

    # Seed partial coincidence from the native endpoints, even when the
    # chord meshes have different split locations.
    for a,b,reverse in ((first,second,False),(second,first,True)):
        for t in (0,1):
            target = point(a.edge,t)
            if b.shape.distance(Point(target)) <= chord*2:
                u = project_parameter(b,target)
                if dist(point(b.edge,u),target) <= accuracy*8:
                    result.append((u,t) if reverse else (t,u))
    # Identical and reparameterized cubic fragments have no additional cuts
    # inside their shared span. Avoid a cut at each approximating chord.
    if isinstance(left,Bezier) and isinstance(right,Bezier) and len(result) >= 2:
        if _monotone_collinear(left,right,accuracy):
            return result
        low,high = min(result),max(result)
        if high[0]-low[0] > 1e-7 and abs(high[1]-low[1]) > 1e-7 and all(
            dist(point(left,low[0]+f*(high[0]-low[0])),point(right,low[1]+f*(high[1]-low[1]))) < accuracy*8
            for f in (.25,.5,.75)
        ):
            return result

    seeds = _analytic_seeds(first,second)
    if seeds is None:
        if isinstance(left,Bezier) and isinstance(right,Bezier):
            seeds = _cubic_seeds(left,right,chord,accuracy)
        else:
            seeds = [(first.parameter(target),second.parameter(target))
                     for target in contact_points(first.shape.intersection(second.shape))]
    for t,u in seeds:
        if not (-1e-8 <= t <= 1+1e-8 and -1e-8 <= u <= 1+1e-8):
            continue
        parameters = polish(left,right,min(1,max(0,t)),min(1,max(0,u)),accuracy)
        if parameters:
            result.append(parameters)
    return result


def _duplicate(a,b,accuracy):
    if dist(point(a,0),point(b,0)) > accuracy or dist(point(a,1),point(b,1)) > accuracy:
        return False
    return all(dist(point(a,t),point(b,t)) <= accuracy for t in (.25,.5,.75))


def _deduplicate(edges, accuracy, chord):
    """Collapse boundaries shared by operands, including different parameterizations."""
    result = []
    for edge in edges:
        duplicate = False
        for previous in result:
            if dist(point(edge,0),point(previous,0)) > accuracy or dist(point(edge,1),point(previous,1)) > accuracy:
                continue
            if _duplicate(edge,previous,accuracy):
                duplicate = True
                break
            a,b = Boundary(edge,sample(edge,chord)),Boundary(previous,sample(previous,chord))
            if all(dist(point(other.edge,project_parameter(other,target)),target) <= accuracy
                   for first,other in ((a,b),(b,a))
                   for t in (.125,.25,.5,.75,.875)
                   for target in (point(first.edge,t),)):
                duplicate = True
                break
        if not duplicate:
            result.append(edge)
    return result


def region_boolean(entities, command):
    from cnc_lathe.geometry import group_bounds

    if any(type(edge) is not Line and not isinstance(edge,(Curve,Bezier)) for edge in entities):
        raise ValueError("Booleans require closed outlines made from straight, elliptical, or Bézier edges.")
    if not entities:
        raise ValueError("Select closed profiles.")
    left,bottom,right,top = group_bounds(entities)
    extent = max(right-left,top-bottom)
    accuracy = max(extent*1e-10,16*ulp(max(abs(left),abs(bottom),abs(right),abs(top))))
    chord = max(extent*2e-7,accuracy*16)
    wires = ordered_wires(entities,accuracy*24)
    operands = {}
    for index,wire in enumerate(wires):
        boundaries = [Boundary(edge,sample(edge,chord)) for edge in wire]
        polygon = Polygon([vertex for boundary in boundaries for vertex in list(boundary.shape.coords)[:-1]])
        if not polygon.is_valid or polygon.area <= accuracy**2:
            raise ValueError("Each Boolean profile must be simple and enclose an area.")
        group = wire[0].group if wire[0].group is not None else index
        if group in operands:
            members, region = operands[group]
            operands[group] = (members+boundaries,region.symmetric_difference(polygon))
        else:
            operands[group] = (boundaries,polygon)
    profiles = list(operands.values())
    if len(profiles) < 2 or (command != "weld" and len(profiles) != 2):
        raise ValueError("Select two closed profiles. Weld also accepts additional profiles.")

    def occupied(x,y):
        hits = [sum(edge.ray_crosses(x,y) for edge in boundaries) % 2 != 0 for boundaries,_ in profiles]
        if command == "weld":
            return any(hits)
        if command == "intersect":
            return all(hits)
        return hits[0] and not hits[1]

    cuts = [[{0.0,1.0} for _ in wire] for wire,_ in profiles]
    for a,(first,_) in enumerate(profiles):
        for b in range(a+1,len(profiles)):
            for i,left_edge in enumerate(first):
                for j,right_edge in enumerate(profiles[b][0]):
                    for t,u in intersections(left_edge,right_edge,chord,accuracy):
                        cuts[a][i].add(t)
                        cuts[b][j].add(u)
    output = []
    for a,(wire,_) in enumerate(profiles):
        for index,boundary in enumerate(wire):
            edge = boundary.edge
            values = sorted(cuts[a][index])
            for start,end in zip(values,values[1:]):
                if end-start < 1e-10:
                    continue
                middle = (start+end)/2
                x,y = point(edge,middle)
                dx,dy = tangent(edge,middle)
                speed = hypot(dx,dy)
                if not speed:
                    continue
                epsilon = min(accuracy*64,speed*(end-start)*.05)
                nx,ny = -dy*epsilon/speed,dx*epsilon/speed
                inside_left = occupied(x+nx,y+ny)
                inside_right = occupied(x-nx,y-ny)
                if inside_left == inside_right:
                    continue
                output.append(portion(edge,start,end,None) if inside_left else portion(edge,end,start,None))

    distinct = _deduplicate(output,accuracy*32,chord)
    if not distinct:
        return []
    # Reassemble completed wires and reject open results instead of persisting
    # a visually plausible but non-closed Boolean boundary.
    result_wires = ordered_wires(distinct,accuracy*32)
    rings = [Polygon([vertex for edge in wire for vertex in list(sample(edge,chord).coords)[:-1]])
             for wire in result_wires]
    identifiers = {index: uuid4().hex for index,ring in enumerate(rings) if ring.exterior.is_ccw}
    for i,ring in enumerate(rings):
        if i not in identifiers:
            containers = [j for j in identifiers if rings[j].exterior.is_ccw and rings[j].contains(ring)]
            identifiers[i] = identifiers[min(containers,key=lambda j:rings[j].area)] if containers else uuid4().hex
    return [replace(edge,group=identifiers[i]) for i,wire in enumerate(result_wires) for edge in wire]


def clip_to_profile(entities, cutters):
    """Clip supported target edges to one closed parametric profile."""
    from cnc_lathe.geometry import group_bounds

    if any(type(edge) is not Line and not isinstance(edge,(Curve,Bezier)) for edge in [*entities,*cutters]):
        raise ValueError("Boundary trimming requires straight, elliptical, or cubic Bézier edges.")
    left,bottom,right,top = group_bounds(entities)
    extent = max(right-left,top-bottom)
    accuracy = max(extent*1e-10,16*ulp(max(abs(left),abs(bottom),abs(right),abs(top))))
    chord = max(extent*2e-7,accuracy*16)
    wires = ordered_wires(entities,accuracy*24)
    if len(wires) != 1:
        raise ValueError("Choose one closed trim profile.")
    boundaries = [Boundary(edge,sample(edge,chord)) for edge in wires[0]]
    polygon = Polygon([p for boundary in boundaries for p in list(boundary.shape.coords)[:-1]])
    if not polygon.is_valid or polygon.area <= accuracy**2:
        raise ValueError("The trim profile must be simple and enclose an area.")
    result = list(entities)
    for edge in cutters:
        cutting = Boundary(edge,sample(edge,chord))
        cuts = {0.0,1.0}
        for boundary in boundaries:
            cuts.update(t for t,_ in intersections(cutting,boundary,chord,accuracy))
        start = None
        intervals = list(zip(sorted(cuts),sorted(cuts)[1:]))
        for index,(a,b) in enumerate(intervals):
            if b-a <= 1e-10:
                continue
            middle = point(edge,(a+b)/2)
            inside = sum(boundary.ray_crosses(*middle) for boundary in boundaries) % 2
            if not inside and polygon.boundary.distance(Point(middle)) <= chord*2:
                inside = any(dist(point(boundary.edge,project_parameter(boundary,middle)),middle) <= accuracy*8
                             for boundary in boundaries)
            if inside and start is None:
                start = a
            if start is not None and (not inside or index == len(intervals)-1):
                result.append(portion(edge,start,b if inside else a,edge.group))
                start = None
    return result
