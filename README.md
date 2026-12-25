# 📡 KIRA-BLASTER-MASTER

**Scraper automatico per eventi sportivi** - Genera pagine HTML e playlist M3U da multiple fonti.

![Workflow Status](https://github.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/actions/workflows/update.yml/badge.svg)
![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 🚀 Caratteristiche

- 🔄 **Aggiornamento automatico** da Cron via GitHub Actions
- 🖥️ **Aggiornamento automatico** ogni due ore via Cron Job
- 💽 **Controllo e Salvataggio** dei run workflows via Uptime Robot
- 📊 **Multiple fonti** di eventi sportivi
- 🏆 **Multi-sport**: Calcio, Tennis, Basket, Baseball, Motori, Surf, Nuoto e altri
- 📱 **Output in HTML e M3U** per visualizzare su browser o lettori IPTV
- 🎨 **Stile cyberpunk** uniforme per tutti i file
- 📁 **Organizzazione** automatica in cartelle e link dedicato dedicate

---

## 📦 Fonti attive (Alcune sono state disattivate)

| Fonte | Output | Sport |
|-------|--------|-------|
| **HatTrick** | `kira_hat.html` | Multi |
| **HatTrick Futuri** | `kira_hat_od.html` | Multi |
| **PPVVT** | `kira_ppvvt.html` | Multi |
| **StreamX** | `kira_ultra.html` | Multi |
| **MamaHD** | `kira_mam.html` | Multi |
| **Sportsonline** | `kira_spo.html` | Multi |
| **Icastresana** | `kira_Ica.html` | Multi |
| **Sportora** | `kira_tora.html` | Multi |
| **Footystream** | `kira_foo.html` | Multi |
| **Asiria** | `kira_asi.html` | Multi |
| **Shaze** | `kira_shaze.html` | Multi |
| **Rocky** | `kira_rocky.html` | Multi |
| **Bite** | `kira_bite.html` | Multi |
| **Golxu** | `kira_golxu.html` | Multi |
| **Roxiestreams** | `kira_roxie.html` | Multi |
| **XuperAce** | `kira_xuperace.html` | Multi |
| **Freematch** | `kira_free.html` | Multi |
| **Sportsguru** | `kira_maguru.html` | Multi |
| **Palinsesto Sportivo** | `Eventi_della_Settimana.html` | Multi |

---

## 📁 Output generati

Tutti i file generati sono disponibili nelle cartelle:

| Cartella | Contenuto |
|----------|-----------|
| `output/` | Catalogo completo e file da altre fonti |

### Link diretto al Catalogo 
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/index.html

---

## 🔧 Installazione locale

```bash
# 1. Clona la repository
git clone https://github.com/KiraRyuzaki99/KIRA-BLASTER-MASTER.git
cd KIRA-BLASTER-MASTER

# 2. Installa le dipendenze
pip install -r requirements.txt

# 3. Esegui tutti gli scraper
python wrapper.py

https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_spo.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/Kira_Ica.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_ultra.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_xust.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_ppvvt.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_mam.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_tora.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_hat.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_hat_od.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_foo.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_asi.html
https://raw.githubusercontent.com/KiraRyuzaki99/KIRA-BLASTER-MASTER/main/output/kira_asi_palin.html


📁 KIRA-BLASTER-MASTER/
├── .github/workflows/          # Automazione
│   └── update.yml
├── output/                     # File generati (fonti multiple)
├── scripts/                    # Script Python
│   └── personali/              # Script personali
├── wrapper.py                  # Esecutore principale
├── requirements.txt            # Dipendenze
└── README.md                   # Questo file


---

## 📝 2. Creare `.gitignore`

Vai su `https://github.com/KiraRyuzaki99/KIRA-BLASTER-MASTER` → clicca su **"Add file"** → **"Create new file"**

**Nome:** `.gitignore`

**Contenuto:**

```gitignore
# Python
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
*.so
*.egg
*.egg-info/
dist/
build/
*.log

# IDE
.vscode/
.idea/
*.swp
*.swo

# Temporanei
*.tmp
*.bak
*.old
*.backup

# Output (se non vuoi versionare i file generati - commenta se li vuoi tenere)
# output/

# File di debug
debug_*.py
test_*.py



