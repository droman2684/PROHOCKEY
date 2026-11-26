"""Rink geometry: rounded-rectangle boards, goal lines and the two nets.

The boards are a rectangle with quarter-circle corners. `board_contact` answers
"is a circle of radius r at (x, y) into the boards, and which way is out?".
"""
import math


class Rink:
    def __init__(self, t):
        r = t.rink
        self.hw, self.hl, self.cr = r.half_width, r.half_length, r.corner_radius
        self.goal_line = r.goal_line
        self.blue_line = r.blue_line
        self.net_hw, self.net_depth, self.net_h = r.net_half_width, r.net_depth, r.net_height
        self.crease = r.crease_radius
        self.glass = r.glass_height

    def board_contact(self, x, y, rad):
        """(nx, ny, depth, kind) if the circle overlaps the boards, else None.
        n points back toward the ice; kind is 'side', 'end' or 'corner'."""
        ix, iy = self.hw - self.cr, self.hl - self.cr
        if abs(x) > ix and abs(y) > iy:                      # corner zone: circular wall
            cx, cy = math.copysign(ix, x), math.copysign(iy, y)
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy)
            limit = self.cr - rad
            if d > limit:
                return (-dx / d, -dy / d, d - limit, "corner")
            return None
        if abs(x) > self.hw - rad:
            return (-math.copysign(1, x), 0.0, abs(x) - (self.hw - rad), "side")
        if abs(y) > self.hl - rad:
            return (0.0, -math.copysign(1, y), abs(y) - (self.hl - rad), "end")
        return None

    def inside(self, x, y, rad=0.0):
        return self.board_contact(x, y, rad) is None

    # ----- nets -------------------------------------------------------------------------
    def nets(self):
        """(sign, goal_line_y) for the top (+1) and bottom (-1) nets."""
        return ((1, self.goal_line), (-1, -self.goal_line))

    def net_box(self, sign):
        """x0, x1, y0, y1 of the net frame; the mouth is the face nearest center ice."""
        g = self.goal_line * sign
        y0, y1 = sorted((g, g + sign * self.net_depth))
        return -self.net_hw, self.net_hw, y0, y1
