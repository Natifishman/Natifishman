"""Draws the floor of the profile picture from the last year of contributions: one column a week, one layer a day.

Runs once a day in .github/workflows/seabed.yml, with nothing but Python itself. The rest of the picture (the water, the radio,
the words) waits in assets/templates; this puts the floor in, stands the radio on it, and writes both sizes to dist/.

    GITHUB_TOKEN=... python3 scripts/seabed.py Natifishman
"""
import json, math, os, sys, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U = 4                       # one pixel of the drawing is four of the screen
SAND = 3                    # units: how deep the bare floor is
QUIET = 60                  # when even the best week has fewer than this, the year is drawn small instead of stretched
RADIO = 19                  # units: how high the radio is
SIZES = {                   # height, width, a week's width, where the first week starts, the tallest week (units), where the radio stands (from, to), its lamp
    'seabed': dict(h=256, width=848, col=16, x0=0, tall=19, radio=(208, 328), lamp=252),
    'seabed-phone': dict(h=300, width=360, col=4, x0=148, tall=24, radio=(20, 140), lamp=100),
}
NEAR, FAR = ((166, 127, 79), (240, 205, 143)), ((38, 56, 67), (84, 112, 128))      # sand and its lit edge, beside the lamp and far from it
WOOD = ('#0b0b0e', '#a98560', '#8a6a4a', '#6b4f36')


def fetch(login, token):
    q = 'query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{weeks{contributionDays{contributionCount}}}}}}'
    r = urllib.request.Request('https://api.github.com/graphql', json.dumps({'query': q, 'variables': {'u': login}}).encode(),
                               {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json', 'User-Agent': 'seabed'})
    a = json.load(urllib.request.urlopen(r, timeout=30))
    if a.get('errors'): raise SystemExit(a['errors'])
    return [[d['contributionCount'] for d in w['contributionDays']] for w in a['data']['user']['contributionsCollection']['contributionCalendar']['weeks']]


def share(days, h):
    """h units split between the days, by how much each one brought"""
    t = sum(days)
    if not t or not h: return [0] * len(days)
    raw = [d * h / t for d in days]; got = [math.floor(r) for r in raw]
    for i in sorted(range(len(days)), key=lambda i: got[i] - raw[i])[:h - sum(got)]: got[i] += 1
    return got


def light(d):
    """the colours of the sand d pixels away from the lamp: three tones, and the edge that catches the light"""
    t = min(1, d / 400) ** .62; t = round(t * 14) / 14
    mix = lambda a, b, k=1: '#' + ''.join(f'{round(min(255, (x + (y - x) * t) * k)):02x}' for x, y in zip(a, b))
    return [mix(NEAR[0], FAR[0], k) for k in (1, 1.12, .9)], mix(NEAR[1], FAR[1])


def floor(weeks, h, width, col, x0, tall, radio, lamp):
    """-> (what stands behind the floor, the floor, how high the radio stands above the bottom)"""
    weeks = weeks[-53:]; best = max([QUIET] + [sum(w) for w in weeks]); by = {}
    n = math.ceil(width / col); first = x0 // col; cols = [[] for _ in range(n)]
    for i, w in enumerate(weeks):
        if first + i < n: cols[first + i] = w
    tops = [SAND + round(math.sqrt(sum(w) / best) * tall) for w in cols]
    put = lambda c, x, y, w, k: by.setdefault(c, []).append(f'M{x} {y}h{w}v{k}h{-w}z')
    for i, (w, top) in enumerate(zip(cols, tops)):
        x = i * col; tones, edge = light(abs(x + col / 2 - lamp)); y = h - SAND * U
        put(tones[2], x, y, col, SAND * U)
        for d, k in enumerate(share(w, top - SAND)):
            if k: y -= k * U; put(tones[d % 3], x, y, col, k * U)
        put(edge, x, y, col, U)
        side = tops[i - 1] if x > lamp and i else tops[i + 1] if x < lamp and i + 1 < n else top      # the side that faces the lamp
        if side < top and col > 8: put(edge, x if x > lamp else x + col - U, y, U, (top - side) * U)
    svg = lambda by: ''.join(f'<path fill="{c}" d="{"".join(d)}"/>' for c, d in by.items())
    under = max(t for i, t in enumerate(tops) if i * col < radio[1] and (i + 1) * col > radio[0])
    if under == SAND: return '', svg(by), SAND * U
    # weeks have grown under the radio: it gets a small pier of its own
    a, b = radio[0] - 2 * U, radio[1] + U; y = h - (under + 5) * U; k, lit, wood, dark = WOOD; art, by = svg(by), {}
    for p in (a + 3 * U, b - 6 * U): put(k, p - U, y + 3 * U, 5 * U, h - y - 4 * U); put(dark, p, y + 3 * U, 3 * U, h - y - 4 * U); put(wood, p, y + 3 * U, U, h - y - 4 * U)
    top = {}; by, posts = top, svg(by)
    put(k, a - U, y, b - a + 2 * U, 4 * U); put(lit, a, y, b - a, U); put(wood, a, y + U, b - a, 2 * U)
    for x in range(a + 6 * U, b, 7 * U): put(dark, x, y, U, 3 * U)
    return posts, art + svg(by), h - y


def draw(name, weeks):
    s = open(f'{HERE}/assets/templates/{name}.svg', encoding='utf-8').read(); z = SIZES[name]; back, art, high = floor(weeks, **z)
    stand = z['h'] - high - RADIO * U; climb = stand + 7 * U
    for a, b in (('{{BACK}}', back), ('{{FLOOR}}', art), ('{{STAND}}', stand), ('{{ROPE}}', stand + U), ('{{CLIMB}}', climb), ('{{STEPS}}', climb // U)): s = s.replace(a, str(b))
    return s


if __name__ == '__main__':
    login = sys.argv[1] if len(sys.argv) > 1 else os.environ['GITHUB_REPOSITORY_OWNER']
    year = fetch(login, os.environ['GITHUB_TOKEN']); os.makedirs('dist', exist_ok=True)
    for name in SIZES: open(f'dist/{name}.svg', 'w', encoding='utf-8').write(draw(name, year))
    print(f'{sum(map(sum, year))} contributions in {len(year)} weeks')
