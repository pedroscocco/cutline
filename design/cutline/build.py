#!/usr/bin/env python3
"""Generates the Cutline board (index.html). Every line is computed from clock times."""
from pathlib import Path

CSS = r"""
:root{--orange:#FF5414;--mild:#2E6BB4}
*{box-sizing:border-box;margin:0;padding:0}
html{background:#D5D9DE}
body{width:2254px;font-family:Roboto,sans-serif;color:#101216;background:#D5D9DE;padding:56px 64px 64px;
 font-feature-settings:"tnum" 1;-webkit-font-smoothing:antialiased}
::selection{background:#FF5414;color:#101216}
.disp{font-family:Archivo,sans-serif;font-stretch:70%;font-weight:800;letter-spacing:-.01em}
.title{font-family:Archivo,sans-serif;font-stretch:88%;font-weight:700}
.ms{font-family:'Material Symbols Outlined';font-weight:400;font-size:24px;line-height:1;font-feature-settings:'liga';
 font-variation-settings:'FILL' 0,'wght' 400,'GRAD' 0,'opsz' 24;display:inline-block}
.head{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:40px}
.head h1{font:800 44px Archivo;font-stretch:80%}
.head p{font-size:20px;color:#3A3F47}
.row{display:grid;grid-template-columns:repeat(5,390px);gap:44px}
.cap{margin-top:16px;font-size:18px;line-height:1.3;color:#22262C}
.cap b{display:block;font:700 22px Archivo;font-stretch:88%;margin-bottom:2px;color:#101216}

/* theme */
.ph{position:relative;width:390px;height:844px;overflow:hidden;border-radius:34px;outline:8px solid #101216;
 background:var(--ground);color:var(--ink)}
.light{--ground:#ECEFF2;--surface:#FFFFFF;--ink:#101216;--ink2:#3A3F47;--rule:#C3C9D0;--plate:#101216;--onplate:#FFFFFF;
 --onplate2:#D6DADF;--lc:#2E6BB4;--lcplate:#5F9FEC;--ride:#E04400;--rideplate:#FF6A2E}
.dark{--ground:#0F1114;--surface:#1B1E23;--ink:#F3F5F7;--ink2:#BDC3CB;--rule:#383D45;--plate:#F3F5F7;--onplate:#101216;
 --onplate2:#3A3F47;--lc:#6AA7F0;--lcplate:#2E6BB4;--ride:#FF6A2E;--rideplate:#D43C00}
.sb{height:36px;display:flex;justify-content:space-between;align-items:center;padding:0 24px;font:500 14px Roboto}
.sb i{display:flex;gap:4px}.sb .ms{font-size:16px}

/* app bar + chips */
.bar{display:flex;align-items:center;height:64px;padding:0 4px 0 4px}
.ib{width:48px;height:48px;display:grid;place-items:center;flex:none}
.bar .t{flex:1;min-width:0;padding-left:4px}
.bar .t b{display:block;font:500 16px/1.2 Roboto;white-space:nowrap}
.bar .t span{font-size:14px;color:var(--ink2)}
.chips{display:flex;gap:8px;padding:0 12px 10px;overflow:hidden}
.chip{height:40px;padding:0 14px;display:flex;align-items:center;border-radius:8px;border:1.5px solid var(--ink2);
 font:500 14px Roboto;white-space:nowrap}
.chip.on{background:var(--ink);color:var(--ground);border-color:var(--ink)}

/* lines */
.axis{position:relative;height:18px;margin:0 28px 6px;font:500 14px Roboto;color:var(--ink2)}
.axis span{position:absolute;top:0;transform:translateX(-50%);white-space:nowrap}
.axis span.f{transform:none}.axis span.e{transform:translateX(-100%)}
.ln{position:relative;height:16px}
.ln>*{position:absolute;top:0;bottom:0}
.ride{background:radial-gradient(circle,var(--ride) 3px,transparent 3.4px) left center/10px 8px repeat-x}
.tr{top:1px;bottom:1px;border-radius:2px;background:var(--c)}
.tr.out{background:transparent;box-shadow:inset 0 0 0 3px var(--c)}
.tr.hat{background:repeating-linear-gradient(135deg,var(--c) 0 4px,transparent 4px 8px)}
.cut{top:-3px;bottom:-3px;width:0}
.cut:before,.cut:after{content:"";position:absolute;top:0;bottom:0;width:3px;background:currentColor;transform:skewX(-18deg)}
.cut:before{left:-5px}.cut:after{left:3px}
.wait{top:7px;bottom:7px;background:currentColor;opacity:.45}
.rail{top:5px;bottom:5px;background:currentColor;border-radius:1px}
.ring{width:18px;height:18px;margin:-1px 0 0 -9px;border-radius:50%;background:#fff;border:4px solid #101216}

/* plate + rows */
.plate{margin:0 12px;padding:14px 16px 16px;background:var(--plate);color:var(--onplate);border-radius:18px}
.plate .top{display:flex;align-items:flex-end;gap:10px}
.num{font-size:112px;line-height:.8}
.lab{font:700 25px/1.05 Archivo;font-stretch:80%;padding-bottom:1px}
.when{margin-left:auto;text-align:right;font-size:16px;line-height:1.35;color:var(--onplate2);white-space:nowrap}
.when b{font-weight:500;color:var(--onplate)}
.plate .ln{--c:var(--lcplate);--ride:var(--rideplate);margin:16px 0 12px}
.plate .say{display:flex;gap:10px;align-items:flex-start;font-size:16px;line-height:1.3}
.plate .say em{font-style:normal;color:var(--onplate2)}
.sw{position:relative;width:30px;height:14px;flex:none;margin-top:3px;--c:var(--lcplate)}
.sw>*{position:absolute;inset:0}
.opt{margin:0 28px;padding:10px 0 11px;border-bottom:1px solid var(--rule)}
.opt .l1{display:flex;align-items:baseline;gap:6px}
.opt .n{font-size:34px;line-height:1}
.opt .u{font:500 14px Roboto}
.opt .a{margin-left:auto;font-size:14px}
.opt .d{font-size:14px;color:var(--ink2);margin:1px 0 8px}
.opt .ln{--c:var(--lc);height:12px}
.opt .ride{background-size:9px 6px;background-image:radial-gradient(circle,var(--ride) 2.4px,transparent 2.8px)}
.btn{position:absolute;left:12px;right:12px;bottom:26px;height:58px;border-radius:29px;background:var(--ink);color:var(--ground);
 font:600 16px Roboto;display:flex;align-items:center;justify-content:center;gap:8px}
.btn.go{background:var(--orange);color:#101216}

/* home */
.field{background:var(--orange);color:#101216;padding-bottom:20px}
.brand{display:flex;align-items:center;justify-content:space-between;padding:6px 8px 14px 20px}
.field h2{font-size:58px;line-height:.95;padding:0 20px;font-stretch:72%}
.field p{font-size:16px;padding:6px 20px 16px}
.field .ln{margin:0 20px}
.tk{position:relative;height:18px;margin:8px 20px 0;font:500 14px Roboto}
.tk span{position:absolute;transform:translateX(-50%);white-space:nowrap}
.alert{display:flex;align-items:center;gap:10px;margin:12px 20px 0;font-size:14px}
.alert .ms{font-size:20px}
.save{display:flex;gap:8px;padding:16px 16px 6px}
.save .chip{height:48px;border-color:var(--ink);gap:8px;font-size:16px;background:var(--surface)}
.rec{display:flex;align-items:center;gap:14px;height:58px;margin:0 20px;border-bottom:1px solid var(--rule)}
.rec b{font-weight:500;font-size:16px;display:block}.rec div span{font-size:14px;color:var(--ink2)}
.dock{position:absolute;left:0;right:0;bottom:0;padding:12px 12px 26px;background:var(--ground)}
.from{display:flex;align-items:center;gap:8px;font-size:14px;padding:0 6px 10px}
.from .ms{font-size:18px}
.search{height:68px;border-radius:34px;background:var(--surface);box-shadow:inset 0 0 0 2.5px var(--ink);
 display:flex;align-items:center;gap:12px;padding:0 22px}
.search b{font:700 27px Archivo;font-stretch:80%;flex:1}
.seg{display:flex;margin-top:10px;height:48px;border-radius:24px;box-shadow:inset 0 0 0 1.5px var(--ink2);overflow:hidden;font:500 16px Roboto}
.seg>span{flex:1;display:flex;align-items:center;justify-content:center;gap:8px}
.seg .on{background:var(--ink);color:var(--ground)}
.seg .ms{font-size:20px}

/* route */
.map{position:relative;height:172px;background:#DDE2E7}
.dark .map{background:#20242A}
.map svg{position:absolute;inset:0}
.back{position:absolute;left:12px;top:42px;width:48px;height:48px;border-radius:24px;background:var(--surface);display:grid;place-items:center;box-shadow:0 2px 6px #0003}
.spine{padding:12px 20px 0 20px}
.st{display:grid;grid-template-columns:48px 26px 1fr;column-gap:8px}
.st .tm{font:500 14px/20px Roboto;text-align:right}
.st .gut{position:relative}
.st .gut i{position:absolute;left:50%;top:0;bottom:0;transform:translateX(-50%)}
.st .g-ride{width:8px;background:radial-gradient(circle,var(--ride) 3px,transparent 3.4px) center top/8px 10px repeat-y}
.st .g-tr{width:12px;background:var(--lc);border-radius:2px}
.st .g-st{width:2px;background:var(--rule)}
.st .bd{padding-bottom:12px;min-width:0}
.st .bd b{font-weight:500;font-size:16px;line-height:20px;display:block}
.st .bd span{font-size:14px;line-height:19px;color:var(--ink2);display:block}
.lchip{display:inline-block;background:var(--lc);color:#fff;font:500 14px Roboto;padding:1px 7px;border-radius:4px;margin-right:6px}
.dark .lchip{color:#101216}
.perm{display:flex;gap:10px;align-items:flex-start;margin-top:8px;font-size:14px;line-height:19px}
.perm .sw{--c:var(--lc);margin-top:2px}
.perm b{font-size:16px!important;font-weight:600!important}
.src{display:flex;align-items:center;gap:2px;min-height:48px;font-size:14px;color:var(--ink)}.src u{text-underline-offset:2px}

/* sheet */
.scrim{position:absolute;inset:0;background:#10121699}
.sheet{position:absolute;left:0;right:0;bottom:0;top:176px;background:var(--surface);border-radius:28px 28px 0 0;padding:10px 20px 0}
.grab{width:36px;height:4px;border-radius:2px;background:var(--ink2);margin:0 auto 18px;opacity:.6}
.sheet h3{font-size:34px;font-stretch:76%}
.days{display:grid;grid-template-columns:repeat(4,1fr) 52px;gap:8px;margin:16px 0 22px}
.day{height:66px;border-radius:10px;border:1.5px solid var(--rule);padding:8px 7px 0;font:500 14px Roboto;position:relative}
.day.on{background:var(--ink);color:var(--ground);border-color:var(--ink)}
.day .ln{height:8px;margin-top:9px;color:inherit}
.day .rail{top:2px;bottom:2px}.day .cut{display:none}
.day.cal{display:grid;place-items:center;padding:0}
.big{font-size:84px;line-height:.9}
.sum{font-size:16px;margin:6px 0 20px}
.scrub{position:relative;height:30px;margin-bottom:6px;color:var(--ink)}
.scrub .ln{position:absolute;left:0;right:0;top:7px}
.scrub .thumb{position:absolute;top:1px;width:28px;height:28px;margin-left:-14px;border-radius:50%;background:var(--ink);box-shadow:0 0 0 4px var(--surface)}
.note{display:flex;gap:10px;align-items:flex-start;font-size:14px;line-height:20px;margin-top:18px;color:var(--ink)}

/* blocked */
.why{display:flex;align-items:center;gap:10px;margin:0 28px 10px;font:700 19px Archivo;font-stretch:78%;white-space:nowrap}
.why .sw{margin:0;color:var(--ink)}
.blk{margin:0 28px;padding-top:9px;font-size:14px;line-height:20px}
.blk b{font-weight:500}
.blk s{text-decoration-thickness:2px;margin-right:6px}
.blk span{color:var(--ink2);display:block}

/* brand row */
.lower{margin-top:48px}
.panels{display:grid;grid-template-columns:1.05fr .9fr 1fr 1.25fr;margin-top:48px;background:#ECEFF2;border-radius:24px;overflow:hidden}
.pn{padding:28px 30px;min-width:0}
.pn{border-right:1px solid #C3C9D0}.pn:last-child{border-right:0}
.pn h4{font:700 25px Archivo;font-stretch:84%;margin-bottom:18px}
.word{display:flex;align-items:center;gap:12px;font:800 74px/1 Archivo;font-stretch:72%;letter-spacing:-.015em}
.mark{display:block}
.icons{display:flex;gap:18px;align-items:center;margin:24px 0 16px}
.icon{width:104px;height:104px;border-radius:24px;background:#101216;display:grid;place-items:center}
.icon.or{background:#FF5414;border-radius:52px}
.pn p{font-size:16px;line-height:1.35;color:#22262C}
.swatches{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.s{height:84px;border-radius:10px;padding:9px 11px;font-size:14px;line-height:1.25;font-weight:500;display:flex;flex-direction:column;justify-content:flex-end}
.tp{font:800 96px/.8 Archivo;font-stretch:70%}
.fr{display:grid;grid-template-columns:56px 1fr;gap:14px;align-items:start;padding:10px 0;border-bottom:1px solid #C3C9D0}
.fr:last-child{border-bottom:0}
.fr .sw{width:56px;height:14px;margin-top:3px;--c:#2E6BB4;color:#101216}
.fr b{display:block;font-weight:500;font-size:16px}
.fr span{font-size:16px;line-height:1.3;color:#3A3F47}
"""


def m(s):  # "10:14" -> minutes
    h, mi = s.split(":")
    return int(h) * 60 + int(mi)


def line(segs, a, b, cls=""):
    """segs: (kind, t0, t1). Positions are percentages of the shared axis a..b."""
    a, b = m(a), m(b)
    pct = lambda t: (m(t) - a) / (b - a) * 100
    out = []
    for k, t0, t1 in segs:
        left, w = pct(t0), pct(t1) - pct(t0)
        if k == "ride":
            out.append(f'<i class="ride" style="left:{left:.2f}%;width:{max(w,1.6):.2f}%"></i>')
        elif k in ("tr", "out", "hat"):
            c = "tr" + ("" if k == "tr" else " " + k)
            out.append(f'<i class="{c}" style="left:{left:.2f}%;width:{w:.2f}%"></i>')
        elif k == "rail":
            out.append(f'<i class="rail" style="left:{left:.2f}%;width:{w:.2f}%"></i>')
        elif k == "wait":
            out.append(f'<i class="wait" style="left:{left:.2f}%;width:{w:.2f}%"></i>')
        elif k == "cut":
            out.append(f'<i class="cut" style="left:{left:.2f}%"></i>')
        elif k == "now":
            out.append(f'<i class="ring" style="left:{left:.2f}%"></i>')
    return f'<div class="ln {cls}">' + "".join(out) + "</div>"


def windows(a, b, weekday=True, now=None, cls=""):
    """A day's Overground bike windows: rails with cuts at the two weekday bans."""
    if weekday:
        s = [("rail", a, "07:30"), ("cut", "07:30", "07:30"), ("cut", "09:30", "09:30"), ("rail", "09:30", "16:00"),
             ("cut", "16:00", "16:00"), ("cut", "19:00", "19:00"), ("rail", "19:00", b)]
    else:
        s = [("rail", a, b)]
    if now:
        s.append(("now", now, now))
    return line(s, a, b, cls)


def axis(labels, a, b):
    A, B = m(a), m(b)
    def k(t):
        return ' class="f"' if m(t) == A else ' class="e"' if m(t) == B else ""
    sp = "".join(f'<span{k(t)} style="left:{(m(t)-A)/(B-A)*100:.2f}%">{t}</span>' for t in labels)
    return f'<div class="axis">{sp}</div>'


def ic(n, extra=""):
    return f'<span class="ms" {extra}>{n}</span>'


SB = lambda t: f'<div class="sb"><span>{t}</span><i>{ic("signal_cellular_alt")}{ic("wifi")}{ic("battery_full")}</i></div>'

MARK = '''<svg class="mark" width="{w}" height="{h}" viewBox="0 0 112 32" aria-hidden="true"><g fill="{d}"><circle cx="6" cy="16" r="6"/><circle cx="24" cy="16" r="6"/><circle cx="42" cy="16" r="6"/></g><path d="M58 8h22l-8 16H58z" fill="{s}"/><path d="M88 8h24v16H80z" fill="{s}"/></svg>'''


def mark(w=112, dots="#FF5414", solid="#101216"):
    return MARK.format(w=w, h=round(w * 32 / 112), d=dots, s=solid)


def chips(active="Least riding"):
    names = ["Least riding", "Fastest", "Fewest changes", "Balanced"]
    return '<div class="chips">' + "".join(f'<span class="chip{" on" if n == active else ""}">{n}</span>' for n in names) + "</div>"


def home(theme="light", tm="11:02", head="Bikes OK until 16:00", now="11:02", left="31.7%"):
    return f'''<div class="ph {theme}">
<div class="field">{SB(tm)}
<div class="brand">{mark(92, "#101216")}<span class="ib">{ic("settings")}</span></div>
<h2 class="disp">{head}</h2>
<p>London Overground. TfL rules, checked 2 Nov</p>
{windows("05:00", "24:00", True, now)}
<div class="tk">{'' if now == "08:15" else '<span style="left:18.4%">Peak</span>'}<span style="left:{left}">Now</span><span style="left:65.8%">Peak</span></div>
<div class="alert">{ic("info")}Mildmay: reduced service</div>
</div>
<div class="save"><span class="chip">{ic("home")}Home</span><span class="chip">{ic("work")}Work</span><span class="chip">{ic("add")}Add</span></div>
<div class="rec">{ic("history")}<div><b>Kew Gardens</b><span>Richmond</span></div></div>
<div class="rec">{ic("history")}<div><b>Hackney, Mare Street</b><span>Hackney</span></div></div>
<div class="dock">
<div class="from">{ic("my_location")}From current location, Holloway</div>
<div class="search">{ic("search")}<b>Where to?</b></div>
<div class="seg"><span class="on">Now</span><span>{ic("schedule")}Later</span></div>
</div></div>'''


def results(theme="light", tm="9:58"):
    a, b = "10:00", "11:15"
    return f'''<div class="ph {theme}">{SB(tm)}
<div class="bar"><span class="ib">{ic("arrow_back")}</span><div class="t"><b>Holloway to Kew Gardens</b><span>Sat 7 Nov, 10:00</span></div><span class="ib">{ic("schedule")}</span></div>
{chips()}
{axis(["10:00", "10:30", "11:00"], a, b)}
<div class="plate">
<div class="top"><span class="num disp">8</span><span class="lab">min<br>riding</span><span class="when">Leave <b>10:04</b><br>Arrive <b>10:58</b></span></div>
{line([("ride", "10:04", "10:11"), ("tr", "10:14", "10:56"), ("ride", "10:56", "10:58")], a, b)}
<div class="say"><span class="sw"><i class="tr"></i></span><div>Bikes allowed on the Mildmay<br><em>10:14 from Highbury &amp; Islington</em></div></div>
</div>
<div class="opt"><div class="l1"><span class="n disp">8</span><span class="u">min riding</span><span class="a">Arrive 11:13</span></div>
<div class="d">Next Mildmay, 10:29 from Highbury &amp; Islington</div>
{line([("ride", "10:19", "10:26"), ("tr", "10:29", "11:11"), ("ride", "11:11", "11:13")], a, b)}</div>
<div class="opt"><div class="l1"><span class="n disp">9</span><span class="u">min riding</span><span class="a">Arrive 10:58</span></div>
<div class="d">Mildmay, 10:21 from Camden Road</div>
{line([("ride", "10:09", "10:17"), ("tr", "10:21", "10:56"), ("ride", "10:56", "10:58")], a, b)}</div>
<div class="opt"><div class="l1"><span class="n disp">71</span><span class="u">min riding</span><span class="a">Arrive 11:11</span></div>
<div class="d">Ride all the way, 17 km</div>
{line([("ride", "10:00", "11:11")], a, b)}</div>
<div class="btn">See the route{ic("arrow_forward")}</div></div>'''


def route():
    return f'''<div class="ph light">
<div class="map"><svg width="390" height="172" viewBox="0 0 390 172">
<path d="M-10 142C70 120 118 158 190 136S300 96 402 124" stroke="#BCCBD8" stroke-width="16" fill="none"/>
<g stroke="#F4F6F8" stroke-width="4" fill="none"><path d="M0 44L390 86M60 0L120 172M210 0L180 172M320 0L290 172M0 104L390 40"/></g>
<path d="M300 72C250 66 214 46 160 58S84 92 64 128" stroke="#2E6BB4" stroke-width="7" fill="none" stroke-linecap="round"/>
<path d="M334 42L304 69" stroke="#E04400" stroke-width="7" stroke-dasharray="0.1 11" stroke-linecap="round" fill="none"/>
<path d="M60 134L38 156" stroke="#E04400" stroke-width="7" stroke-dasharray="0.1 11" stroke-linecap="round" fill="none"/><circle cx="36" cy="158" r="7" fill="#E04400"/><circle cx="336" cy="40" r="7" fill="#E04400"/><circle cx="302" cy="72" r="7" fill="#fff" stroke="#101216" stroke-width="3"/><circle cx="64" cy="128" r="7" fill="#fff" stroke="#101216" stroke-width="3"/>
</svg></div>
<div class="sb" style="position:absolute;left:0;right:0;top:0"><span>10:02</span><i>{ic("signal_cellular_alt")}{ic("wifi")}{ic("battery_full")}</i></div>
<div class="back">{ic("arrow_back")}</div>
<div class="plate" style="margin-top:10px;padding:12px 16px 14px"><div class="top" style="align-items:center"><div><div class="lab" style="font-size:20px;padding:0">Leave by</div><div class="num disp" style="font-size:68px;line-height:.95">10:04</div></div><span class="when">Arrive <b>10:58</b><br><b>8 min</b> riding<br>54 min total</span></div></div>
<div class="spine">
<div class="st"><span class="tm">10:04</span><div class="gut"><i class="g-ride"></i></div><div class="bd"><b>Ride 7 min to Highbury &amp; Islington</b><span>1.6 km</span></div></div>
<div class="st"><span class="tm">10:11</span><div class="gut"><i class="g-st"></i></div><div class="bd"><b>Into the station</b><span>3 lifts, 2 escalators</span></div></div>
<div class="st"><span class="tm">10:14</span><div class="gut"><i class="g-tr"></i></div><div class="bd"><b><span class="lchip" style="display:inline-block;color:#fff">Mildmay</span>to Kew Gardens</b><span>15 stops, towards Richmond. Off at 10:56.</span>
<div class="perm"><span class="sw"><i class="tr"></i></span><div><b>Bikes allowed</b><span>Weekend, no peak limits</span></div></div>
<div class="src"><u>TfL rules, checked 2 Nov 2026</u>{ic("chevron_right", 'style="font-size:18px"')}</div></div></div>
<div class="st"><span class="tm">10:56</span><div class="gut"><i class="g-st"></i></div><div class="bd" style="padding-bottom:8px"><b>Out of the station</b></div></div>
<div class="st"><span class="tm">10:58</span><div class="gut"><i class="g-ride"></i></div><div class="bd"><b>Ride 1 min to Kew Gardens</b></div></div>
</div>
<div class="btn go">Start ride in Maps{ic("open_in_new")}</div></div>'''


def plan():
    def d(name, wk, on=False):
        return f'<div class="day{" on" if on else ""}">{name}{windows("05:00", "24:00", wk)}</div>'
    a, b = "05:00", "24:00"
    return f'''<div class="ph light">{SB("11:02")}
<div class="bar"><span class="ib">{ic("arrow_back")}</span><div class="t"><b>Holloway to Kew Gardens</b><span>Today, now</span></div></div>
{chips()}
<div class="scrim"></div>
<div class="sheet"><div class="grab"></div>
<h3 class="disp">When are you leaving?</h3>
<div class="days">{d("Today", True)}{d("Wed 4", True, True)}{d("Sat 7", False)}{d("Sun 8", False)}<div class="day cal">{ic("calendar_month")}</div></div>
<div class="plate" style="margin:0 0 20px"><div class="big disp">08:30</div>
<div class="say" style="margin-top:8px"><span class="sw" style="color:#fff;width:26px"><i class="cut" style="left:13px;right:auto"></i></span><div>No Overground bikes until 09:30<br><em>Wednesday 4 November</em></div></div></div>
<div class="scrub">{windows(a, b, True)}<i class="thumb" style="left:{(510-300)/(1440-300)*100:.1f}%"></i></div>
<div class="tk" style="margin:4px 0 0;color:var(--ink2)"><span style="left:5.3%">06:00</span><span style="left:47.4%">14:00</span><span style="left:89.5%">22:00</span></div>
</div>
<div class="btn" style="z-index:3">Show routes for Wed 08:30{ic("arrow_forward")}</div></div>'''


def blocked():
    a, b = "08:00", "10:00"
    return f'''<div class="ph light">{SB("8:15")}
<div class="bar"><span class="ib">{ic("arrow_back")}</span><div class="t"><b>Holloway to Hackney, Mare Street</b><span>Wed 4 Nov, now 08:15</span></div><span class="ib">{ic("schedule")}</span></div>
{chips()}
{axis(["08:15", "09:00", "09:30", "10:00"], a, b)}
<div class="plate">
<div class="top"><span class="num disp">9</span><span class="lab">min<br>riding</span><span class="when">Leave <b>09:20</b><br>Arrive <b>09:42</b></span></div>
{line([("wait", "08:15", "09:20"), ("ride", "09:20", "09:27"), ("tr", "09:31", "09:40"), ("ride", "09:40", "09:42"), ("now", "08:15", "08:15")], a, b)}
<div class="say"><span class="sw"><i class="tr"></i></span><div>First Mildmay that takes bikes, 09:31<br><em>From Caledonian Road &amp; Barnsbury. No Overground bikes until 09:30.</em></div></div>
</div>
<div class="opt"><div class="l1"><span class="n disp">22</span><span class="u">min riding</span><span class="a">Arrive 08:37</span></div>
<div class="d">Ride all the way, leave now</div>
{line([("ride", "08:15", "08:37")], a, b)}</div>
<div class="opt" style="border:0"><div class="l1"><span class="u"><s>08:25</s> &nbsp;<s>08:28</s> &nbsp;<s>08:30</s></span><span class="a">Not allowed</span></div>
<div class="d">No bikes 07:30–09:30. TfL rules, 2 Nov</div>
{line([("tr", "08:25", "08:28"), ("cut", "08:29", "08:29"), ("tr", "08:30", "08:34")], a, b)}</div>
<div class="btn">See the route{ic("arrow_forward")}</div></div>'''


def thameslink():
    a, b = "11:00", "12:00"
    return f'''<div class="ph light">{SB("10:58")}
<div class="bar"><span class="ib">{ic("arrow_back")}</span><div class="t"><b>Holloway to Herne Hill</b><span>Wed 4 Nov, 11:00</span></div><span class="ib">{ic("schedule")}</span></div>
{chips()}
{axis(["11:00", "11:30", "12:00"], a, b)}
<div class="plate">
<div class="top"><span class="num disp">11</span><span class="lab">min<br>riding</span><span class="when">Leave <b>11:10</b><br>Arrive <b>11:53</b></span></div>
{line([("ride", "11:10", "11:19"), ("out", "11:22", "11:49"), ("ride", "11:51", "11:53")], a, b)}
<div class="say"><span class="sw"><i class="tr out"></i></span><div>Allowed, space not guaranteed<br><em>Thameslink 11:22 from Kentish Town. Staff may refuse a busy train.</em></div></div>
</div>
<div class="opt"><div class="l1"><span class="n disp">14</span><span class="u">min riding</span><span class="a">Arrive 11:53</span></div>
<div class="d">Space not guaranteed. 11:27 from St Pancras</div>
{line([("ride", "11:12", "11:24"), ("out", "11:27", "11:49"), ("ride", "11:51", "11:53")], a, b)}</div>
<div class="opt"><div class="l1"><span class="n disp">45</span><span class="u">min riding</span><span class="a">Arrive 11:45</span></div>
<div class="d">Ride all the way</div>
{line([("ride", "11:00", "11:45")], a, b)}</div>
<div class="btn">See the route{ic("arrow_forward")}</div></div>'''


def unconfirmed():
    a, b = "15:40", "16:40"
    return f'''<div class="ph light">{SB("15:38")}
<div class="bar"><span class="ib">{ic("arrow_back")}</span><div class="t"><b>Holloway to Mill Hill Broadway</b><span>Wed 4 Nov, 15:40</span></div><span class="ib">{ic("schedule")}</span></div>
{chips()}
{axis(["15:40", "16:00", "16:30"], a, b)}
<div class="plate">
<div class="top"><span class="num disp">50</span><span class="lab">min<br>riding</span><span class="when">Leave <b>15:40</b><br>Arrive <b>16:30</b></span></div>
{line([("ride", "15:40", "16:30")], a, b)}
<div class="say"><span class="ms" style="font-size:20px">pedal_bike</span><div>Ride all the way<br><em>The best confirmed option</em></div></div>
</div>
<div class="opt"><div class="l1"><span class="n disp">10</span><span class="u">min riding</span><span class="a">Arrive 16:19</span></div>
<div class="d">Unconfirmed: train time estimated, probably allowed. Thameslink 16:03 from Kentish Town</div>
{line([("ride", "15:52", "16:00"), ("hat", "16:03", "16:15"), ("ride", "16:17", "16:19")], a, b)}</div>
<div class="btn">See the route{ic("arrow_forward")}</div></div>'''


def forms():
    rows = [('<i class="tr"></i>', "Allowed", "Confirmed for this train and time."),
            ('<i class="tr out"></i>', "Space not guaranteed", "Allowed, at staff discretion. Thameslink from Kentish Town."),
            ('<i class="tr hat"></i>', "Unconfirmed", "A train time was estimated. Ranked below confirmed."),
            ('<i class="cut" style="left:28px"></i>', "Not allowed", "Always with the reason, and never offered as an option.")]
    return "".join(f'<div class="fr"><span class="sw">{s}</span><div><b>{t}</b><span>{d}</span></div></div>' for s, t, d in rows)


PANELS = f'''<div class="panels">
<div class="pn"><h4>The mark</h4>
<div class="word">{mark(120)}cutline</div>
<div class="icons"><div class="icon">{mark(78, "#FF5414", "#FFFFFF")}</div><div class="icon or">{mark(72, "#101216", "#101216")}</div></div>
<p>Dots ride, a cut, then the solid train. The name is a working title.</p></div>
<div class="pn"><h4>Colour with jobs</h4><div class="swatches">
<div class="s" style="background:#FF5414">Signal orange<br>You, riding</div>
<div class="s" style="background:#101216;color:#fff">Ink<br>The answer, and actions</div>
<div class="s" style="background:#ECEFF2;box-shadow:inset 0 0 0 1.5px #C3C9D0">Pale steel<br>Ground</div>
<div class="s" style="background:#2E6BB4;color:#fff">Line colours<br>Data only</div>
</div></div>
<div class="pn"><h4>Type</h4><div class="tp">8 10:14</div>
<p style="margin-top:14px">Archivo condensed for the numbers and headlines.</p>
<p style="margin-top:12px;font-size:20px">Bikes allowed on the Mildmay.</p><p style="margin-top:6px">Roboto for everything else, tabular figures, 14sp minimum.</p></div>
<div class="pn"><h4>What the line says</h4>{forms()}</div>
</div>'''

html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Cutline: the cut line</title>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&family=Roboto:wght@400;500;600;700&family=Material+Symbols+Outlined&display=block" rel="stylesheet">
<style>{CSS}</style></head><body>
<div class="head"><h1>Cutline, the core flow</h1><p>Android, light by default for daylight on the street</p></div>
<div class="row">
<div>{home()}<div class="cap"><b>Open</b>Today's bike windows, then where to</div></div>
<div>{results()}<div class="cap"><b>Results</b>Every option on one clock, riding first</div></div>
<div>{route()}<div class="cap"><b>Route</b>The line turns into the spine</div></div>
<div>{plan()}<div class="cap"><b>Plan ahead</b>Days show their cuts before you pick</div></div>
<div>{blocked()}<div class="cap"><b>Blocked by peak</b>The way forward first, the reason beside it</div></div>
</div>
<div class="row lower">
<div>{home("light", "08:15", "Bikes back at 09:30", "08:15", "17%")}<div class="cap"><b>Open in the peak</b>The headline flips to when you can travel</div></div>
<div>{home("dark", "21:40", "Bikes OK tonight", "21:40", "87.7%")}<div class="cap"><b>Open at night</b>The field stays, the rest goes dark</div></div>
<div>{thameslink()}<div class="cap"><b>Space not guaranteed</b>The train line goes hollow, and says why</div></div>
<div>{unconfirmed()}<div class="cap"><b>Unconfirmed</b>Confirmed ranks first; the estimate stays visible</div></div>
<div>{results("dark", "21:40")}<div class="cap"><b>Night results</b>The plate reverses; the line keeps its meaning</div></div>
</div>
{PANELS}
<p style="margin-top:28px;font-size:18px;color:#22262C">Holloway journeys come from engine runs. Open in the peak, Blocked by peak and Unconfirmed are illustrative sample data; the bike rules are real.</p>
</body></html>'''

Path(__file__).with_name("index.html").write_text(html)
print("written", len(html))
