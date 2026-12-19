#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCRAPER SPORTSGURU - Eventi del giorno corrente (fuso Europe/Rome)
Usa direttamente sportsguru.st/api/schedule (fonte originale).
Compatibile con Pydroid3 (nessuna dipendenza da tzdata/zoneinfo).
"""

import requests
import json
from datetime import datetime, timedelta, timezone
import os
import re
from collections import defaultdict
from html import escape

# ============================================================
#  FUSO ORARIO EUROPE/ROME (senza tzdata)
# ============================================================

def _last_sunday(year, month):
    if month == 12:
        last = datetime(year, 12, 31)
    else:
        last = datetime(year, month + 1, 1) - timedelta(days=1)
    offset = (last.weekday() - 6) % 7
    return last - timedelta(days=offset)

def rome_offset_hours(dt_utc_naive):
    year = dt_utc_naive.year
    dst_start = _last_sunday(year, 3).replace(hour=1, minute=0, second=0)
    dst_end   = _last_sunday(year, 10).replace(hour=1, minute=0, second=0)
    if dst_start <= dt_utc_naive < dst_end:
        return 2
    return 1

def utc_to_rome(iso_str):
    try:
        s = iso_str.replace('Z', '+00:00')
        dt_utc = datetime.fromisoformat(s)
        if dt_utc.tzinfo is not None:
            dt_utc = dt_utc.astimezone(timezone.utc).replace(tzinfo=None)
        return dt_utc + timedelta(hours=rome_offset_hours(dt_utc))
    except Exception:
        return None

def now_rome():
    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    return now_utc + timedelta(hours=rome_offset_hours(now_utc))

# ============================================================
#  CONFIGURAZIONE
# ============================================================

API_URL = "https://sportsguru.st/api/schedule"
OUTPUT_HTML = "kira_sportsguru.html"
OUTPUT_M3U = "SportsGuru_playlist.m3u"

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0',
    'Accept': 'application/json, text/javascript, */*; q=0.01',
    'Referer': 'https://sportsguru.st/',
    'Accept-Language': 'it-IT,it;q=0.9,en;q=0.8',
}

# ============================================================
#  UTILITY
# ============================================================

def format_league(league):
    if not league:
        return "Sconosciuta"
    return league.strip()

def format_sport(category):
    mapping = {
        'nba': '🏀 NBA',
        'nhl': '🏒 NHL',
        'cfb': '🏈 College Football',
        'mls': '⚽ MLS',
        'italian-serie-a': '⚽ Serie A',
        'bundesliga': '⚽ Bundesliga',
        'bund 2': '⚽ 2. Bundesliga',
        'turkish league': '⚽ Süper Lig',
        'saudi pro league': '⚽ Saudi Pro League',
        'championships': '⚽ EFL Championship',
        'english league one': '⚽ EFL League One',
    }
    return mapping.get((category or '').lower(), f'🏆 {(category or "Sport").title()}')

# ============================================================
#  FETCH
# ============================================================

def fetch_matches():
    """Recupera i match dall'API SportsGuru (struttura a gruppi)."""
    try:
        print(f"📡 Chiamata API: {API_URL}")
        response = requests.get(API_URL, headers=HEADERS, timeout=15)

        if response.status_code != 200:
            print(f"❌ Errore HTTP: {response.status_code}")
            return []

        data = response.json()

        # L'API restituisce {"groups": [ {..., "events": [...]}, ... ]}
        groups = data.get('groups', [])
        matches = []
        for group in groups:
            if not isinstance(group, dict):
                continue
            events = group.get('events', [])
            if isinstance(events, list):
                # Aggiungo il league group-level come fallback
                for ev in events:
                    if isinstance(ev, dict):
                        if not ev.get('league'):
                            ev['league'] = group.get('league', '')
                        if not ev.get('leagueIcon'):
                            ev['leagueIcon'] = group.get('leagueIcon', '')
                        if not ev.get('category'):
                            ev['category'] = group.get('category', '')
                        matches.append(ev)

        print(f"   ✅ Trovati {len(matches)} match totali (in {len(groups)} gruppi)")
        return matches

    except Exception as e:
        print(f"❌ Errore durante il fetch: {e}")
        return []

# ============================================================
#  PARSING
# ============================================================

def parse_matches(matches, days_ahead=1):
    events_by_day = defaultdict(list)

    now_r = now_rome()
    today_r = now_r.date()
    allowed_dates = {today_r + timedelta(days=i) for i in range(days_ahead + 1)}

    print(f"📅 Filtro: eventi dal {today_r.strftime('%d/%m/%Y')} "
          f"al {(today_r + timedelta(days=days_ahead)).strftime('%d/%m/%Y')} (ora Europe/Rome)")

    for match in matches:
        if not isinstance(match, dict):
            continue

        # --- Nomi e metadati (nuovi campi) ---
        title_raw = match.get('title', '')
        league    = format_league(match.get('league', 'Sconosciuta'))
        team1     = match.get('home', '')
        team2     = match.get('away', '')
        category  = match.get('category', '')
        status    = match.get('status', 'scheduled')
        league_icon = match.get('leagueIcon', '')
        logo1     = match.get('homeBadge', '')
        logo2     = match.get('awayBadge', '')

        # --- Data/ora: startsAt UTC → Europe/Rome ---
        starts_at = match.get('startsAt', '')
        event_dt_rome = utc_to_rome(starts_at) if starts_at else None

        if event_dt_rome is None:
            # Fallback: prova matchDate + time (vecchio formato)
            match_date = match.get('matchDate', '')
            time_str = match.get('time', '')
            try:
                if match_date and time_str and ':' in time_str:
                    parts = match_date.split('-')
                    h, m = time_str.split(':')[:2]
                    event_dt_rome = datetime(
                        int(parts[0]), int(parts[1]), int(parts[2]),
                        int(h), int(m[:2])
                    )
                else:
                    continue
            except Exception:
                continue

        event_date = event_dt_rome.date()
        if event_date not in allowed_dates:
            continue

        # --- Titolo ---
        if team1 and team2:
            title = f"{team1} VS {team2}"
        else:
            title = title_raw or "Evento"
            if len(title) > 60:
                title = title[:57] + "..."

        # --- Link (nuovo campo: sources[*].url) ---
        all_links = []
        channel_names = []
        sources = match.get('sources', [])
        if isinstance(sources, list):
            for src in sources:
                if not isinstance(src, dict):
                    continue
                url = src.get('url')
                name = src.get('name', 'Stream')
                is_primary = src.get('isPrimary', False)
                if isinstance(url, str) and url.startswith('http'):
                    all_links.append(url)
                    label = f"{name} ★" if is_primary else name
                    channel_names.append(label)

        # Fallback: vecchio campo channels
        if not all_links:
            channels = match.get('channels', [])
            if isinstance(channels, list):
                for ch in channels:
                    if not isinstance(ch, dict):
                        continue
                    link = ch.get('link')
                    name = ch.get('name', 'Stream')
                    if isinstance(link, str) and link.startswith('http'):
                        all_links.append(link)
                        channel_names.append(name)

        all_links = list(dict.fromkeys(all_links))
        if not all_links:
            continue

        day_key = event_date.strftime('%Y-%m-%d')
        day_label = event_date.strftime('%A, %d %B %Y')

        events_by_day[day_key].append({
            'title': title,
            'orario': event_dt_rome.strftime('%H:%M'),
            'datetime': event_dt_rome,
            'competizione': league,
            'sport_label': format_sport(category),
            'category': category,
            'links': all_links,
            'channel_names': channel_names,
            'status': status,
            'fonte': 'SportsGuru',
            'giorno': day_label,
            'logo1': logo1,
            'logo2': logo2,
            'league_icon': league_icon,
        })

    total = sum(len(v) for v in events_by_day.values())
    print(f"   📦 Eventi trovati: {total}")
    for k in sorted(events_by_day.keys()):
        print(f"      📅 {k}: {len(events_by_day[k])} eventi")

    return events_by_day

# ============================================================
#  HTML
# ============================================================

def generate_html(events_by_day):
    if not events_by_day:
        return """<!DOCTYPE html><html lang="it"><head><meta charset="UTF-8">
<title>Kira SportsGuru</title></head><body>
<h1>Nessun evento trovato</h1></body></html>"""

    now_r = now_rome()
    today_key = now_r.strftime('%Y-%m-%d')
    total_events = sum(len(e) for e in events_by_day.values())

    day_sections = []

    for day_key in sorted(events_by_day.keys()):
        events = events_by_day[day_key]
        day_label = events[0]['giorno'] if events else day_key
        is_today = (day_key == today_key)

        events.sort(key=lambda x: x['datetime'])

        badge = ('<span style="background:#ff00cc;padding:2px 10px;border-radius:12px;'
                 'font-size:0.7rem;margin-left:10px;">OGGI</span>') if is_today else ''

        cards = []
        for ev in events:
            links = ev['links']
            names = ev.get('channel_names', [])

            status = ev.get('status', 'scheduled')
            if status == 'live':
                status_badge = '<span class="status-live">🔴 LIVE</span>'
            elif status == 'finished':
                status_badge = '<span class="status-finished">✅ FINITO</span>'
            else:
                status_badge = '<span class="status-next">⏳ IN PROGRAMMA</span>'

            if len(links) > 1:
                options = []
                for i, l in enumerate(links[:10]):
                    label = names[i] if i < len(names) else l.split('/')[-1][:30]
                    options.append(f'<option value="{escape(l)}">{escape(label)}</option>')
                links_html = f'''
                <div class="dropdown">
                    <select onchange="if(this.value){{window.open(this.value,'_blank');this.selectedIndex=0;}}">
                        <option value="">📡 Scegli canale...</option>
                        {''.join(options)}
                    </select>
                </div>'''
            else:
                l = links[0]
                label = names[0] if names else (l.split('/')[-1][:30] or '▶ GUARDA')
                links_html = f'<a href="{escape(l)}" target="_blank" class="server-link">{escape(label)}</a>'

            logos_html = ''
            if ev.get('logo1') or ev.get('logo2'):
                logos_html = f'''
                <div class="team-logos">
                    <img src="{escape(ev.get('logo1',''))}" onerror="this.style.display='none'">
                    <span class="vs">VS</span>
                    <img src="{escape(ev.get('logo2',''))}" onerror="this.style.display='none'">
                </div>'''

            cards.append(f'''
            <div class="event-card">
                {logos_html}
                <div class="event-info">
                    <h3>{escape(ev['title'])} {status_badge}</h3>
                    <p class="competition">{escape(ev['sport_label'])} • {escape(ev['competizione'])}</p>
                    <p class="datetime">🕒 {escape(ev['orario'])} • 📅 {escape(ev['giorno'])}</p>
                    <span class="fonte-badge">📡 {escape(ev['fonte'])}</span>
                </div>
                <div class="event-links">{links_html}</div>
            </div>''')

        day_sections.append(f'''
        <div class="day-section">
            <div class="day-header" onclick="toggleDay(this)">
                📅 {escape(day_label)} {badge}
                <span class="day-arrow">▼</span>
                <span class="day-count">({len(events)} eventi)</span>
            </div>
            <div class="day-content">
                <div class="events-grid">{''.join(cards)}</div>
            </div>
        </div>''')

    html = f'''<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KIRA GATE ACCESS</title>
    <link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Audiowide&family=Grotesk:wght@400;700&display=swap" rel="stylesheet">
    <style>
        * {{ margin:0; padding:0; box-sizing:border-box; }}
        body {{ font-family:'Grotesk',sans-serif; background:#0a0a0a; color:#00ffcc;
                min-height:100vh; overflow-x:hidden; }}
        .matrix-bg {{ position:fixed; top:0; left:0; width:100%; height:100%;
                     z-index:-1; background:#0a0a0a; overflow:hidden; }}
        .matrix-bg::before {{ content:''; position:absolute; top:0; left:0; width:100%; height:100%;
            background: repeating-linear-gradient(0deg, transparent, transparent 2px,
                rgba(0,255,204,0.03) 2px, rgba(0,255,204,0.03) 4px);
            animation: matrixScroll 15s linear infinite; }}
        @keyframes matrixScroll {{ 0%{{transform:translateY(0);}} 100%{{transform:translateY(100%);}} }}
        .container {{ max-width:1200px; margin:0 auto; padding:20px; position:relative; z-index:1; }}
        .header {{ text-align:center; padding:30px 0 40px;
                  border-bottom:2px solid rgba(0,255,204,0.3); margin-bottom:40px; }}
        .header h1 {{ font-family:'Orbitron',sans-serif; font-weight:900; font-size:3.5rem;
            text-shadow:0 0 20px rgba(0,255,204,0.5);
            background:linear-gradient(135deg,#00ffcc,#00ccff);
            -webkit-background-clip:text; -webkit-text-fill-color:transparent; letter-spacing:4px; }}
        .header .subtitle {{ font-family:'Audiowide',cursive; color:#88ffdd; font-size:1.2rem; margin-top:10px; }}
        .event-counter {{ text-align:center; font-family:'Orbitron',monospace; font-size:1.2rem;
            color:#00ffcc; background:rgba(0,255,204,0.08);
            border:1px solid rgba(0,255,204,0.2); padding:12px 20px; border-radius:30px;
            display:inline-block; margin:0 auto 30px; }}
        .event-counter span {{ font-weight:900; font-size:1.5rem; }}
        .day-section {{ background:rgba(0,30,30,0.5); border:1px solid rgba(0,255,204,0.15);
            border-radius:15px; margin-bottom:20px; overflow:hidden; transition:all 0.3s ease; }}
        .day-section:hover {{ border-color:rgba(0,255,204,0.4); }}
        .day-header {{ font-family:'Orbitron',sans-serif; font-weight:700; font-size:1.2rem;
            padding:15px 20px; background:rgba(0,255,204,0.05); cursor:pointer;
            display:flex; justify-content:space-between; align-items:center; color:#00ffcc;
            transition:all 0.3s ease; user-select:none; }}
        .day-header:hover {{ background:rgba(0,255,204,0.1); }}
        .day-header.active {{ background:rgba(0,255,204,0.15);
            border-bottom:1px solid rgba(0,255,204,0.2); }}
        .day-arrow {{ transition:transform 0.3s ease; font-size:0.8rem; margin-left:auto; }}
        .day-header.active .day-arrow {{ transform:rotate(180deg); }}
        .day-count {{ font-size:0.8rem; color:#88ddff; opacity:0.7; font-weight:400; margin-left:10px; }}
        .day-content {{ max-height:0; overflow:hidden; transition:max-height 0.5s ease-out; padding:0 20px; }}
        .day-content.open {{ max-height:20000px; padding:20px; }}
        .events-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(350px,1fr)); gap:20px; }}
        .event-card {{ background:rgba(0,30,30,0.7); backdrop-filter:blur(10px);
            border:1px solid rgba(0,255,204,0.2); border-radius:15px; padding:20px;
            transition:all 0.3s ease; display:flex; flex-direction:column; }}
        .event-card:hover {{ transform:translateY(-5px); border-color:rgba(0,255,204,0.6);
            box-shadow:0 0 40px rgba(0,255,204,0.15); }}
        .team-logos {{ display:flex; align-items:center; justify-content:center; gap:15px;
            padding:10px 0; border-bottom:1px solid rgba(0,255,204,0.1); margin-bottom:12px; }}
        .team-logos img {{ width:48px; height:48px; object-fit:contain; }}
        .team-logos .vs {{ font-family:'Orbitron',monospace; font-weight:900; color:#ff00cc;
            font-size:0.9rem; }}
        .event-info h3 {{ font-family:'Orbitron',sans-serif; font-weight:700; font-size:1.05rem;
            color:#00ffcc; margin-bottom:8px; display:flex; align-items:center;
            flex-wrap:wrap; gap:8px; }}
        .event-info .competition {{ font-family:'Audiowide',cursive; color:#88ddff; font-size:0.8rem;
            background:rgba(0,255,204,0.1); padding:3px 12px; border-radius:20px;
            display:inline-block; margin-bottom:8px; }}
        .event-info .datetime {{ color:#88ddff; font-size:0.85rem; opacity:0.8; }}
        .fonte-badge {{ display:inline-block; font-size:0.7rem;
            background:rgba(0,255,204,0.15); color:#88ffdd;
            padding:2px 12px; border-radius:12px; margin-top:5px;
            border:1px solid rgba(0,255,204,0.2); }}
        .status-next {{ display:inline-block; font-size:0.65rem;
            background:rgba(0,100,255,0.3); color:#4488ff; padding:2px 10px; border-radius:12px; }}
        .status-live {{ display:inline-block; font-size:0.65rem;
            background:rgba(255,0,0,0.3); color:#ff4444; padding:2px 10px; border-radius:12px;
            animation:pulse 1.5s ease-in-out infinite; }}
        .status-finished {{ display:inline-block; font-size:0.65rem;
            background:rgba(0,255,100,0.2); color:#00ff88; padding:2px 10px; border-radius:12px; }}
        @keyframes pulse {{ 0%,100%{{opacity:1;}} 50%{{opacity:0.5;}} }}
        .event-links {{ margin-top:12px; padding-top:12px; border-top:1px solid rgba(0,255,204,0.15); }}
        .server-link {{ display:inline-block; font-family:'Orbitron',monospace; font-weight:700;
            color:#0a0a0a; background:#00ffcc; padding:10px 20px; border-radius:8px;
            text-decoration:none; text-align:center; width:100%;
            transition:all 0.3s ease; font-size:0.8rem; }}
        .server-link:hover {{ background:#00ddbb; box-shadow:0 0 40px rgba(0,255,204,0.5); }}
        .dropdown select {{ width:100%; padding:10px 15px; background:rgba(0,20,20,0.9);
            color:#00ffcc; border:1px solid rgba(0,255,204,0.4); border-radius:10px;
            font-family:'Orbitron',monospace; font-size:0.75rem; cursor:pointer; outline:none; }}
        .dropdown select option {{ background:#0a1a1a; color:#88ffdd; padding:8px; }}
        .footer {{ text-align:center; padding:40px 0 20px; margin-top:40px;
            border-top:1px solid rgba(0,255,204,0.2); color:#88ddff; opacity:0.7; }}
        .footer .neon-text {{ font-family:'Orbitron',monospace; color:#00ffcc; font-size:1rem; }}
        @media (max-width:768px) {{
            .header h1 {{ font-size:2rem; }}
            .events-grid {{ grid-template-columns:1fr; }}
            .container {{ padding:15px; }}
        }}
    </style>
</head>
<body>
    <div class="matrix-bg"></div>
    <div class="container">
        <header class="header">
            <h1>KIRA GATE ACCESS</h1>
            <p class="subtitle">Eventi in Diretta</p>
        </header>
        <div style="text-align:center;">
            <div class="event-counter">🎯 <span>{total_events}</span> eventi disponibili</div>
        </div>
        <div id="days-container">{''.join(day_sections)}</div>
        <footer class="footer">
            <p class="neon-text">KIRA GSI SPORT • Eventi in Diretta {now_r.year} • Developed by KIRA GSI GROUP</p>
        </footer>
    </div>
    <script>
        function toggleDay(h) {{
            h.classList.toggle('active');
            h.nextElementSibling.classList.toggle('open');
        }}
        document.addEventListener('DOMContentLoaded', function() {{
            const headers = document.querySelectorAll('.day-header');
            for (let h of headers) {{
                if (h.textContent.includes('OGGI')) {{ toggleDay(h); break; }}
            }}
        }});
    </script>
</body>
</html>'''
    return html

# ============================================================
#  M3U
# ============================================================

def generate_m3u(events_by_day):
    if not events_by_day:
        return "#EXTM3U\n"

    lines = ["#EXTM3U"]
    lines.append('#EXTINF:-1 tvg-logo="",KIRA SPORTSGURU - Playlist')
    lines.append("")

    for day_key in sorted(events_by_day.keys()):
        events = sorted(events_by_day[day_key], key=lambda x: x['datetime'])
        day_label = events[0]['giorno'] if events else day_key
        lines.append(f"# Playlist: {day_label}")
        lines.append("")

        for ev in events:
            if not ev['links']:
                continue
            title = f"{ev['orario']} - {ev['title']}"
            category = ev.get('competizione', 'Sport')
            sport_lbl = ev.get('sport_label', '')
            names = ev.get('channel_names', [])
            for i, url in enumerate(ev['links'][:5]):
                ch_name = names[i] if i < len(names) else (url.split('/')[-1] or 'Stream')
                ch_name = re.sub(r'\.(m3u8|m3u|php|html|xml)$', '', ch_name)[:20] or 'Canale'
                lines.append(
                    f'#EXTINF:-1 group-title="{day_label} - {sport_lbl} - {category}",'
                    f'{title} - {ch_name}'
                )
                lines.append(url)
                lines.append("")

    return '\n'.join(lines)

# ============================================================
#  MAIN
# ============================================================

def main():
    print("="*55)
    print("📡 SPORTSGURU SCRAPER - Eventi di oggi (Europe/Rome)")
    print("="*55)

    matches = fetch_matches()
    if not matches:
        print("⚠️ Nessun match trovato")
        with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
            f.write("<h1>Nessun evento trovato</h1>")
        with open(OUTPUT_M3U, "w", encoding="utf-8") as f:
            f.write("#EXTM3U\n")
        return

    events_by_day = parse_matches(matches, days_ahead=1)
    total = sum(len(e) for e in events_by_day.values())

    if total == 0:
        print("⚠️ Nessun evento trovato nella finestra selezionata")
        with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
            f.write("<h1>Nessun evento disponibile</h1>")
        with open(OUTPUT_M3U, "w", encoding="utf-8") as f:
            f.write("#EXTM3U\n")
        return

    print("\n📄 Generazione HTML...")
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(generate_html(events_by_day))
    print(f"   ✅ HTML generato: {OUTPUT_HTML}")

    print("\n📄 Generazione M3U...")
    with open(OUTPUT_M3U, "w", encoding="utf-8") as f:
        f.write(generate_m3u(events_by_day))
    print(f"   ✅ M3U generato: {OUTPUT_M3U}")

    print("\n✅ OPERAZIONE COMPLETATA!")

if __name__ == "__main__":
    main()