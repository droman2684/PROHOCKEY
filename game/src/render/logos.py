"""Team logos: an image the user supplies, or a crest we draw.

The game ships no team logos. Each team shows an original crest (a shield in its colours with its
abbreviation) unless a logo image named after the team's id is in the logos folder
(paths.LOGOS: game/logos in development, %LOCALAPPDATA%/FrontPageSportsHockeyPro/logos in a
release): e.g. logos/bos.png. PNG with transparency works best; any size, it's scaled to fit.
"""
import pygame

import paths

EXTS = (".png", ".jpg", ".jpeg", ".bmp")
_cache = {}
_files = {}

README = """Team logos for Front Page Sports Hockey Pro
============================================

Put one image per team in this folder, named after the team's id, for example:

    bos.png   tor.png   hbr.png

PNG with a transparent background looks best. Any size works; the game scales it.
Restart the game after adding logos. Teams without an image get the game's own crest.

Team ids:
{ids}
"""


def ensure_folder(leagues=()):
    """Create the logos folder with a README listing every team id (once)."""
    try:
        paths.LOGOS.mkdir(parents=True, exist_ok=True)
        readme = paths.LOGOS / "README.txt"
        if not readme.exists():
            lines = []
            for lg in leagues:
                lines.append(f"  {lg.get('league', '')}:")
                for t in lg["teams"]:
                    lines.append(f"    {t['id']:<5} {t['city']} {t['name']}")
            readme.write_text(README.format(ids="\n".join(lines)), encoding="utf-8")
    except OSError:
        pass                                   # read-only location: crests still work


def user_file(tid):
    if tid not in _files:
        _files[tid] = next((paths.LOGOS / f"{tid}{e}" for e in EXTS if (paths.LOGOS / f"{tid}{e}").exists()), None)
    return _files[tid]


def has_user_logo(team):
    return user_file(team["id"]) is not None


def logo(team, size):
    """A size x size surface (alpha) for a team dict (id, abbr, colors)."""
    key = (team["id"], size)
    hit = _cache.get(key)
    if hit is not None:
        return hit
    surf = None
    f = user_file(team["id"])
    if f is not None:
        try:
            img = pygame.image.load(str(f))
            if pygame.display.get_surface() is not None:
                img = img.convert_alpha()
            w, h = img.get_size()
            k = size / max(w, h)
            img = pygame.transform.smoothscale(img, (max(1, round(w * k)), max(1, round(h * k))))
            surf = pygame.Surface((size, size), pygame.SRCALPHA)
            surf.blit(img, img.get_rect(center=(size // 2, size // 2)))
        except (pygame.error, OSError, ValueError):
            surf = None
    if surf is None:
        surf = crest(team, size)
    _cache[key] = surf
    return surf


def _lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _contrast(bg, options):
    return max(options, key=lambda c: abs(_lum(c) - _lum(bg)))


def crest(team, size):
    """Our own crest: a shield in the team colour, trimmed, with the abbreviation."""
    cols = team["colors"]
    main, trim, acc = tuple(cols["home"]), tuple(cols["trim"]), tuple(cols["accent"])
    ss = 4                                                     # supersample, then smooth down
    S = size * ss
    big = pygame.Surface((S, S), pygame.SRCALPHA)

    def shield(inset):
        i = inset
        return [(S * 0.10 + i, S * 0.08 + i), (S * 0.50, S * 0.02 + i * 1.2), (S * 0.90 - i, S * 0.08 + i),
                (S * 0.90 - i, S * 0.52), (S * 0.50, S * 0.97 - i * 1.4), (S * 0.10 + i, S * 0.52)]
    bw = (250, 250, 250) if _lum(main) < 140 else (16, 16, 18)
    edge = trim if abs(_lum(trim) - _lum(main)) >= 55 else bw          # the team's trim when it reads
    pygame.draw.polygon(big, (12, 12, 14), shield(-S * 0.015))
    pygame.draw.polygon(big, edge, shield(0))
    pygame.draw.polygon(big, main, shield(S * 0.07))
    inner = acc if abs(_lum(acc) - _lum(main)) > 30 else edge
    pygame.draw.polygon(big, inner, shield(S * 0.11), max(1, int(S * 0.02)))
    # a band across the shield in the trim colour
    band = pygame.Surface((S, S), pygame.SRCALPHA)
    pygame.draw.rect(band, edge, (0, int(S * 0.60), S, int(S * 0.07)))
    mask = pygame.Surface((S, S), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), shield(S * 0.07))
    band.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    big.blit(band, (0, 0))
    text = trim if abs(_lum(trim) - _lum(main)) >= 95 else bw
    font = pygame.font.Font(None, int(S * 0.40))
    t = font.render(team["abbr"], True, text)
    if t.get_width() > S * 0.70:
        t = pygame.transform.smoothscale(t, (int(S * 0.70), int(t.get_height() * S * 0.70 / t.get_width())))
    sh = font.render(team["abbr"], True, (0, 0, 0))
    sh = pygame.transform.smoothscale(sh, t.get_size())
    sh.set_alpha(110)
    c = (S // 2, int(S * 0.38))
    big.blit(sh, sh.get_rect(center=(c[0] + ss * 2, c[1] + ss * 2)))
    big.blit(t, t.get_rect(center=c))
    return pygame.transform.smoothscale(big, (size, size))
