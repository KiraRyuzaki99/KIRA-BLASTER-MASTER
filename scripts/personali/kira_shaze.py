#!/usr/bin/env python3
"""
SportsHaze → kira_ultra.html + playlist.m3u
Pensato per GitHub Actions con cron ogni 2 ore.

- Applica offset +6h agli orari
- Auto-detect pagine pronte (salta se player non ancora iniettato)
- Persiste events_state.json per mantenere i server già trovati tra un run e l'altro
- Genera HTML cyber/neon + playlist M3U + JSON debug
"""

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from datetime import datetime, timedelta, timezone
import json
import time
import re
import os


# ─────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────

BASE = "https://sportshaze.link/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

TIME_OFFSET_HOURS = 6

CATEGORIES = [
    "ALL", "SOCCER", "BASKETBALL", "NFL", "HOCKEY",
    "MMA", "BOXING", "F1", "BASEBALL", "WNBA",
]

OUTPUT_HTML = "kira_shaze.html"
OUTPUT_M3U = "kira_shaze.m3u"
OUTPUT_JSON = "events.json"
STATE_FILE = "events_state.json"

SLEEP_BETWEEN = 0.8


# ─────────────────────────────────────────────────────────────
# UTILITÀ
# ─────────────────────────────────────────────────────────────

def now_utc():
    return datetime.now(timezone.utc)


def adjust_time(time_str: str, offset_hours: int = TIME_OFFSET_HOURS):
    if not time_str:
        return time_str, False
    m = re.match(r"^(\d{1,2}):(\d{2})$", time_str.strip())
    if not m:
        return time_str, False
    total = int(m.group(1)) * 60 + int(m.group(2)) + offset_hours * 60
    next_day = total >= 24 * 60
    total %= 24 * 60
    return f"{total // 60:02d}:{total % 60:02d}", next_day


def minutes_until(time_str: str):
    if not time_str:
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})$", time_str.strip())
    if not m:
        return None
    now = now_utc()
    target = now.replace(hour=int(m.group(1)), minute=int(m.group(2)),
                         second=0, microsecond=0)
    if target < now:
        target += timedelta(days=1)
    return int((target - now).total_seconds() // 60)


# ─────────────────────────────────────────────────────────────
# FETCH + PARSE
# ─────────────────────────────────────────────────────────────

def fetch(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=25)
    r.raise_for_status()
    return r.text


def parse_events(html: str):
    soup = BeautifulSoup(html, "html.parser")
    events = []

    for row in soup.select("a.ss-match-row"):
        href = row.get("href")
        if not href:
            continue

        teams = [t.get_text(strip=True)
                 for t in row.select("div.ss-team-line span.ss-team-name")]
        logos = [img.get("src")
                 for img in row.select("div.ss-team-line img.ss-team-logo")]

        time_el = row.select_one("span.ss-time-txt")
        raw_time = time_el.get_text(strip=True) if time_el else ""
        time_txt, next_day = adjust_time(raw_time)

        league = None
        parent = row.find_parent("div", class_="ss-league-group")
        if parent:
            h3 = parent.select_one("h3.ss-group-league-name")
            if h3:
                league = h3.get_text(strip=True)

        events.append({
            "home": teams[0] if len(teams) > 0 else "?",
            "away": teams[1] if len(teams) > 1 else "?",
            "home_logo": logos[0] if len(logos) > 0 else "",
            "away_logo": logos[1] if len(logos) > 1 else "",
            "time": time_txt,
            "next_day": next_day,
            "status": row.get("data-status", "NEXT"),
            "league": league or "Unknown",
            "page_url": urljoin(BASE, href),
        })

    return events


def parse_event_page(url: str):
    try:
        html = fetch(url)
    except Exception as e:
        print(f"      [warn] {url}: {e}")
        return [], False

    soup = BeautifulSoup(html, "html.parser")
    servers = []
    seen = set()

    for ifr in soup.select("iframe[src]"):
        src = ifr["src"]
        if src not in seen:
            seen.add(src)
            servers.append({"server": "iframe", "url": src})

    for a in soup.select("a[href]"):
        h = a["href"]
        if not h.startswith("http"):
            continue
        if re.search(r"(streamx|\.php\?|/stream|/live|/embed)", h, re.I):
            if h not in seen:
                seen.add(h)
                servers.append({"server": "link", "url": h})

    for script in soup.find_all("script"):
        txt = script.string or ""
        for m in re.finditer(r'https?://[^\s"\']+\.(m3u8|mp4)', txt):
            u = m.group(0)
            if u not in seen:
                seen.add(u)
                servers.append({"server": "stream", "url": u})

    ready = bool(servers) or bool(
        re.search(r"(streamx|\.m3u8|\.mp4|player-embed|jwplayer)", html, re.I)
    )
    return servers, ready


# ─────────────────────────────────────────────────────────────
# STATO PERSISTENTE
# ─────────────────────────────────────────────────────────────

def load_state():
    if not os.path.exists(STATE_FILE):
        return {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_state(state: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def merge_with_state(events, state):
    for ev in events:
        key = ev["page_url"]
        cached = state.get(key, {})
        ev["servers"] = cached.get("servers", [])
        ev["resolved_at"] = cached.get("resolved_at")
        ev["ready_hint"] = cached.get("ready_hint", False)
    return events


def update_state_from_events(state, events):
    current_urls = {ev["page_url"] for ev in events}
    new_state = {}

    for ev in events:
        key = ev["page_url"]
        servers = ev.get("servers") or []
        prev = state.get(key, {})

        new_state[key] = {
            "home": ev["home"],
            "away": ev["away"],
            "league": ev["league"],
            "time": ev["time"],
            "servers": servers,
            "resolved_at": (
                now_utc().isoformat() if (servers and not prev.get("servers"))
                else prev.get("resolved_at")
            ),
            "ready_hint": prev.get("ready_hint", False) or bool(servers),
        }

    for url, st in state.items():
        if url in current_urls:
            continue
        resolved = st.get("resolved_at")
        if resolved:
            try:
                dt = datetime.fromisoformat(resolved)
                if (now_utc() - dt) < timedelta(hours=6):
                    new_state[url] = st
            except Exception:
                pass

    return new_state


# ─────────────────────────────────────────────────────────────
# TEMPLATE HTML
# ─────────────────────────────────────────────────────────────

HTML_HEAD = """<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>CYBER GATE ACCESS</title>
    <link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Audiowide&family=Grotesk:wght@400;700&display=swap" rel="stylesheet">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Grotesk', sans-serif;
            background: #0a0a0a;
            color: #00ffcc;
            min-height: 100vh;
            overflow-x: hidden;
            position: relative;
        }
        .matrix-bg {
            position: fixed; top: 0; left: 0; width: 100%; height: 100%; z-index: -1; background: #0a0a0a; overflow: hidden;
        }
        .matrix-bg::before {
            content: ''; position: absolute; top: 0; left: 0; width: 100%; height: 100%;
            background: repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(0, 255, 204, 0.03) 2px, rgba(0, 255, 204, 0.03) 4px);
            animation: matrixScroll 15s linear infinite;
        }
        @keyframes matrixScroll { 0% { transform: translateY(0); } 100% { transform: translateY(100%); } }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; position: relative; z-index: 1; }
        .header { text-align: center; padding: 30px 0 40px; border-bottom: 2px solid rgba(0, 255, 204, 0.3); margin-bottom: 40px; }
        .header h1 {
            font-family: 'Orbitron', sans-serif; font-weight: 900; font-size: 3.5rem;
            text-shadow: 0 0 20px rgba(0, 255, 204, 0.5);
            background: linear-gradient(135deg, #00ffcc, #00ccff);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent; letter-spacing: 4px;
        }
        .header .subtitle { font-family: 'Audiowide', cursive; color: #88ffdd; font-size: 1.2rem; margin-top: 10px; }
        .event-counter {
            text-align: center; font-family: 'Orbitron', monospace; font-size: 1.2rem; color: #00ffcc;
            background: rgba(0, 255, 204, 0.08); border: 1px solid rgba(0, 255, 204, 0.2);
            padding: 12px 20px; border-radius: 30px; display: inline-block; margin: 0 auto 30px;
        }
        .event-counter span { font-weight: 900; font-size: 1.5rem; }
        .events-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 25px; margin-top: 20px; }
        .event-card {
            background: rgba(0, 30, 30, 0.7); backdrop-filter: blur(10px); border: 1px solid rgba(0, 255, 204, 0.2);
            border-radius: 15px; padding: 25px; transition: all 0.3s ease; display: flex; flex-direction: column;
        }
        .event-card:hover { transform: translateY(-5px); border-color: rgba(0, 255, 204, 0.6); box-shadow: 0 0 40px rgba(0, 255, 204, 0.15); }
        .event-info h3 { font-family: 'Orbitron', sans-serif; font-weight: 700; font-size: 1.3rem; color: #00ffcc; margin-bottom: 8px; }
        .event-info .competition {
            font-family: 'Audiowide', cursive; color: #88ffdd; font-size: 0.9rem;
            background: rgba(0, 255, 204, 0.1); padding: 4px 12px; border-radius: 20px; display: inline-block; margin-bottom: 10px;
        }
        .event-info .datetime { color: #88ddff; font-size: 0.9rem; opacity: 0.8; }
        .fonte-badge {
            display: inline-block; font-size: 0.75rem; background: rgba(0, 255, 204, 0.15);
            color: #88ffdd; padding: 2px 12px; border-radius: 12px; margin-top: 5px; border: 1px solid rgba(0, 255, 204, 0.2);
        }
        .language-badge {
            display: inline-block; font-size: 0.75rem; background: rgba(0, 255, 204, 0.1);
            color: #88ffdd; padding: 2px 12px; border-radius: 12px; margin-top: 5px; margin-left: 5px;
            border: 1px solid rgba(0, 255, 204, 0.15);
        }
        .status-live {
            display: inline-block; font-size: 0.7rem; background: rgba(255, 0, 0, 0.3);
            color: #ff4444; padding: 2px 10px; border-radius: 12px; margin-left: 8px;
            animation: pulse 1.5s ease-in-out infinite;
        }
        .status-next {
            display: inline-block; font-size: 0.7rem; background: rgba(0, 100, 255, 0.3);
            color: #4488ff; padding: 2px 10px; border-radius: 12px; margin-left: 8px;
        }
        .status-finished {
            display: inline-block; font-size: 0.7rem; background: rgba(100, 100, 100, 0.3);
            color: #888888; padding: 2px 10px; border-radius: 12px; margin-left: 8px;
        }
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        .event-links { margin-top: 15px; padding-top: 15px; border-top: 1px solid rgba(0, 255, 204, 0.15); }
        .server-link {
            display: inline-block; font-family: 'Orbitron', monospace; font-weight: 700; color: #0a0a0a;
            background: #00ffcc; padding: 12px 24px; border-radius: 8px; text-decoration: none;
            text-align: center; width: 100%; transition: all 0.3s ease;
        }
        .server-link:hover { background: #00ddbb; box-shadow: 0 0 40px rgba(0, 255, 204, 0.5); }
        .dropdown select {
            width: 100%; padding: 12px 15px; background: rgba(0, 20, 20, 0.9); color: #00ffcc;
            border: 1px solid rgba(0, 255, 204, 0.4); border-radius: 10px; font-family: 'Orbitron', monospace;
            font-size: 0.85rem; cursor: pointer; outline: none;
        }
        .no-link {
            display: inline-block; font-family: 'Orbitron', monospace; color: #666;
            text-align: center; width: 100%; padding: 10px;
        }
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
                🎯 <span>{count}</span> eventi disponibili
            </div>
        </div>
        <div class="events-grid">
"""

HTML_FOOT = """
        </div>
        <footer class="footer">
            <p class="neon-text">KIRA GSI SPORT • Eventi in Diretta • {year} • Developed by KIRA GSI GROUP</p>
        </footer>
    </div>
</body>
</html>
"""


# ─────────────────────────────────────────────────────────────
# RENDER
# ─────────────────────────────────────────────────────────────

def esc(s: str) -> str:
    return ((s or "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;"))


def status_badge(status: str) -> str:
    s = (status or "NEXT").upper()
    if s == "LIVE":
        return '<span class="status-live">🔴 LIVE</span>'
    if s == "FINISHED":
        return '<span class="status-finished">✅ FINITO</span>'
    return '<span class="status-next">⏳ PROSSIMO</span>'


def render_event_card(ev: dict) -> str:
    title = f"{ev['home']} vs {ev['away']}"
    league = ev.get("league", "Unknown")
    time_txt = ev.get("time", "")
    badge = status_badge(ev.get("status"))

    base_date = now_utc()
    if ev.get("next_day"):
        base_date += timedelta(days=1)
    date_str = base_date.strftime("%A, %d %B %Y")

    servers = ev.get("servers") or []

    if not servers:
        links_html = '<span class="no-link">⚠ Nessun server trovato</span>'
    elif len(servers) == 1:
        u = servers[0]["url"]
        links_html = (f'<a href="{esc(u)}" target="_blank" class="server-link">'
                      '▶ GUARDA IN DIRETTA</a>')
    else:
        opts = "".join(
            f'<option value="{esc(s["url"])}">'
            f'{esc(s["url"].split("//")[-1][:60])}</option>'
            for s in servers
        )
        links_html = (
            '<div class="dropdown">'
            '<select onchange="window.open(this.value, \'_blank\'); this.selectedIndex=0;">'
            '<option value="">📡 Scegli il server...</option>'
            f'{opts}'
            '</select></div>'
        )

    fonte = servers[0]["url"].split("/")[2] if servers else "unknown"

    return f"""
        <div class="event-card">
            <div class="event-info">
                <h3>{esc(title)} {badge}</h3>
                <p class="competition">🏆 {esc(league)}</p>
                <p class="datetime">🕒 {esc(time_txt)} • 📅 {esc(date_str)}</p>
                <span class="fonte-badge">📡 {esc(fonte)}</span>
            </div>
            <div class="event-links">
                {links_html}
            </div>
        </div>
"""


def render_html(events, out_path=OUTPUT_HTML):
    body = "".join(render_event_card(e) for e in events)
    html = (HTML_HEAD.replace("{count}", str(len(events)))
            + body
            + HTML_FOOT.replace("{year}", str(now_utc().year)))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[✓] HTML salvato: {out_path} ({len(events)} eventi)")


def render_m3u(events, out_path=OUTPUT_M3U):
    lines = ["#EXTM3U"]
    for ev in events:
        title = f"{ev['home']} vs {ev['away']}"
        league = ev.get("league", "Sports")
        for s in (ev.get("servers") or []):
            name = f"{league} - {title}"
            lines.append(
                f'#EXTINF:-1 tvg-name="{esc(name)}" '
                f'group-title="{esc(league)}",{esc(name)}'
            )
            lines.append(s["url"])
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[✓] M3U salvato: {out_path}")


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────

def main():
    print(f"[*] Avvio: {now_utc().isoformat()}")

    state = load_state()
    print(f"[*] Stato precedente: {len(state)} eventi in cache")

    all_events = []
    seen = set()
    for cat in CATEGORIES:
        url = BASE + "index.php" + ("" if cat == "ALL" else f"?category={cat}")
        try:
            events = parse_events(fetch(url))
            added = 0
            for e in events:
                if e["page_url"] in seen:
                    continue
                seen.add(e["page_url"])
                e["source_category"] = cat
                all_events.append(e)
                added += 1
            print(f"   [{cat:<12}] {len(events):>3} trovati, {added:>3} nuovi")
        except Exception as ex:
            print(f"   [ERR {cat}] {ex}")
        time.sleep(0.5)

    print(f"\n[*] Totale eventi unici: {len(all_events)}")

    merge_with_state(all_events, state)

    need_resolve = [
        ev for ev in all_events
        if not ev.get("servers") and ev.get("status") != "FINISHED"
    ]
    print(f"[*] Da risolvere: {len(need_resolve)} eventi "
          f"(su {len(all_events)} totali)")

    ready_count = 0
    for i, ev in enumerate(need_resolve, 1):
        mins = minutes_until(ev["time"])
        eta = f"{mins} min" if mins is not None else "?"
        print(f"   ({i}/{len(need_resolve)}) [{eta:>8}] "
              f"{ev['home']} vs {ev['away']}", end=" ")
        servers, ready = parse_event_page(ev["page_url"])
        if servers:
            ev["servers"] = servers
            ev["ready_hint"] = True
            ready_count += 1
            print(f"→ {len(servers)} server ✓")
        elif ready:
            print("→ pronto ma senza server")
        else:
            print("→ non ancora pronto")
        time.sleep(SLEEP_BETWEEN)

    print(f"\n[*] Risolti ora: {ready_count} eventi")

    new_state = update_state_from_events(state, all_events)
    save_state(new_state)

    render_html(all_events, OUTPUT_HTML)
    render_m3u(all_events, OUTPUT_M3U)

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": now_utc().isoformat(),
            "count": len(all_events),
            "with_servers": sum(1 for e in all_events if e.get("servers")),
            "events": all_events,
        }, f, indent=2, ensure_ascii=False)
    print(f"[✓] JSON salvato: {OUTPUT_JSON}")
    print(f"[*] Fine: {now_utc().isoformat()}")


if __name__ == "__main__":
    main()
