#!/usr/bin/env python3
"""
FreeMatchs → KIRA GATE ACCESS (HTML) + Wiseplay M3U
"""
import json, re, html as html_lib, requests
from pathlib import Path
from datetime import datetime, timezone

BASE = "https://web.freematchs.com"
API  = f"{BASE}/api/proxy.php"
UA = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36")

OUT_HTML = Path("kira_free.html")
OUT_M3U  = Path("kira_free.m3u")
RAW_JSON = Path("freematchs_raw.json")

# ─────────────────────────────────────────────────────────────────────────────
# 1) FETCH
# ─────────────────────────────────────────────────────────────────────────────
def fetch_all():
    s = requests.Session()
    s.headers.update({
        "User-Agent": UA, "Accept": "*/*",
        "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": f"{BASE}/",
    })
    r = s.get(f"{BASE}/", timeout=25); r.raise_for_status()
    token = re.search(r'"ad_token"\s*:\s*"([^"]+)"', r.text).group(1)
    r2 = s.get(f"{API}?action=list_published&ad_token={token}", timeout=25)
    r2.raise_for_status()
    return r2.json()

# ─────────────────────────────────────────────────────────────────────────────
# 2) HELPERS
# ─────────────────────────────────────────────────────────────────────────────
DAYS   = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
MONTHS = ["January","February","March","April","May","June",
          "July","August","September","October","November","December"]

def fmt_datetime(ts: str):
    if not ts: return ("--:--","")
    try:
        dt = datetime.fromisoformat(ts.replace("Z","+00:00"))
        if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone()
        return (dt.strftime("%H:%M"),
                f"{DAYS[dt.weekday()]}, {dt.day:02d} {MONTHS[dt.month-1]} {dt.year}")
    except Exception:
        return (ts, "")

def status_html(ev: dict) -> str:
    state = (ev.get("eventState") or "").lower()
    st    = (ev.get("strStatus") or "").upper()
    score_h = ev.get("intHomeScore") or ""
    score_a = ev.get("intAwayScore") or ""
    prog = ev.get("strProgress") or ""

    if state == "live" or st in ("1H","2H","HT","ET","PEN","LIVE"):
        extra = f" {prog}'" if prog else ""
        return f'<span class="status-live">🔴 LIVE{extra} {score_h}-{score_a}</span>'
    if state == "finished" or st in ("FT","AET","PEN"):
        if score_h or score_a:
            return f'<span class="status-finished">✓ {score_h}-{score_a}</span>'
        return '<span class="status-finished">✓ FINITO</span>'
    return '<span class="status-next">⏳ PROSSIMO</span>'

def prioritize_streams(streams):
    if not streams: return []
    tier_rank = {"admin": 0, "owner": 1, "other": 2}
    prio_rank = {"first": 0, "normal": 1}
    return sorted(streams, key=lambda s: (
        tier_rank.get(s.get("tier",""), 9),
        prio_rank.get(s.get("priority",""), 9),
    ))

# ─────────────────────────────────────────────────────────────────────────────
# 3) TEMPLATE HTML (Cyber Gate)
# ─────────────────────────────────────────────────────────────────────────────
HTML_HEAD = """<!DOCTYPE html>
    <html lang="it">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>CYBER GATE ACCESS</title>
        <link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Audiowide&family=Grotesk:wght@400;700&display=swap" rel="stylesheet">
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: 'Grotesk', sans-serif; background: #0a0a0a; color: #00ffcc; min-height: 100vh; overflow-x: hidden; position: relative; }
            .matrix-bg { position: fixed; top: 0; left: 0; width: 100%; height: 100%; z-index: -1; background: #0a0a0a; overflow: hidden; }
            .matrix-bg::before { content: ''; position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(0, 255, 204, 0.03) 2px, rgba(0, 255, 204, 0.03) 4px); animation: matrixScroll 15s linear infinite; }
            @keyframes matrixScroll { 0% { transform: translateY(0); } 100% { transform: translateY(100%); } }
            .container { max-width: 1200px; margin: 0 auto; padding: 20px; position: relative; z-index: 1; }
            .header { text-align: center; padding: 30px 0 40px; border-bottom: 2px solid rgba(0, 255, 204, 0.3); margin-bottom: 40px; }
            .header h1 { font-family: 'Orbitron', sans-serif; font-weight: 900; font-size: 3.5rem; text-shadow: 0 0 20px rgba(0, 255, 204, 0.5); background: linear-gradient(135deg, #00ffcc, #00ccff); -webkit-background-clip: text; -webkit-text-fill-color: transparent; letter-spacing: 4px; }
            .header .subtitle { font-family: 'Audiowide', cursive; color: #88ffdd; font-size: 1.2rem; margin-top: 10px; }
            .event-counter { text-align: center; font-family: 'Orbitron', monospace; font-size: 1.2rem; color: #00ffcc; background: rgba(0, 255, 204, 0.08); border: 1px solid rgba(0, 255, 204, 0.2); padding: 12px 20px; border-radius: 30px; display: inline-block; margin: 0 auto 30px; }
            .event-counter span { font-weight: 900; font-size: 1.5rem; }
            .events-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 25px; margin-top: 20px; }
            .event-card { background: rgba(0, 30, 30, 0.7); backdrop-filter: blur(10px); border: 1px solid rgba(0, 255, 204, 0.2); border-radius: 15px; padding: 25px; transition: all 0.3s ease; display: flex; flex-direction: column; }
            .event-card:hover { transform: translateY(-5px); border-color: rgba(0, 255, 204, 0.6); box-shadow: 0 0 40px rgba(0, 255, 204, 0.15); }
            .event-info h3 { font-family: 'Orbitron', sans-serif; font-weight: 700; font-size: 1.3rem; color: #00ffcc; margin-bottom: 8px; }
            .event-info .competition { font-family: 'Audiowide', cursive; color: #88ffdd; font-size: 0.9rem; background: rgba(0, 255, 204, 0.1); padding: 4px 12px; border-radius: 20px; display: inline-block; margin-bottom: 10px; }
            .event-info .datetime { color: #88ddff; font-size: 0.9rem; opacity: 0.8; }
            .fonte-badge { display: inline-block; font-size: 0.75rem; background: rgba(0, 255, 204, 0.15); color: #88ffdd; padding: 2px 12px; border-radius: 12px; margin-top: 5px; border: 1px solid rgba(0, 255, 204, 0.2); }
            .language-badge { display: inline-block; font-size: 0.75rem; background: rgba(0, 255, 204, 0.1); color: #88ffdd; padding: 2px 12px; border-radius: 12px; margin-top: 5px; margin-left: 5px; border: 1px solid rgba(0, 255, 204, 0.15); }
            .status-live { display: inline-block; font-size: 0.7rem; background: rgba(255, 0, 0, 0.3); color: #ff4444; padding: 2px 10px; border-radius: 12px; margin-left: 8px; animation: pulse 1.5s ease-in-out infinite; }
            .status-next { display: inline-block; font-size: 0.7rem; background: rgba(0, 100, 255, 0.3); color: #4488ff; padding: 2px 10px; border-radius: 12px; margin-left: 8px; }
            .status-finished { display: inline-block; font-size: 0.7rem; background: rgba(100, 100, 100, 0.3); color: #888888; padding: 2px 10px; border-radius: 12px; margin-left: 8px; }
            @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
            .event-links { margin-top: 15px; padding-top: 15px; border-top: 1px solid rgba(0, 255, 204, 0.15); }
            .server-link { display: inline-block; font-family: 'Orbitron', monospace; font-weight: 700; color: #0a0a0a; background: #00ffcc; padding: 12px 24px; border-radius: 8px; text-decoration: none; text-align: center; width: 100%; transition: all 0.3s ease; }
            .server-link:hover { background: #00ddbb; box-shadow: 0 0 40px rgba(0, 255, 204, 0.5); }
            .dropdown select { width: 100%; padding: 12px 15px; background: rgba(0, 20, 20, 0.9); color: #00ffcc; border: 1px solid rgba(0, 255, 204, 0.4); border-radius: 10px; font-family: 'Orbitron', monospace; font-size: 0.85rem; cursor: pointer; outline: none; }
            .no-link { display: inline-block; font-family: 'Orbitron', monospace; color: #666; text-align: center; width: 100%; padding: 10px; }
            .footer { text-align: center; padding: 40px 0 20px; margin-top: 60px; border-top: 1px solid rgba(0, 255, 204, 0.2); color: #88ddff; opacity: 0.7; }
            .footer .neon-text { font-family: 'Orbitron', monospace; color: #00ffcc; font-size: 1rem; }
        </style>
    </head>
    <body>
        <div class="matrix-bg"></div>
        <div class="container">
            <header class="header">
                <h1>KIRA GATE ACCESS</h1>
                <p class="subtitle">• Embedded Live Sports •</p>
            </header>
            <div style="text-align: center;">
                <div class="event-counter">
                    🎯 <span>%%COUNT%%</span> eventi disponibili
                </div>
            </div>
            <div class="events-grid">
"""

HTML_FOOT = """
            </div>
            <footer class="footer">
                <p class="neon-text">KIRA GSI SPORT • Eventi in Diretta • 2026 • Developed by KIRA GSI GROUP</p>
            </footer>
        </div>
    </body>
    </html>
"""

# ─────────────────────────────────────────────────────────────────────────────
# 4) RENDER CARD
# ─────────────────────────────────────────────────────────────────────────────
def render_card(ev: dict) -> str:
    title  = html_lib.escape(ev.get("strEvent","Evento"))
    league = html_lib.escape(ev.get("strLeague","Sport") or "Sport")
    time_str, date_str = fmt_datetime(ev.get("strTimestamp",""))
    status = status_html(ev)
    streams = prioritize_streams(ev.get("streams") or [])

    if streams:
        src = streams[0].get("owner_display_name") or streams[0].get("tier") or "streamxhd.com"
    else:
        src = "streamxhd.com"
    fonte = html_lib.escape(src)

    if len(streams) == 1:
        s0 = streams[0]
        url = html_lib.escape(s0.get("url",""), quote=True)
        links_html = f'<a href="{url}" target="_blank" class="server-link">▶ GUARDA IN DIRETTA</a>'
    elif len(streams) > 1:
        opts = ['<option value="">📡 Scegli il server...</option>']
        for s in streams:
            u = html_lib.escape(s.get("url",""), quote=True)
            n = s.get("name") or "server"
            lang = s.get("language","")
            label = f"{n}" + (f" ({lang})" if lang else "")
            opts.append(f'<option value="{u}">{html_lib.escape(label)}</option>')
        links_html = (
            '<div class="dropdown"><select '
            'onchange="window.open(this.value, \'_blank\'); this.selectedIndex=0;">'
            + "".join(opts) + '</select></div>'
        )
    else:
        links_html = '<span class="no-link">⚠ Nessun link disponibile</span>'

    return f"""
        <div class="event-card">
            <div class="event-info">
                <h3>{title} {status}</h3>
                <p class="competition">🏆 {league}</p>
                <p class="datetime">🕒 {time_str} • 📅 {date_str}</p>
                <span class="fonte-badge">📡 {fonte}</span>
            </div>
            <div class="event-links">
                {links_html}
            </div>
        </div>
        """

# ─────────────────────────────────────────────────────────────────────────────
# 5) WRITERS
# ─────────────────────────────────────────────────────────────────────────────
def write_html(events):
    parts = [HTML_HEAD.replace("%%COUNT%%", str(len(events)))]
    for ev in events:
        parts.append(render_card(ev))
    parts.append(HTML_FOOT)
    OUT_HTML.write_text("".join(parts), encoding="utf-8")

def write_m3u(events):
    lines = ["#EXTM3U"]
    for ev in events:
        title = ev.get("strEvent","Evento")
        league = ev.get("strLeague","Sport") or "Sport"
        streams = prioritize_streams(ev.get("streams") or [])
        for i, s in enumerate(streams, 1):
            name = s.get("name") or f"Server {i}"
            url  = s.get("url") or ""
            if not url:
                continue
            label = f'{title} — {name}'
            if len(streams) > 1:
                label += f' ({i})'
            lines.append(f'#EXTINF:-1 tvg-name="{label}" group-title="{league}",{label}')
            lines.append(url)
    OUT_M3U.write_text("\n".join(lines) + "\n", encoding="utf-8")

# ─────────────────────────────────────────────────────────────────────────────
# 6) MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    print("→ Fetch list_published...")
    raw = fetch_all()
    RAW_JSON.write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✓ JSON salvato: {RAW_JSON}")

    events = raw.get("events") or []
    print(f"✓ {len(events)} eventi ricevuti")

    events_with_streams = [e for e in events if e.get("streams")]
    print(f"✓ {len(events_with_streams)} con streams")

    def sort_key(ev):
        st = (ev.get("eventState") or "").lower()
        prio = 0 if st == "live" else (1 if st == "" else 2)
        try:
            ts = datetime.fromisoformat(ev["strTimestamp"].replace("Z","+00:00")).timestamp()
        except Exception:
            ts = 0
        return (prio, ts)
    events_with_streams.sort(key=sort_key)

    write_html(events_with_streams)
    print(f"✓ HTML: {OUT_HTML} ({OUT_HTML.stat().st_size} bytes)")
    write_m3u(events_with_streams)
    print(f"✓ M3U:  {OUT_M3U} ({OUT_M3U.stat().st_size} bytes)")

if __name__ == "__main__":
    main()
