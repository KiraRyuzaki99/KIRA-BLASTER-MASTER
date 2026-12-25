import requests
import html
import re
import time
from urllib.parse import urljoin
from datetime import datetime

# ============================================================
#  CONFIGURAZIONE
# ============================================================
BASE_URL = "https://golxu.st"
AGENDA_URL = f"{BASE_URL}/agenda.json"
PROXY_URL = f"{BASE_URL}/proxy.json.php"
OUTPUT_FILE = "kira_golxu.html"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://golxu.st/agendalogos.php",
    "Origin": BASE_URL,
}


# ============================================================
#  FETCH JSON
# ============================================================
def fetch_json(url, retries=3, timeout=15):
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print(f"[!] Errore {url} (tentativo {attempt+1}/{retries}): {e}")
            time.sleep(2)
    return None


# ============================================================
#  NORMALIZZAZIONE EVENTI
# ============================================================
def normalize_proxy_events(sports_data):
    events = []
    if not sports_data:
        return events
    for sport in sports_data.get("sports", []):
        sport_name = sport.get("name", "")
        for league in sport.get("leagues", []):
            league_name = league.get("name", "")
            for ev in league.get("events", []):
                servers = []
                for srv in ev.get("servers", []):
                    if srv.get("active") is False:
                        continue
                    uri = srv.get("uri", "")
                    if uri:
                        servers.append({
                            "name": srv.get("name") or "Server",
                            "url": urljoin(BASE_URL + "/", uri),
                        })
                events.append({
                    "title": ev.get("title") or f"{ev.get('homeTeam','')} vs {ev.get('awayTeam','')}",
                    "competition": league_name or ev.get("league", ""),
                    "time": ev.get("time", ""),
                    "timezone": ev.get("timeZone", ""),
                    "sport": sport_name,
                    "servers": servers,
                })
    return events


def normalize_agenda_events(agenda_data):
    events = []
    if not agenda_data:
        return events
    for ev in agenda_data.get("eventos", []):
        servers = []
        for op in ev.get("opciones", []):
            url = op.get("url", "")
            if url:
                servers.append({
                    "name": op.get("nombre") or "Server",
                    "url": urljoin(BASE_URL + "/", url),
                })
        home = ev.get("homeTeam", "")
        away = ev.get("awayTeam", "")
        title = f"{home} vs {away}" if home or away else ev.get("id", "Evento")
        events.append({
            "title": title,
            "competition": ev.get("competicion") or ev.get("categoria", ""),
            "time": ev.get("hora", ""),
            "timezone": "",
            "sport": ev.get("categoria", ""),
            "servers": servers,
            "estado": ev.get("estado", ""),
        })
    return events


# ============================================================
#  UTILITY HTML
# ============================================================
def esc(s):
    return html.escape(str(s or ""))


def infer_status(ev):
    st = (ev.get("estado") or "").lower()
    if st in ("on", "live", "in_play"):
        return "live"
    if st in ("finished", "finalizado", "ended"):
        return "finished"
    return "next"


def status_badge(status):
    if status == "live":
        return '<span class="status-live">🔴 LIVE</span>'
    if status == "finished":
        return '<span class="status-finished">✔ FINITO</span>'
    return '<span class="status-next">⏳ PROSSIMO</span>'


def parse_datetime_display(time_str, tz=""):
    if not time_str:
        return "🕒 --:-- • 📅 --"
    iso = time_str.replace(" ", "T")
    try:
        dt = datetime.fromisoformat(iso)
        giorno = dt.strftime("%A, %d %B %Y")
        ora = dt.strftime("%H:%M")
        return f"🕒 {ora} • 📅 {giorno}"
    except Exception:
        return f"🕒 {time_str} • 📅 {tz}".strip()


def extract_source_from_url(url):
    try:
        return re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
    except Exception:
        return "server"


# ============================================================
#  RENDER CARD
# ============================================================
def render_card(ev):
    title = esc(ev["title"])
    comp = esc(ev["competition"])
    dt_display = esc(parse_datetime_display(ev["time"], ev.get("timezone", "")))
    badge = status_badge(infer_status(ev))
    servers = ev.get("servers", [])

    if not servers:
        links_html = '<div class="no-link">Nessun link disponibile</div>'
    elif len(servers) == 1:
        url = servers[0]["url"]
        source = esc(extract_source_from_url(url))
        links_html = f'''
            <div class="event-info">
                <span class="fonte-badge">📡 {source}</span>
            </div>
            <a href="{esc(url)}" target="_blank" class="server-link">▶ GUARDA IN DIRETTA</a>'''
    else:
        source = esc(extract_source_from_url(servers[0]["url"]))
        options = "\n".join(
            f'                    <option value="{esc(s["url"])}">{esc(s["name"])} — {esc(extract_source_from_url(s["url"]))}</option>'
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
                <p class="datetime">{dt_display}</p>
            </div>
            <div class="event-links">{links_html}
            </div>
        </div>
        '''


# ============================================================
#  TEMPLATE HTML INCORPORATO
# ============================================================
def build_html(events):
    cards_html = "\n".join(render_card(ev) for ev in events)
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
                    🎯 <span>{counter}</span> eventi disponibili
                </div>
            </div>
            <div class="events-grid">
{cards_html}
            </div>
            <footer class="footer">
                <p class="neon-text">KIRA GSI SPORT • Eventi in Diretta • 2026 • Developed by KIRA GSI GROUP</p>
            </footer>
        </div>
    </body>
    </html>'''

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(html_page)

    print(f"[+] Pagina generata: {OUTPUT_FILE} ({counter} eventi)")


# ============================================================
#  MAIN
# ============================================================
def main():
    print("[*] Scarico agenda.json ...")
    agenda_data = fetch_json(AGENDA_URL)
    agenda_events = normalize_agenda_events(agenda_data)

    print("[*] Scarico proxy.json.php ...")
    proxy_data = fetch_json(PROXY_URL)
    proxy_events = normalize_proxy_events(proxy_data)

    all_events = agenda_events + proxy_events
    print(f"[i] Eventi totali raccolti: {len(all_events)}")

    build_html(all_events)


if __name__ == "__main__":
    main()