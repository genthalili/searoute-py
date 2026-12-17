def close_to_zero(v, eps=1e-9):
    return abs(v) < eps


def segments_intersect(x1, y1, x2, y2, x3, y3, x4, y4):
    """Return True if segment 1-2 intersects segment 3-4."""
    if x1 == x2 and x3 == x4:
        # Both segments are vertical
        if x1 != x3:
            return False
        return max(min(y1, y2), min(y3, y4)) <= min(max(y1, y2), max(y3, y4))

    if x1 == x2:
        # Only segment 1-2 is vertical
        a34 = (y4 - y3) / (x4 - x3)
        y = a34 * x1 + (y3 - a34 * x3)
        return min(y1, y2) <= y <= max(y1, y2) and min(x3, x4) <= x1 <= max(x3, x4)

    if x3 == x4:
        # Only segment 3-4 is vertical
        a12 = (y2 - y1) / (x2 - x1)
        y = a12 * x3 + (y1 - a12 * x1)
        return min(y3, y4) <= y <= max(y3, y4) and min(x1, x2) <= x3 <= max(x1, x2)

    a12 = (y2 - y1) / (x2 - x1)
    b12 = y1 - a12 * x1
    a34 = (y4 - y3) / (x4 - x3)
    b34 = y3 - a34 * x3
    left = max(min(x1, x2), min(x3, x4))
    right = min(max(x1, x2), max(x3, x4))

    if close_to_zero(a12 - a34):
        # Parallel: must be the same line AND overlap
        return close_to_zero(b12 - b34) and left <= right

    x = -(b12 - b34) / (a12 - a34)
    return left <= x <= right


def intersects_linestring(u, v, L):
    """u, v and the points of L are (lon, lat) tuples."""
    return any(segments_intersect(*u, *v, *p, *q) for p, q in zip(L, L[1:])) 
