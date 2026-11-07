"""Builds the Results v2 mock-up from a real plan. Run: python3 build.py, then render index.html."""
import base64, pathlib

HERE = pathlib.Path(__file__).parent
APP = HERE.parents[1] / "app"
def font(path): return base64.b64encode((APP / path).read_bytes()).decode()
FONTS = f"""
@font-face{{font-family:Archivo;font-weight:800;src:url(data:font/ttf;base64,{font('assets/fonts/ArchivoCondensed-ExtraBold.ttf')})}}
@font-face{{font-family:Archivo;font-weight:700;src:url(data:font/ttf;base64,{font('assets/fonts/ArchivoCondensed-Bold.ttf')})}}
@font-face{{font-family:Roboto;font-weight:400;src:url(data:font/ttf;base64,{font('node_modules/@expo-google-fonts/roboto/400Regular/Roboto_400Regular.ttf')})}}
@font-face{{font-family:Roboto;font-weight:500;src:url(data:font/ttf;base64,{font('node_modules/@expo-google-fonts/roboto/500Medium/Roboto_500Medium.ttf')})}}
@font-face{{font-family:Roboto;font-weight:700;src:url(data:font/ttf;base64,{font('node_modules/@expo-google-fonts/roboto/700Bold/Roboto_700Bold.ttf')})}}
"""

# Icons as simple strokes, standing in for the app's Material icons.
ICON = {
  "ride": '<circle cx="6" cy="16" r="4"/><circle cx="18" cy="16" r="4"/><path d="M6 16l4-7h5l3 7M10 9l-1-3h-2M15 9l2-3"/>',
  "bolt": '<path d="M13 3L5 14h6l-1 7 8-11h-6z"/>',
  "swap": '<path d="M4 8h13l-3-3M20 16H7l3 3"/>',
  "balance": '<path d="M12 4v16M5 20h14M5 8h14M5 8l-3 6h6zM19 8l-3 6h6z"/>',
  "back": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
  "clock": '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
  "info": '<circle cx="12" cy="12" r="8"/><path d="M12 11v5M12 8v.5"/>',
  "block": '<circle cx="12" cy="12" r="8"/><path d="M6.5 6.5l11 11"/>',
  "chev": '<path d="M9 6l6 6-6 6"/>',
}
def icon(name, size=22, color="currentColor"):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICON[name]}</svg>'

AXIS = (660, 780)  # 11:00 to 13:00
def x(m, w): return (m - AXIS[0]) / (AXIS[1] - AXIS[0]) * w
def hm(s): h, m = map(int, s.split(":")); return h * 60 + m

def band(segs, w, plate=False, labels=True):
    """The journey drawn to scale on a quiet band, with each part named underneath."""
    ride = "#FF6A2E" if plate else "#E04400"
    track = "rgba(255,255,255,.08)" if plate else "rgba(16,18,22,.05)"
    ink = "#D6DADF" if plate else "#3A3F47"
    out = [f'<rect x="0" y="0" width="{w}" height="22" rx="11" fill="{track}"/>']
    labs = []
    end = -99.0
    for s in segs:
        a, b = x(s["from"], w), x(s["to"], w)
        if s["kind"] == "ride":
            gap = 7 if b - a < 40 else 9  # short rides still read as a few dots
            n = max(2, int((b - a) // gap))
            out += [f'<circle cx="{a + 3 + i * gap:.1f}" cy="11" r="2.8" fill="{ride}"/>' for i in range(n)]
        elif s["kind"] == "wait":
            # Waiting is a thin rail: dots mean riding, so they can't mean waiting too.
            out.append(f'<line x1="{a}" y1="11" x2="{b}" y2="11" stroke="{ink}" stroke-width="1.5" opacity=".55"/>')
        else:
            if s.get("form") == "outline":
                out.append(f'<rect x="{a + 1}" y="5" width="{b - a - 2}" height="12" rx="2" fill="none" stroke="{s["colour"]}" stroke-width="2.5"/>')
            else:
                out.append(f'<rect x="{a}" y="5" width="{b - a}" height="12" rx="2" fill="{s["colour"]}"/>')
        if labels and s.get("label"):
            wide = len(s["label"]) * 5.6
            at = max(a, end + 8)
            if at + wide <= w:  # a label that can't fit without colliding is left out
                labs.append(f'<span style="left:{at:.0f}px">{s["label"]}</span>')
                end = at + wide
    return f'<div class="band"><svg width="{w}" height="22">{"".join(out)}</svg><div class="labs" style="color:{ink}">{"".join(labs)}</div></div>'

W = 334
TOP = [dict(kind="wait", **{"from": 658, "to": 666}), dict(kind="ride", label="7 min", **{"from": 666, "to": 673}),
       dict(kind="wait", **{"from": 673, "to": 676}), dict(kind="train", colour="#5F9FEC", label="Mildmay 40 min", **{"from": hm("11:16"), "to": hm("11:56")}),
       dict(kind="ride", label="3", **{"from": 716, "to": 719})]
TL = [dict(kind="wait", **{"from": 658, "to": 675}), dict(kind="ride", label="8 min", **{"from": 675, "to": 683}),
      dict(kind="wait", **{"from": 683, "to": 687}), dict(kind="train", form="outline", colour="#D7006D", label="Thameslink", **{"from": 687, "to": 690}),
      dict(kind="wait", **{"from": 690, "to": 708}), dict(kind="train", colour="#2E6BB4", label="Mildmay", **{"from": 708, "to": 732}),
      dict(kind="ride", label="3", **{"from": 732, "to": 735})]
RIDE = [dict(kind="ride", label="63 min, 18.8 km", **{"from": 658, "to": 721})]

def figures(riding, total, plate):
    c = "#FFFFFF" if plate else "#101216"
    return f'''<div class="figs" style="color:{c}"><b>{riding}</b><i>min<br>riding</i><b>{total}</b><i>min<br>total</i></div>'''

PICKER = "".join(
    f'<div class="seg{" on" if i == 0 else ""}">{icon(ic, 22)}<small>{lab}</small></div>'
    for i, (ic, lab) in enumerate([("ride", "Least riding"), ("bolt", "Fastest"), ("swap", "Fewest changes"), ("balance", "Balanced")]))

RESULTS = f'''
<div class="phone">
  <div class="status">10:58</div>
  <div class="bar">{icon("back", 24)}<div><div class="title">Here to Kew Gardens</div><div class="sub">Sat 7 Nov, now</div></div><span class="act">{icon("clock", 24)}</span></div>
  <div class="summary"><b>Least riding first.</b> 2 train routes and riding all the way.</div>
  <div class="notice">{icon("info", 18)} Mildmay: part closure today between Willesden Jn and Clapham Jn.</div>
  <div class="axis"><span style="left:{x(660, W):.0f}px">11:00</span><span style="left:{x(690, W):.0f}px">11:30</span><span style="left:{x(720, W):.0f}px">12:00</span><span style="left:{x(750, W):.0f}px">12:30</span></div>

  <div class="card top">
    <div class="row">{figures(7, 53, True)}<div class="leave">Leave in<br><b>8 min</b></div></div>
    {band(TOP, W - 32, plate=True)}
    <div class="what">Ride to Caledonian Road, Mildmay to Kew Gardens</div>
    <div class="ok"><span class="sw" style="background:#5F9FEC"></span>Bikes allowed</div>
    <div class="more">Same train from Kentish Town West (10 riding, 48 total) and 2 more stations {icon("chev", 16)}</div>
  </div>

  <div class="card">
    <div class="row">{figures(8, 60, False)}<div class="leave">Leave in<br><b>17 min</b></div></div>
    {band(TL, W - 32)}
    <div class="what">Thameslink, change at West Hampstead to Mildmay</div>
    <div class="ok"><span class="sw ol" style="border-color:#D7006D"></span>Space not guaranteed on Thameslink</div>
  </div>

  <div class="card">
    <div class="row"><div class="figs"><b>63</b><i>min<br>all riding</i></div><div class="leave">Leave<br><b>now</b></div></div>
    {band(RIDE, W - 32)}
  </div>

  <div class="blocked">{icon("block", 18)}<div><b>Not possible with a bike</b><br>Victoria <s>11:02 11:04</s>: not a listed Tube line</div></div>

  <div class="picker">{PICKER}</div>
</div>'''

def mini(kind):
    """Schematic frames for the tap-to-details transition."""
    if kind == 1:
        body = '<div class="m-card top"></div><div class="m-card hl"></div><div class="m-card"></div>'
    elif kind == 2:
        body = '<div class="m-card top"></div><div class="m-grow"></div>'
    else:
        body = '<div class="m-map"></div><div class="m-plate"></div><div class="m-spine"></div>'
    return f'<div class="mini">{body}<div class="m-pick"></div></div>'

STORY = f'''
<div class="story">
  <div>{mini(1)}<p>Tap any route</p></div>
  <div>{mini(2)}<p>Its card grows into the details</p></div>
  <div>{mini(3)}<p>Map and steps. Back shrinks it home.</p></div>
</div>'''

CSS = FONTS + '''
*{box-sizing:border-box;margin:0}
body{background:#D9DDE2;font-family:Roboto,sans-serif;padding:28px;display:flex;gap:36px;align-items:flex-start;width:1280px}
.phone{width:366px;height:792px;background:#ECEFF2;border-radius:28px;overflow:hidden;position:relative;color:#101216;box-shadow:0 0 0 1px #C3C9D0}
.status{height:26px;padding:6px 18px;font-size:12px;font-weight:500}
.bar{display:flex;align-items:center;gap:14px;padding:6px 12px 6px 16px}
.bar .title{font:500 16px Roboto}.bar .sub{font-size:13px;color:#3A3F47}.bar .act{margin-left:auto}
.summary{padding:6px 16px 0;font-size:14px;line-height:19px;color:#3A3F47}.summary b{color:#101216;font-weight:500}
.notice{display:flex;gap:6px;align-items:flex-start;margin:6px 16px 0;font-size:12px;line-height:16px;color:#3A3F47}
.axis{position:relative;height:18px;margin:10px 32px 2px;font:500 11px Roboto;color:#3A3F47}.axis span{position:absolute;transform:translateX(-50%)}
.card{margin:6px 16px;padding:12px 16px 12px;border-radius:16px;background:#FFFFFF;box-shadow:0 0 0 1px #DDE2E7}
.card.top{background:#101216;color:#fff;box-shadow:none}
.row{display:flex;align-items:flex-start}
.figs{display:flex;align-items:flex-end;gap:5px}.figs b{font:800 40px/36px Archivo;letter-spacing:-.5px}.figs i{font:700 13px/13px Archivo;font-style:normal;margin-right:12px}
.leave{margin-left:auto;text-align:right;font-size:12px;line-height:15px;color:inherit;opacity:.85}.leave b{font:800 20px/22px Archivo;opacity:1}
.band{position:relative;margin-top:10px;height:38px}.band svg{display:block}
.labs{position:relative;height:14px;margin-top:2px;font:500 10.5px Roboto}.labs span{position:absolute;white-space:nowrap}
.what{font-size:13.5px;line-height:18px;margin-top:2px}.top .what{color:#D6DADF}
.ok{display:flex;align-items:center;gap:7px;font-size:12.5px;margin-top:5px}.sw{width:16px;height:9px;border-radius:2px;display:inline-block}.sw.ol{border:2px solid}
.more{display:flex;align-items:center;gap:2px;margin-top:9px;padding-top:8px;border-top:1px solid rgba(255,255,255,.14);font-size:12.5px;color:#B7ABFF}
.blocked{display:flex;gap:8px;margin:10px 32px;font-size:12px;line-height:16px;color:#3A3F47;opacity:.8}.blocked b{font-weight:500}
.picker{position:absolute;left:0;right:0;bottom:0;display:flex;gap:6px;padding:8px 10px 18px;background:#ECEFF2;box-shadow:0 -1px 0 #C3C9D0}
.seg{flex:1;display:flex;flex-direction:column;align-items:center;gap:3px;padding:7px 2px 6px;border-radius:14px;color:#101216}
.seg small{font:500 11px Roboto;white-space:nowrap}.seg.on{background:#3F1AC4;color:#fff}
.side{width:600px;color:#101216}
.side h1{font:800 40px/40px Archivo;margin-bottom:6px}.side h2{font:700 20px Archivo;margin:22px 0 8px}
.side p,.side li{font-size:15px;line-height:22px;color:#2A2E35}.side ul{padding-left:18px}.side li{margin:4px 0}
.side .tag{font:500 12px Roboto;color:#3A3F47;margin-bottom:14px}
.story{display:flex;gap:18px;margin-top:8px}.story p{font-size:12.5px;line-height:17px;margin-top:8px;width:150px;color:#3A3F47}
.mini{width:150px;height:300px;border-radius:16px;background:#ECEFF2;box-shadow:0 0 0 1px #C3C9D0;position:relative;overflow:hidden;padding:30px 10px}
.m-card{height:46px;border-radius:9px;background:#fff;box-shadow:0 0 0 1px #DDE2E7;margin-bottom:8px}.m-card.top{background:#101216}
.m-card.hl{box-shadow:0 0 0 2px #3F1AC4}
.m-grow{position:absolute;left:6px;right:6px;top:70px;bottom:40px;border-radius:12px;background:#fff;box-shadow:0 0 0 2px #3F1AC4,0 8px 18px rgba(16,18,22,.18)}
.m-map{position:absolute;left:0;right:0;top:0;height:86px;background:#DDE2E7}
.m-plate{position:absolute;left:8px;right:8px;top:94px;height:44px;border-radius:9px;background:#101216}
.m-spine{position:absolute;left:30px;top:150px;width:6px;height:100px;border-radius:2px;background:#2E6BB4}
.m-pick{position:absolute;left:0;right:0;bottom:0;height:26px;background:#ECEFF2;box-shadow:0 -1px 0 #C3C9D0}
'''

SIDE = f'''
<div class="side">
  <div class="tag">Results v2, mock-up for approval. Real plan, Holloway to Kew Gardens, Sat 7 Nov 10:58.</div>
  <h1>One list, every row decides</h1>
  <ul>
    <li><b>No "See the route".</b> Tap any route to open its details; Back returns to the same spot.</li>
    <li><b>Every row carries what you need to decide:</b> riding and total as equal figures, when to leave, what's involved, and the bike rule. Arrival times and other detail move to the details screen.</li>
    <li><b>The top route keeps the ink highlight</b> but shows the same fields as the rest.</li>
    <li><b>One row per train.</b> Today, four of five options are the same Mildmay train boarded at different stations. They become one row, listing the other stations.</li>
    <li><b>The line sits on a quiet band</b> with each part named underneath ("7 min", "Mildmay 40 min"), so it reads as a journey, not a row of dots.</li>
    <li><b>Disruption is said once</b> at the top, not repeated on every route.</li>
    <li><b>Sorting moves to the bottom</b> as four buttons with icons and labels, in thumb reach. A line at the top says how the list is sorted.</li>
  </ul>
  <h2>Opening a route</h2>
  {STORY}
  <h2>Open questions</h2>
  <ul>
    <li>When the train means waiting, should the row say "Leave in 8 min" (shown) or "Leave 11:06"?</li>
    <li>Fold the same-train rows into one (shown), or keep them separate but compact?</li>
  </ul>
</div>'''

html = f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{RESULTS}{SIDE}</body></html>'
(HERE / "index.html").write_text(html)
print("ok", len(html))
