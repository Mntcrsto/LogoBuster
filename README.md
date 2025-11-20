# LogoBuster

**FR | EN below**

---

## 🇫🇷 Présentation

**LogoBuster** est un utilitaire macOS permettant de supprimer automatiquement un logo fixe
présent sur une série de vidéos.  
Il utilise Python (Tkinter) pour l’interface, et **FFmpeg** pour le traitement batch.

L’application :

- Parcourt un dossier source (y compris les sous-dossiers)
- Recrée la même arborescence dans le dossier de sortie
- Extrait automatiquement la première frame de la première vidéo
- Permet de sélectionner une zone rectangulaire à effacer
- Nettoie toutes les vidéos via le filtre `delogo`
- Propose un bouton **Stop** pour interrompre le traitement
- Offre un **mode zoom** + **pan** avec la touche `Espace`
- Fonctionne en version script Python ou en `.app` standalone (PyInstaller)

Un README interactif (HTML standalone) est disponible ici :  
👉 **https://mntcrsto.github.io/LogoBuster/**

---

## 🇫🇷 Fonctionnalités principales

- ✔ Sélection du dossier source  
- ✔ Scan récursif des sous-dossiers  
- ✔ Extraction automatique de l’aperçu  
- ✔ Sélection de la zone du logo  
- ✔ Zoom à la molette  
- ✔ Pan avec la touche `Espace`  
- ✔ Traitement batch FFmpeg  
- ✔ Conservation de l’arborescence  
- ✔ Prévention si le dossier de sortie n’est pas vide  
- ✔ Bouton **Stop**  
- ✔ Version `.app` distribuable à des utilisateurs non techniques  

---

## 🇫🇷 Installation (développeurs)

Prérequis :

- macOS  
- Python 3.11+  
- FFmpeg (via Homebrew)

Installation :

```bash
git clone https://github.com/Mntcrsto/LogoBuster.git
cd LogoBuster
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
brew install ffmpeg
```

Lancement :

```bash
python delogo_gui.py
```

---

## 🇫🇷 Build de l'application macOS (.app)

Installer PyInstaller :

```bash
pip install pyinstaller
```

Construire l’app standalone :

```bash
pyinstaller \
  --windowed \
  --name LogoBuster \
  --add-binary "ffmpeg:." \
  delogo_gui.py
```

L’application apparaîtra dans :

```
dist/LogoBuster.app
```

---

## 🇫🇷 Page web (GitHub Pages)

La version HTML visuelle du mode d’emploi est publiée via GitHub Pages :

➡️ **https://mntcrsto.github.io/LogoBuster/**

Pour modifier la page, éditez `index.html`.

---

## 🇫🇷 Licence

MIT — libre à usage et modification.

---

---

# 🇬🇧 English Version

## Overview

**LogoBuster** is a macOS utility designed to automatically remove a static logo
from batches of videos.  
It uses a Python Tkinter GUI combined with **FFmpeg** for high-speed processing.

The application:

- Scans a source folder (including subfolders)
- Mirrors the directory structure into an output folder
- Automatically extracts a preview frame from the first video
- Lets you draw a rectangle to define the logo area
- Cleans all videos using FFmpeg’s `delogo` filter
- Includes a **Stop** button for interruption
- Supports **zoom** and **pan** (Space key)
- Can be built as a standalone `.app` for non-technical users

Standalone HTML README is available here:  
👉 **https://mntcrsto.github.io/LogoBuster/**

---

## Features

- ✔ Source folder selection  
- ✔ Recursive video scanning  
- ✔ Automatic preview extraction  
- ✔ Visual selection of delogo area  
- ✔ Mouse wheel zoom  
- ✔ Space+drag panning  
- ✔ Batch processing via FFmpeg  
- ✔ Output folder mirroring  
- ✔ Safety check if output is not empty  
- ✔ Stop button  
- ✔ macOS `.app` export  

---

## Installation (Developers)

Requirements:

- macOS  
- Python 3.11+  
- FFmpeg

Setup:

```bash
git clone https://github.com/Mntcrsto/LogoBuster.git
cd LogoBuster
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
brew install ffmpeg
```

Run:

```bash
python delogo_gui.py
```

---

## Build macOS App (.app)

Install PyInstaller:

```bash
pip install pyinstaller
```

Build:

```bash
pyinstaller \
  --windowed \
  --name LogoBuster \
  --add-binary "ffmpeg:." \
  delogo_gui.py
```

App will appear in:

```
dist/LogoBuster.app
```

---

## GitHub Pages

Visual HTML README published at:

➡️ **https://mntcrsto.github.io/LogoBuster/**

---

## License

MIT License.
