import requests
import html
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# ============================================================
#  CONFIGURAZIONE
# ============================================================
EVENTS_URLS = [
    "https://rockyvideo.st/api/events.php?limit=1000",
    "https://rockyvideo.st/api/events.php",
]

OUTPUT_FILE = "kira_rocky.html"
TARGET_TZ = "Europe/Rome"   # fuso del sito; cambia se vuoi altro

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://rockyvideo.st/",
    "Cache-Control": "max-age=0",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

try:
    TZ = ZoneInfo(TARGET_TZ)
except Exception:
    TZ = timezone.utc


# ============================================================
#  FETCH CON FALLBACK
# ============================================================
def fetch_json(url, timeout=20):
    try:
        r = SESSION.get(url, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"[!] Errore fetch {url}: {e}")
        return None


def fetch_events_data():
    """Prova gli URL in ordine e restituisce il primo con eventi validi."""
    for url in EVENTS_URLS:
        print(f"[*] Provo {url} ...")
        data = fetch_json(url)
        if not isinstance(data, dict):
            continue
        items = data.get("events") or []
        if items:
            print(f"[+] {url} -> {len(items)} eventi")
            return data
        else:
            print(f"[-] {url} -> nessun evento")
    return None


# ============================================================
#  UTILITY
# ============================================================
def esc(s):
    return html.escape(str(s or ""))


def source_domain(url):
    try:
        return re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
    except Exception:
        return "server"


def format_event_datetime(ev):
    """Converte start_timestamp / start_utc in orario locale TARGET_TZ."""
    ts = ev.get("start_timestamp")
    utc_str = ev.get("start_utc")

    dt = None
    if ts is not None:
        try:
            ts = float(ts)
            if ts > 1e12:
                ts /= 1000.0
            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        except Exception:
            dt = None

    if dt is None and utc_str:
        try:
            dt = datetime.fromisoformat(str(utc_str).replace("Z", "+00:00"))
        except Exception:
            dt = None

    if dt is None:
        return "🕒 --:-- • 📅 --"

    dt_local = dt.astimezone(TZ)
    return f"🕒 {dt_local.strftime('%H:%M')} • 📅 {dt_local.strftime('%A, %d %B %Y')}"


def infer_status(ev):
    if ev.get("always_live"):
        return "live"
    now = datetime.now(timezone.utc)
    try:
        start = ev.get("start_utc")
        end = ev.get("end_utc")
        if start:
            start_dt = datetime.fromisoformat(str(start).replace("Z", "+00:00"))
            if start_dt > now:
                return "next"
        if end:
            end_dt = datetime.fromisoformat(str(end).replace("Z", "+00:00"))
            if end_dt < now:
                return "finished"
    except Exception:
        pass
    return "next"


def status_badge(status):
    if status == "live":
        return '<span class="status-live">🔴 LIVE</span>'
    if status == "finished":
        return '<span class="status-finished">✔ FINITO</span>'
    return '<span class="status-next">⏳ PROSSIMO</span>'


# ============================================================
#  NORMALIZZAZIONE
# ============================================================
def normalize_events(data):
    events = []
    if not isinstance(data, dict):
        return events

    for ev in data.get("events") or []:
        if not isinstance(ev, dict):
            continue

        servers = []
        for s in ev.get("sources") or []:
            if not isinstance(s, dict):
                continue
            url = s.get("embed_url") or s.get("embed") or s.get("url")
            if url:
                servers.append({
                    "name": s.get("source") or "Server",
                    "url": url,
                })

        if not servers:
            for k in ("embed_url", "url", "event_url"):
                val = ev.get(k)
                if val:
                    servers.append({"name": "RockyVideo", "url": val})
                    break

        events.append({
            "id": ev.get("id"),
            "title": ev.get("title") or "Evento",
            "competition": ev.get("league") or ev.get("sport", ""),
            "sport": ev.get("sport", ""),
            "time_str": format_event_datetime(ev),
            "status": infer_status(ev),
            "servers": servers,
        })
    return events


# ============================================================
#  RENDER CARD
# ============================================================
def render_card(ev):
    title = esc(ev["title"])
    comp = esc(ev["competition"])
    dt = esc(ev["time_str"])
    badge = status_badge(ev["status"])
    servers = [s for s in ev.get("servers", []) if s.get("url")]

    if not servers:
        links_html = '<div class="no-link">Nessun link disponibile</div>'
    elif len(servers) == 1:
        url = servers[0]["url"]
        source = esc(source_domain(url))
        links_html = f'''
            <div class="event-info">
                <span class="fonte-badge">📡 {source}</span>
            </div>
            <a href="{esc(url)}" target="_blank" class="server-link">▶ GUARDA IN DIRETTA</a>'''
    else:
        source = esc(source_domain(servers[0]["url"]))
        options = "\n".join(
            f'                    <option value="{esc(s["url"])}">{esc(s["name"])} — {esc(source_domain(s["url"]))}</option>'
            for s in servers
        )
        links_html = f'''
            <div class="event-info">
                <span class="fonte-badge">📡 {source}</span>
            </div>
            <div class="dropdown">
                <select onchange="window.open(this.value, '_blank'); this.selectedIndex=0;">
                    <option value="">📡 Scegli il server...</option>
{options}
                </select>
            </div>'''

    return f'''
        <div class="event-card">
            <div class="event-info">
                <h3>{title} {badge}</h3>
                <p class="competition">🏆 {comp}</p>
                <p class="datetime">{dt}</p>
            </div>
            <div class="event-links">{links_html}
            </div>
        </div>'''


# ============================================================
#  BUILD HTML
# ============================================================
def build_html(events):
    cards = "\n".join(render_card(ev) for ev in events)
    counter = len(events)

    html_page = f'''<!DOCTYPE html>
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
                    🎯 <span>{counter}</span> eventi disponibili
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
    </html>'''

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(html_page)
    print(f"[+] Generato {OUTPUT_FILE} ({counter} eventi)")


# ============================================================
#  MAIN
# ============================================================
if __name__ == "__main__":
    data = fetch_events_data()
    events = normalize_events(data)
    print(f"[i] Eventi normalizzati: {len(events)}")

    for ev in events[:10]:
        print(f"   - {ev['title']} | {ev['competition']} | {ev['time_str']} | server: {len(ev['servers'])}")

    build_html(events)