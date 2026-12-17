import requests
from bs4 import BeautifulSoup
import json
from urllib.parse import urljoin

# ================= CONFIGURAZIONE =================
BASE_URL = "https://roxiestreams.biz"

# Categorie presenti nella navbar del sito
CATEGORIES = {
    "Soccer": "/soccer",
    "MLB": "/mlb",
    "NBA": "/nba",
    "NFL": "/nfl",
    "NHL": "/nhl",
    "Fighting": "/fighting",
    "Motorsports": "/motorsports"
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


# ================= SCRAPING =================

def scrape_category(category_name, path):
    """Estrae tutti gli eventi da una singola pagina di categoria."""
    url = urljoin(BASE_URL, path)
    print(f"[*] Scraping: {category_name} ({url})")
    events = []

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        # Ogni evento è una riga della tabella #eventsTable
        rows = soup.select("#eventsTable tbody tr")
        for row in rows:
            link = row.select_one("td a")
            time_cell = row.select_one("td.event-start-time")

            if not link:
                continue

            event_name = link.get_text(strip=True)
            event_href = link.get("href")
            start_time = time_cell.get_text(strip=True) if time_cell else "Orario sconosciuto"

            events.append({
                "category": category_name,
                "name": event_name,
                "page_url": urljoin(BASE_URL, event_href),
                "start_time": start_time,
                # Placeholder: qui andrebbero i veri link di streaming
                "streams": [urljoin(BASE_URL, event_href)]
            })

        print(f"    -> {len(events)} eventi trovati")
        return events

    except Exception as e:
        print(f"    [!] Errore su {category_name}: {e}")
        return []


# ================= GENERAZIONE HTML =================

def generate_html(events, output_file="kira_ultra_scraped.html"):
    """Genera un HTML con una sezione distinta per ogni categoria."""
    print(f"[*] Generazione HTML: {output_file}")

    html_template = """<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KIRA GATE ACCESS - Scraped</title>
    <link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Audiowide&display=swap" rel="stylesheet">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Grotesk', sans-serif; background: #0a0a0a; color: #00ffcc; min-height: 100vh; }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        .header { text-align: center; padding: 30px 0 40px; border-bottom: 2px solid rgba(0, 255, 204, 0.3); margin-bottom: 40px; }
        .header h1 { font-family: 'Orbitron', sans-serif; font-size: 3.5rem; background: linear-gradient(135deg, #00ffcc, #00ccff); -webkit-background-clip: text; -webkit-text-fill-color: transparent; letter-spacing: 4px; }
        .event-counter { text-align: center; background: rgba(0, 255, 204, 0.08); border: 1px solid rgba(0, 255, 204, 0.2); padding: 12px 20px; border-radius: 30px; display: inline-block; margin: 0 auto 30px; }

        /* Titolo di categoria */
        .category-title {
            font-family: 'Orbitron', sans-serif;
            font-size: 1.8rem;
            color: #00ffcc;
            margin: 50px 0 20px;
            padding-bottom: 8px;
            border-bottom: 1px solid rgba(0, 255, 204, 0.3);
            letter-spacing: 2px;
        }
        .category-title .count {
            font-family: 'Grotesk', sans-serif;
            font-size: 0.9rem;
            color: #88ffdd;
            opacity: 0.7;
            margin-left: 10px;
            letter-spacing: 0;
        }

        .events-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 25px; }
        .event-card { background: rgba(0, 30, 30, 0.7); border: 1px solid rgba(0, 255, 204, 0.2); border-radius: 15px; padding: 25px; display: flex; flex-direction: column; }
        .event-info h3 { font-family: 'Orbitron', sans-serif; color: #00ffcc; margin-bottom: 8px; font-size: 1.1rem; }
        .competition { color: #88ffdd; font-size: 0.9rem; background: rgba(0, 255, 204, 0.1); padding: 4px 12px; border-radius: 20px; display: inline-block; margin-bottom: 10px; }
        .datetime { color: #88ddff; font-size: 0.9rem; opacity: 0.8; }
        .server-link { display: inline-block; font-family: 'Orbitron', monospace; font-weight: 700; color: #0a0a0a; background: #00ffcc; padding: 12px 24px; border-radius: 8px; text-decoration: none; text-align: center; width: 100%; margin-top: 15px; }
        .server-link:hover { background: #00ddbb; box-shadow: 0 0 40px rgba(0, 255, 204, 0.5); }
        .dropdown select { width: 100%; padding: 12px 15px; background: rgba(0, 20, 20, 0.9); color: #00ffcc; border: 1px solid rgba(0, 255, 204, 0.4); border-radius: 10px; font-family: 'Orbitron', monospace; font-size: 0.85rem; margin-top: 15px; }
        .footer { text-align: center; padding: 40px 0 20px; margin-top: 60px; border-top: 1px solid rgba(0, 255, 204, 0.2); color: #88ddff; opacity: 0.7; }
    </style>
</head>
<body>
    <div class="container">
        <header class="header">
            <h1>KIRA GATE ACCESS</h1>
            <p class="subtitle">• Scraped Live Sports •</p>
        </header>
        <div style="text-align: center;">
            <div class="event-counter">🎯 <span id="count">0</span> eventi disponibili</div>
        </div>

        <!-- Sezioni per categoria -->
        <div id="sections"></div>

        <footer class="footer"><p>KIRA GSI SPORT • Dati generati automaticamente</p></footer>
    </div>
    <script>
        // Dati iniettati: { "Soccer": [...], "NBA": [...], ... }
        const data = {data_json};

        // Ordine di visualizzazione (come definito in CATEGORIES lato Python)
        const order = {order_json};

        const sections = document.getElementById('sections');
        let total = 0;

        order.forEach(catName => {
            const events = data[catName];
            if (!events || events.length === 0) return;

            // Titolo della categoria
            const title = document.createElement('h2');
            title.className = 'category-title';
            title.innerHTML = `${catName}<span class="count">${events.length} eventi</span>`;
            sections.appendChild(title);

            // Griglia eventi
            const grid = document.createElement('div');
            grid.className = 'events-grid';

            events.forEach(ev => {
                total++;
                const card = document.createElement('div');
                card.className = 'event-card';

                let linksHtml = '';
                if (ev.streams.length === 1) {
                    linksHtml = `<a href="${ev.streams[0]}" target="_blank" class="server-link">▶ GUARDA IN DIRETTA</a>`;
                } else if (ev.streams.length > 1) {
                    const options = ev.streams
                        .map((s, i) => `<option value="${s}">Server ${i + 1}</option>`)
                        .join('');
                    linksHtml = `
                        <div class="dropdown">
                            <select onchange="window.open(this.value, '_blank'); this.selectedIndex=0;">
                                <option value="">📡 Scegli il server...</option>
                                ${options}
                            </select>
                        </div>`;
                } else {
                    linksHtml = `<div style="text-align:center; color:#666; margin-top:15px;">Nessun link disponibile</div>`;
                }

                card.innerHTML = `
                    <div class="event-info">
                        <h3>${ev.name}</h3>
                        <p class="competition">🏆 ${catName}</p>
                        <p class="datetime">🕒 ${ev.start_time}</p>
                    </div>
                    <div class="event-links">${linksHtml}</div>
                `;
                grid.appendChild(card);
            });

            sections.appendChild(grid);
        });

        document.getElementById('count').innerText = total;
    </script>
</body>
</html>"""

    # Raggruppa gli eventi per categoria
    grouped = {}
    for ev in events:
        grouped.setdefault(ev["category"], []).append(ev)

    # Inietta JSON (solo categorie non vuote, nell'ordine di CATEGORIES)
    ordered = {cat: grouped[cat] for cat in CATEGORIES.keys() if cat in grouped}

    data_json = json.dumps(ordered, ensure_ascii=False)
    order_json = json.dumps(list(ordered.keys()), ensure_ascii=False)
    final_html = (html_template
                  .replace("{data_json}", data_json)
                  .replace("{order_json}", order_json))

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(final_html)
    print(f"    -> HTML salvato in {output_file}")


# ================= GENERAZIONE M3U =================

def generate_m3u(events, output_file="roxiestreams_playlist.m3u"):
    """Genera una playlist M3U raggruppata per categoria,
    con una voce per OGNI stream disponibile."""
    print(f"[*] Generazione M3U: {output_file}")

    lines = ["#EXTM3U"]

    # Raggruppa gli eventi per categoria
    grouped = {}
    for ev in events:
        grouped.setdefault(ev["category"], []).append(ev)

    # Mantieni l'ordine di CATEGORIES
    ordered = {cat: grouped[cat] for cat in CATEGORIES.keys() if cat in grouped}

    for category, ev_list in ordered.items():
        lines.append(f'#EXTGRP:{category}')

        for ev in ev_list:
            if not ev["streams"]:
                continue

            multiple = len(ev["streams"]) > 1
            for idx, stream_url in enumerate(ev["streams"], start=1):
                # Se ci sono più stream, aggiungi "(Server N)" per distinguerli
                label = (
                    f"{ev['name']} - Server {idx}"
                    if multiple
                    else ev["name"]
                )
                lines.append(
                    f'#EXTINF:-1 tvg-name="{ev["name"]}" '
                    f'group-title="{category}",'
                    f'{label}'
                )
                lines.append(stream_url)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"    -> M3U salvata in {output_file}")


# ================= MAIN =================

def main():
    all_events = []

    for cat_name, cat_path in CATEGORIES.items():
        all_events.extend(scrape_category(cat_name, cat_path))

    if not all_events:
        print("[!] Nessun evento trovato. Verifica la connessione o la struttura del sito.")
        return

    generate_html(all_events)
    generate_m3u(all_events)

    print(f"\n[✓] Completato: {len(all_events)} eventi elaborati.")


if __name__ == "__main__":
    main()