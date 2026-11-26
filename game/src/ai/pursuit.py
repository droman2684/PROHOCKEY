"""Pursuit angles, the idea carried over from football's ai/pursuit.py (RC #12): aim where the
target will be by the time you get there, not where it is, so a chase cuts the carrier off
instead of trailing him.
"""
import math


def intercept(chaser, tx, ty, tvx, tvy, my_speed, lead=0.8, max_s=1.2):
    """Point to skate at to meet a target at (tx, ty) moving at (tvx, tvy)."""
    d = math.hypot(tx - chaser.x, ty - chaser.y)
    secs = min(max_s, lead * d / max(8.0, my_speed))
    return tx + tvx * secs, ty + tvy * secs


def steer(sk, tx, ty, arrive=3.0):
    """Stick vector toward a spot. Inside `arrive` ft: brake if still moving fast, else coast."""
    dx, dy = tx - sk.x, ty - sk.y
    d = math.hypot(dx, dy)
    if d < arrive:
        sp = sk.speed
        if sp > 10.0:
            return (-sk.vx / sp, -sk.vy / sp)
        return None
    return (dx / d, dy / d)
