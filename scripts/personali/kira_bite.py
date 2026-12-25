#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sportsbite_to_kira.py
Genera un file HTML con lo stesso template di kira_ultra.html
a partire dall'API https://sportsbite.org/api/schedule
"""

import requests
import html
from datetime import datetime, timezone
from collections import defaultdict

API_URL = "https://sportsbite.org/api/schedule"
OUTPUT_FILE = "kira_bite.html"

# ---------- CONFIGURAZIONE ----------
PARAMS = {
    "limit": 200,
    # "date": "2026-09-30",   # opzionale YYYY-MM-DD
    # "sport": "football",    # opzionale
    # "status": "live",       # opzionale
}

# Mappa sport -> emoji (usata nel badge competizione)
SPORT_EMOJI = {
    "football": "⚽",
    "basketball": "🏀",
    "hockey": "🏒",
    "baseball": "⚾",
    "tennis": "🎾",
    "mma": "🥊",
    "boxing": "🥊",
    "motorsport": "🏎️",
    "rugby": "🏉",
    "volleyball": "🏐",
    "handball": "🤾",
    "cricket": "🏏",
    "american_football": "🏈",
    "golf": "⛳",
}
DEFAULT_EMOJI = "🏆"

# ---------- FETCH ----------
def fetch_events(params):
    r = requests.get(API_URL, params=params, timeout=20,
                     headers={"User-Agent": "KiraGate/1.0 (+https://sportsbite.org)"})
    r.raise_for_status()
    data = r.json()
    # L'API può restituire una lista oppure un oggetto con chiave 'events'/'data'
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in ("events", "data", "results", "items"):
            if k in data and isinstance(data[k], list):
                return data[k]
    return []

# ---------- UTILS ----------
def esc(v):
    return html.escape(str(v)) if v is not None else ""

def parse_dt(s):
    if not s:
        return None
    try:
        # gestisce 'Z' finale
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None

def fmt_time(dt):
    return dt.strftime("%H:%M") if dt else "--:--"

def fmt_date(dt):
    # es. "Wednesday, 30 September 2026"
    return dt.strftime("%A, %d %B %Y") if dt else ""

def status_badge(status):
    s = (status or "").lower()
    if s in ("live", "inprogress", "in_play", "playing"):
        return '<span class="status-live">🔴 LIVE</span>'
    if s in ("finished", "ended", "ft", "final"):
        return '<span class="status-finished">✅ FINITO</span>'
    # default: prossimo
    return '<span class="status-next">⏳ PROSSIMO</span>'

def normalize_event(ev):
    """Estrae i campi utili da un evento dell'API."""
    title = ev.get("title") or ev.get("name") or "Evento"
    sport = (ev.get("sport") or "").lower()
    status = ev.get("status") or ev.get("state") or ""

    # torneo / competizione
    tournament = ev.get("tournament") or {}
    comp_name = (tournament.get("name") if isinstance(tournament, dict) else None) \
                or ev.get("competition") or ev.get("league") or sport.title() or "Sport"

    # squadre
    teams = ev.get("teams") or {}
    if isinstance(teams, dict):
        home = (teams.get("home") or {}).get("name") if isinstance(teams.get("home"), dict) else teams.get("home")
        away = (teams.get("away") or {}).get("name") if isinstance(teams.get("away"), dict) else teams.get("away")
    else:
        home = away = None

    if not home or not away:
        # fallback: prova a splittare il titolo su " vs "
        parts = title.split(" vs ") if " vs " in title else title.split(" - ")
        if len(parts) == 2:
            home, away = parts[0].strip(), parts[1].strip()

    # data/ora
    dt = parse_dt(ev.get("starts_at") or ev.get("start_time") or ev.get("date") or ev.get("datetime"))

    # streams
    streams = ev.get("streams") or []
    links = []
    if isinstance(streams, list):
        for st in streams:
            if isinstance(st, dict):
                url = st.get("embed_url") or st.get("url") or st.get("link")
                name = st.get("name") or st.get("id") or "Server"
                if url:
                    links.append({"url": url, "name": name})
    # embed_url di fallback
    if not links and ev.get("embed_url"):
        links.append({"url": ev["embed_url"], "name": "Server 1"})

    # fonte (dominio)
    fonte = ""
    if links:
        try:
            from urllib.parse import urlparse
            fonte = urlparse(links[0]["url"]).netloc
        except Exception:
            fonte = ""

    return {
        "title": title,
        "home": home,
        "away": away,
        "comp": comp_name,
        "sport": sport,
        "status": status,
        "dt": dt,
        "links": links,
        "fonte": fonte,
        "lang": ev.get("language") or "",
    }

# ---------- RENDER ----------
def render_link_block(links):
    if not links:
        return '<span class="no-link">⛔ NESSUN LINK</span>'
    if len(links) == 1:
        l = links[0]
        return (f'<a href="{esc(l["url"])}" target="_blank" '
                f'class="server-link">▶ GUARDA IN DIRETTA</a>')
    # multi: dropdown
    opts = "\n".join(
        f'<option value="{esc(l["url"])}">{esc(l["name"])}</option>'
        for l in links
    )
    return (
        '<div class="dropdown">\n'
        '    <select onchange="window.open(this.value, \'_blank\'); this.selectedIndex=0;">\n'
        '        <option value="">📡 Scegli il server...</option>\n'
        f'        {opts}\n'
        '    </select>\n'
        '</div>\n'
    )

def render_card(ev):
    e = normalize_event(ev)
    emoji = SPORT_EMOJI.get(e["sport"], DEFAULT_EMOJI)
    title = esc(e["title"])
    comp = f'{emoji} {esc(e["comp"])}'
    time_s = fmt_time(e["dt"])
    date_s = esc(fmt_date(e["dt"]))
    badge = status_badge(e["status"])
    fonte = f'<span class="fonte-badge">📡 {esc(e["fonte"])}</span>' if e["fonte"] else ""
    lang = f'<span class="language-badge">🌐 {esc(e["lang"])}</span>' if e["lang"] else ""
    links_html = render_link_block(e["links"])

    return f'''
        <div class="event-card">
            <div class="event-info">
                <h3>{title} {badge}</h3>
                <p class="competition">{comp}</p>
                <p class="datetime">🕒 {time_s} • 📅 {date_s}</p>
                {fonte}
                {lang}
            </div>
            <div class="event-links">
                {links_html}
            </div>
        </div>
        '''

def render_page(events):
    cards = "\n".join(render_card(ev) for ev in events)
    n = len(events)
    return f'''<!DOCTYPE html>
    <html lang="it">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>CYBER GATE ACCESS</title>
        <link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Audiowide&family=Grotesk:wght@400;700&display=swap" rel="stylesheet">
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            body {{
                font-family: 'Grotesk', sans-serif;
                background: #0a0a0a;
                color: #00ffcc;
                min-height: 100vh;
                overflow-x: hidden;
                position: relative;
            }}
            .matrix-bg {{
                position: fixed; top: 0; left: 0; width: 100%; height: 100%; z-index: -1; background: #0a0a0a; overflow: hidden;
            }}
            .matrix-bg::before {{
                content: ''; position: absolute; top: 0; left: 0; width: 100%; height: 100%;
                background: repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(0, 255, 204, 0.03) 2px, rgba(0, 255, 204, 0.03) 4px);
                animation: matrixScroll 15s linear infinite;
            }}
            @keyframes matrixScroll {{ 0% {{ transform: translateY(0); }} 100% {{ transform: translateY(100%); }} }}
            .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; position: relative; z-index: 1; }}
            .header {{ text-align: center; padding: 30px 0 40px; border-bottom: 2px solid rgba(0, 255, 204, 0.3); margin-bottom: 40px; }}
            .header h1 {{
                font-family: 'Orbitron', sans-serif; font-weight: 900; font-size: 3.5rem;
                text-shadow: 0 0 20px rgba(0, 255, 204, 0.5);
                background: linear-gradient(135deg, #00ffcc, #00ccff);
                -webkit-background-clip: text; -webkit-text-fill-color: transparent; letter-spacing: 4px;
            }}
            .header .subtitle {{ font-family: 'Audiowide', cursive; color: #88ffdd; font-size: 1.2rem; margin-top: 10px; }}
            .event-counter {{
                text-align: center; font-family: 'Orbitron', monospace; font-size: 1.2rem; color: #00ffcc;
                background: rgba(0, 255, 204, 0.08); border: 1px solid rgba(0, 255, 204, 0.2);
                padding: 12px 20px; border-radius: 30px; display: inline-block; margin: 0 auto 30px;
            }}
            .event-counter span {{ font-weight: 900; font-size: 1.5rem; }}
            .events-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 25px; margin-top: 20px; }}
            .event-card {{
                background: rgba(0, 30, 30, 0.7); backdrop-filter: blur(10px); border: 1px solid rgba(0, 255, 204, 0.2);
                border-radius: 15px; padding: 25px; transition: all 0.3s ease; display: flex; flex-direction: column;
            }}
            .event-card:hover {{ transform: translateY(-5px); border-color: rgba(0, 255, 204, 0.6); box-shadow: 0 0 40px rgba(0, 255, 204, 0.15); }}
            .event-info h3 {{ font-family: 'Orbitron', sans-serif; font-weight: 700; font-size: 1.3rem; color: #00ffcc; margin-bottom: 8px; }}
            .event-info .competition {{
                font-family: 'Audiowide', cursive; color: #88ffdd; font-size: 0.9rem;
                background: rgba(0, 255, 204, 0.1); padding: 4px 12px; border-radius: 20px; display: inline-block; margin-bottom: 10px;
            }}
            .event-info .datetime {{ color: #88ddff; font-size: 0.9rem; opacity: 0.8; }}
            .fonte-badge {{
                display: inline-block; font-size: 0.75rem; background: rgba(0, 255, 204, 0.15);
                color: #88ffdd; padding: 2px 12px; border-radius: 12px; margin-top: 5px; border: 1px solid rgba(0, 255, 204, 0.2);
            }}
            .language-badge {{
                display: inline-block; font-size: 0.75rem; background: rgba(0, 255, 204, 0.1);
                color: #88ffdd; padding: 2px 12px; border-radius: 12px; margin-top: 5px; margin-left: 5px;
                border: 1px solid rgba(0, 255, 204, 0.15);
            }}
            .status-live {{
                display: inline-block; font-size: 0.7rem; background: rgba(255, 0, 0, 0.3);
                color: #ff4444; padding: 2px 10px; border-radius: 12px; margin-left: 8px;
                animation: pulse 1.5s ease-in-out infinite;
            }}
            .status-next {{
                display: inline-block; font-size: 0.7rem; background: rgba(0, 100, 255, 0.3);
                color: #4488ff; padding: 2px 10px; border-radius: 12px; margin-left: 8px;
            }}
            .status-finished {{
                display: inline-block; font-size: 0.7rem; background: rgba(100, 100, 100, 0.3);
                color: #888888; padding: 2px 10px; border-radius: 12px; margin-left: 8px;
            }}
            @keyframes pulse {{
                0%, 100% {{ opacity: 1; }}
                50% {{ opacity: 0.5; }}
            }}
            .event-links {{ margin-top: 15px; padding-top: 15px; border-top: 1px solid rgba(0, 255, 204, 0.15); }}
            .server-link {{
                display: inline-block; font-family: 'Orbitron', monospace; font-weight: 700; color: #0a0a0a;
                background: #00ffcc; padding: 12px 24px; border-radius: 8px; text-decoration: none;
                text-align: center; width: 100%; transition: all 0.3s ease;
            }}
            .server-link:hover {{ background: #00ddbb; box-shadow: 0 0 40px rgba(0, 255, 204, 0.5); }}
            .dropdown select {{
                width: 100%; padding: 12px 15px; background: rgba(0, 20, 20, 0.9); color: #00ffcc;
                border: 1px solid rgba(0, 255, 204, 0.4); border-radius: 10px; font-family: 'Orbitron', monospace;
                font-size: 0.85rem; cursor: pointer; outline: none;
            }}
            .no-link {{
                display: inline-block; font-family: 'Orbitron', monospace; color: #666;
                text-align: center; width: 100%; padding: 10px;
            }}
            .footer {{ text-align: center; padding: 40px 0 20px; margin-top: 60px; border-top: 1px solid rgba(0, 255, 204, 0.2); color: #88ddff; opacity: 0.7; }}
            .footer .neon-text {{ font-family: 'Orbitron', monospace; color: #00ffcc; font-size: 1rem; }}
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
                    🎯 <span>{n}</span> eventi disponibili
                </div>
            </div>
            <div class="events-grid">
                {cards}
            </div>
            <footer class="footer">
                <p class="neon-text">KIRA GSI SPORT • Eventi in Diretta • 2026 • Developed by KIRA GSI GROUP</p>
            </footer>
        </div>
    </body>
    </html>
    '''

# ---------- MAIN ----------
def main():
    print(f"→ Chiamata API: {API_URL} {PARAMS}")
    events = fetch_events(PARAMS)
    print(f"→ Ricevuti {len(events)} eventi")

    # (opzionale) ordina per data crescente
    events.sort(key=lambda e: (parse_dt(e.get("starts_at") or e.get("start_time")
                                       or e.get("date") or e.get("datetime"))
                               or datetime.max.replace(tzinfo=timezone.utc)))

    html_out = render_page(events)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(html_out)
    print(f"✓ File generato: {OUTPUT_FILE} ({len(html_out)} byte)")

if __name__ == "__main__":
    main()