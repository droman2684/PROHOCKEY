"""Vertical-scrolling camera (pure logic). It follows the puck up and down the rink with a
lead in the direction the puck is moving, eased so it never jerks, and stops at the ends so
the end boards sit at the edge of the screen. NHL '94 scrolls the same way (vertically).
"""


class Camera:
    def __init__(self, half_view_ft, rink_half_length, margin_ft=6.0, lead_s=0.55, ease=0.12):
        self.x = 0.0
        self.y = 0.0
        self.limit = max(0.0, rink_half_length - half_view_ft + margin_ft)
        self.lead_s, self.ease = lead_s, ease

    def update(self, puck):
        target = puck.y + puck.vy * self.lead_s
        target = max(-self.limit, min(self.limit, target))
        self.y += (target - self.y) * self.ease

    def snap(self, puck):
        self.y = max(-self.limit, min(self.limit, puck.y))
