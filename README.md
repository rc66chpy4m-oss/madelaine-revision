# Madelaine avant l'aube — Application de révision (Desktop Python & Web PWA)

Application complète de révision littéraire dédiée au roman ***Madelaine avant l'aube*** de **Sandrine Collette** (*Éditions de l'épée*, 2024), déclinée en **deux versions synchronisées par une base pédagogique unique** (`data/content.json`) :

1. **Application Desktop Python** (`python_app/main.py`) — interface moderne avec CustomTkinter, exécutable localement sur **Linux** et **Windows**, avec sauvegarde locale (`python_app/progress.json`).
2. **Application Web statique & PWA** (`docs/`) — 100 % statique, responsive (mobile, tablette, ordinateur), installable en **PWA** et consultable **hors-ligne**, prête à être déployée gratuitement sur **GitHub Pages** (`main` → `/docs`).

> **Fidélité stricte aux sources** : l'intégralité du contenu (fiches, résumés, personnages, symboles, frise chronologique, citations vérifiées mot pour mot avec numéro de page, flashcards et quiz sourcés) repose exclusivement sur le texte intégral du roman et le dossier d'analyse fournis.

---

## Contenu pédagogique inclus (`data/content.json`)

| Module | Volume | Fonctionnalités clés |
| --- | --- | --- |
| **Apprendre le cours** | 10 leçons guidées | Parcours progressif (Cadre, Histoire du livre pas à pas, Analyse & Méthode), citations vérifiées, points clés, 20 mini-vérifications inline et bouton « S'exercer sur cette partie » |
| **Fiches & Résumés** | 14 fiches | Repères, résumés (Prologue + Parties I à IV), thèmes, style & portée, méthode ; suivi « Fiche lue » |
| **Personnages & Symboles** | 14 personnages · 9 symboles | Filtres par groupe (*Les Montées*, *Les maîtres*, *Animaux*, *La Foye*), trajectoires et images clés |
| **Frise & Défi Chrono** | 28 événements | Structure circulaire expliquée + mini-jeu *Défi Chrono* (remettre 5 événements dans l'ordre) avec record |
| **Citations vérifiées** | 46 citations | Vérifiées mot pour mot contre le roman avec page PDF + **Mode test** (masque locuteur et contexte) |
| **Flashcards** | 50 cartes | 6 catégories, mode « À revoir », mélange, flip 3D (Web), auto-évaluation en 3 niveaux et raccourcis clavier |
| **Quiz QCM** | 200 questions | **Entraînement libre** (partie/difficulté), **Examen blanc** (20 q. / 12 min), **Révision des erreurs**, explications sourcées |
| **Recherche globale** | Toute la base | Recherche instantanée insensible aux accents sur les 8 modules |

---

## Web App en ligne (GitHub Pages / PWA)

- **Site Web / PWA** : https://rc66chpy4m-oss.github.io/madelaine-revision/
- **Dépôt GitHub** : https://github.com/rc66chpy4m-oss/madelaine-revision

---

## Architecture du dépôt (*Single Source of Truth*)

```text
madelaine-revision/
├── data/
│   └── content.json              # Base de données pédagogique unique (source de vérité)
├── python_app/
│   ├── main.py                   # Application desktop Python (CustomTkinter)
│   ├── requirements.txt          # Dépendances Python
│   └── progress.json             # Sauvegarde locale de la progression (ignorée par Git)
├── docs/                         # Site statique prêt pour GitHub Pages (Source : main -> /docs)
│   ├── index.html                # Interface Web responsive & PWA
│   ├── style.css                 # Thème sombre / clair (« Aube sur le Pays Arrière »)
│   ├── app.js                    # Logique applicative (parité complète avec l'app Python)
│   ├── manifest.json             # Manifeste PWA (icônes & raccourcis)
│   ├── sw.js                     # Service Worker pour le cache hors-ligne
│   ├── .nojekyll                 # Désactive Jekyll sur GitHub Pages
│   ├── icons/                    # Icônes SVG + PNG 192×192 et 512×512
│   └── data/
│       └── content.json          # Copie synchronisée automatiquement via scripts/sync_data.py
├── scripts/
│   ├── extract_sources.py        # Extraction des PDF sources vers sources/*.txt (hors Git)
│   └── sync_data.py              # Validation stricte, sync vers docs/data/ et versioning sw.js
├── sources/                      # PDF et textes extraits (ignorés par .gitignore — ne jamais publier)
├── .gitignore
└── README.md
```

---

## 1. Lancer l'application Desktop Python (Windows & Linux)

### Prérequis
- **Python 3.10+** (avec `tkinter`).
  - Sur **Windows**, `tkinter` est inclus avec l'installeur officiel Python.
  - Sur **Linux** (Debian / Ubuntu), installez `tk` si nécessaire :
    ```bash
    sudo apt update && sudo apt install -y python3-tk python3-venv
    ```
  - Sur **Fedora** : `sudo dnf install python3-tkinter` · Sur **Arch** : `sudo pacman -S tk`

### Installation et lancement

**Windows (PowerShell) :**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r python_app\requirements.txt
python python_app\main.py
```

**Linux / macOS :**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r python_app/requirements.txt
python3 python_app/main.py
```

### Raccourcis clavier (Desktop & Web)
- **Flashcards** : `Espace` (retourner), `1` (À revoir), `2` (Presque), `3` (Maîtrisée), `←` / `→` (naviguer).
- **Quiz QCM** : `1` à `4` (répondre), `Espace` ou `Entrée` (question suivante).

---

## 2. Tester la version Web PWA en local

Les navigateurs bloquent le chargement de `fetch('./data/content.json')` et le Service Worker en `file://`. Servez simplement le dossier `docs/` en HTTP local :

```bash
python -m http.server 8000 --directory docs
```

Ouvrez ensuite **http://localhost:8000** dans votre navigateur.

---

## 3. Déployer gratuitement sur GitHub Pages (`main` → `/docs`)

1. **Initialisez et poussez le dépôt sur GitHub** (le fichier `.gitignore` exclut automatiquement `sources/*.pdf`, `sources/*.txt` et `python_app/progress.json`) :
   ```bash
   git init
   git add .
   git commit -m "Initial commit: application de révision Madelaine avant l'aube"
   git branch -M main
   git remote add origin https://github.com/<votre-utilisateur>/<votre-depot>.git
   git push -u origin main
   ```
2. Sur GitHub, ouvrez **Settings → Pages**.
3. Sous **Build and deployment** :
   - **Source** : `Deploy from a branch`
   - **Branch** : `main` · **Folder** : `/docs`
   - Cliquez sur **Save**.
4. Après 1 à 2 minutes, votre application est en ligne à l'adresse :
   `https://<votre-utilisateur>.github.io/<votre-depot>/`

### Installer l'application en PWA (mode hors-ligne)
- **Android (Chrome / Edge)** : cliquez sur le bouton **📲 Installer l'application** dans le menu ou *Menu navigateur → Installer l'application*.
- **iOS / iPadOS (Safari)** : bouton **Partager** → **Sur l'écran d'accueil**.
- **Ordinateur (Chrome / Edge / Brave)** : icône d'installation dans la barre d'adresse ou bouton **📲 Installer l'application** dans la barre latérale.

Une fois ouverte une première fois, le Service Worker (`docs/sw.js`) met en cache toute l'interface et `docs/data/content.json` pour réviser sans connexion.

---

## 4. Transférer sa progression entre Python et le Web

Les deux versions partagent **exactement le même schéma JSON** pour la progression (`progress.json`) :
- Depuis l'app Web ou Python : cliquez sur **⬆ Exporter** pour sauvegarder `progress.json`.
- Sur l'autre version (ou un autre appareil) : cliquez sur **⬇ Importer** et sélectionnez ce fichier.

---

## 5. Mettre à jour et synchroniser le contenu pédagogique

Ne modifiez **jamais** `docs/data/content.json` directement : éditez toujours **`data/content.json`**, puis exécutez le script de validation et de synchronisation :

```bash
# Valider le schéma, synchroniser vers docs/data/content.json et mettre à jour le cache PWA (docs/sw.js)
python scripts/sync_data.py

# Mode strict (vérifie aussi mot pour mot toutes les citations contre sources/roman.txt)
python scripts/sync_data.py --strict

# Vérification seule (utile en CI — ne modifie aucun fichier)
python scripts/sync_data.py --check --strict
```

Si vous régénérez les fichiers texte extraits à partir des deux PDF placés dans `sources/` :
```bash
python scripts/extract_sources.py
```

> **Note droits d'auteur** : les fichiers du dossier `sources/` (le PDF du roman et les textes extraits) sont protégés par le droit d'auteur et sont exclus de Git via `.gitignore`. Ne les ajoutez jamais dans un dépôt public.
