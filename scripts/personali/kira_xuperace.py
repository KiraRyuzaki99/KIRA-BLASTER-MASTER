#!/usr/bin/env python3
"""
Genera:
  - index.html   (pagina KIRA GATE ACCESS con Eventos + Eventos 2)
  - playlist.m3u (playlist per VLC / Wiseplay / Kodi / TiviMate)

Sorgente: https://xuperlist-acex-search-play.vercel.app/api/events?source=1|2
"""

import json
import html
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

BASE_URL = "https://xuperlist-acex-search-play.vercel.app/api/events?source={}"
SITE = "https://xuperlist-acex-search-play.vercel.app"
OUTPUT_HTML = "kira_xuperace.html"
OUTPUT_M3U = "kira_xuperace.m3u"


# ---------- FETCH ----------
def fetch_events(source: int) -> list[dict]:
    url = BASE_URL.format(source)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("events", [])


# ---------- UTILS ----------
def dedup(events: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for e in events:
        key = (e.get("title", "").strip(), e.get("acestreamId", "").strip())
        if key in seen:
            continue
        seen.add(key)
        out.append(e)
    return out


def sort_events(events: list[dict]) -> list[dict]:
    def key(e):
        date = e.get("date", "") or ""
        parts = date.split("/")
        date_key = f"{parts[2]}{parts[1]}{parts[0]}" if len(parts) == 3 else "99999999"
        return (date_key, e.get("time", "") or "")
    return sorted(events, key=key)


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def fix_logo(logo: str) -> str:
    if not logo:
        return ""
    if logo.startswith("/"):
        return SITE + logo
    return logo


# ---------- CARD BUILDER ----------
def build_card(e: dict, source_label: str) -> str:
    title = esc(e.get("title", "Evento"))
    category = esc(e.get("category", "") or "Fútbol")
    time_ = esc(e.get("time", "") or "")
    date_ = esc(e.get("date", "") or "")
    aid = esc(e.get("acestreamId", ""))
    acurl = esc(e.get("acestreamUrl", f"acestream://{aid}"))

    logo = fix_logo(e.get("logo") or "")
    datetime_line = f"🕒 {time_}"
    if date_:
        datetime_line += f" • 📅 {date_}"
    badge = f'<span class="fonte-badge">📡 {esc(source_label)}</span>'
    logo_html = f'<img src="{esc(logo)}" alt="" style="width:24px;height:24px;vertical-align:middle;margin-right:6px;">' if logo else ""

    return f"""
        <div class="event-card">
            <div class="event-info">
                <h3>{logo_html}{title} <span class="status-next">⏳ PROSSIMO</span></h3>
                <p class="competition">🏆 {category}</p>
                <p class="datetime">{datetime_line}</p>
                {badge}
            </div>
            <div class="event-links">
                <a href="{acurl}" target="_blank" class="server-link">▶ APRI ACESTREAM</a>
                <div class="dropdown" style="margin-top:10px;">
                    <select onchange="window.open(this.value, '_blank'); this.selectedIndex=0;">
                        <option value="">📋 Copia / Apri Hash...</option>
                        <option value="{acurl}">{aid}</option>
                    </select>
                </div>
                <button class="copy-hash" data-hash="{aid}" style="margin-top:8px;width:100%;padding:10px;background:rgba(0,255,204,0.15);color:#00ffcc;border:1px solid rgba(0,255,204,0.4);border-radius:8px;font-family:'Orbitron',monospace;cursor:pointer;">📋 COPIA HASH</button>
            </div>
        </div>"""


# ---------- HTML ----------
def build_html(ev1: list[dict], ev2: list[dict]) -> str:
    cards1 = "\n".join(build_card(e, "Eventos") for e in ev1)
    cards2 = "\n".join(build_card(e, "Eventos 2") for e in ev2)
    total = len(ev1) + len(ev2)
    updated = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")

    return f"""<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KIRA GATE ACCESS</title>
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
        .section-title {{
            font-family: 'Orbitron', sans-serif; font-weight: 700; font-size: 1.6rem;
            color: #00ffcc; margin: 40px 0 20px; text-align: center;
            text-shadow: 0 0 15px rgba(0, 255, 204, 0.4);
            border-bottom: 1px solid rgba(0, 255, 204, 0.2); padding-bottom: 10px;
        }}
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
        .status-next {{
            display: inline-block; font-size: 0.7rem; background: rgba(0, 100, 255, 0.3);
            color: #4488ff; padding: 2px 10px; border-radius: 12px; margin-left: 8px;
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
                🎯 <span>{total}</span> eventi disponibili
            </div>
            <p style="color:#88ddff;font-size:0.8rem;opacity:0.7;margin-top:8px;">Aggiornato: {updated}</p>
        </div>

        <h2 class="section-title">📅 EVENTOS — Eventi del giorno ({len(ev1)})</h2>
        <div class="events-grid">
{cards1}
        </div>

        <h2 class="section-title">🔮 EVENTOS 2 — Eventi futuri ({len(ev2)})</h2>
        <div class="events-grid">
{cards2}
        </div>

        <footer class="footer">
            <p class="neon-text">KIRA GSI SPORT • Eventi in Diretta • 2026 • Developed by KIRA GSI GROUP</p>
        </footer>
    </div>

    <script>
        document.querySelectorAll('.copy-hash').forEach(btn => {{
            btn.addEventListener('click', () => {{
                const hash = btn.dataset.hash;
                navigator.clipboard.writeText(hash).then(() => {{
                    const orig = btn.textContent;
                    btn.textContent = '✅ COPIATO!';
                    setTimeout(() => btn.textContent = orig, 1200);
                }}).catch(() => {{
                    const ta = document.createElement('textarea');
                    ta.value = hash;
                    document.body.appendChild(ta);
                    ta.select();
                    document.execCommand('copy');
                    document.body.removeChild(ta);
                    btn.textContent = '✅ COPIATO!';
                    setTimeout(() => btn.textContent = '📋 COPIA HASH', 1200);
                }});
            }});
        }});
    </script>
</body>
</html>"""


# ---------- M3U ----------
def build_m3u(ev1: list[dict], ev2: list[dict]) -> str:
    lines = [
        "#EXTM3U",
        "#PLAYLIST:KIRA GATE ACCESS - Acestream Events",
        f"# Aggiornato: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
    ]

    def add_section(title: str, events: list[dict], group: str):
        lines.append(f"# === {title} ({len(events)} eventi) ===")
        for e in events:
            name = e.get("title", "Evento").strip()
            time_ = e.get("time", "") or ""
            date_ = e.get("date", "") or ""
            cat = e.get("category", "") or group
            aid = e.get("acestreamId", "").strip()
            if not aid:
                continue
            logo = fix_logo(e.get("logo") or "")
            acurl = e.get("acestreamUrl") or f"acestream://{aid}"

            tvg_name = name.replace('"', "'").replace(",", " ")
            display = name
            if time_:
                display = f"[{time_}] {display}"
            if date_:
                display = f"{display} ({date_})"

            logo_attr = f' tvg-logo="{logo}"' if logo else ""
            group_attr = f' group-title="{cat}"'

            lines.append(f'#EXTINF:-1 tvg-name="{tvg_name}"{logo_attr}{group_attr},{display}')
            lines.append(acurl)

    add_section("EVENTOS", ev1, "Eventos")
    add_section("EVENTOS 2", ev2, "Eventos 2")

    return "\n".join(lines) + "\n"


# ---------- MAIN ----------
def main():
    print("Scarico Eventos (source=1)...")
    ev1 = sort_events(dedup(fetch_events(1)))
    print(f"  {len(ev1)} eventi unici")

    print("Scarico Eventos 2 (source=2)...")
    ev2 = sort_events(dedup(fetch_events(2)))
    print(f"  {len(ev2)} eventi unici")

    html_out = build_html(ev1, ev2)
    Path(OUTPUT_HTML).write_text(html_out, encoding="utf-8")
    print(f"Creato: {OUTPUT_HTML}")

    m3u_out = build_m3u(ev1, ev2)
    Path(OUTPUT_M3U).write_text(m3u_out, encoding="utf-8")
    print(f"Creato: {OUTPUT_M3U} ({len(ev1) + len(ev2)} voci)")


if __name__ == "__main__":
    main()