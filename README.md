# ClipGenius AI

ClipGenius AI est un système intelligent et entièrement automatisé conçu pour transformer des vidéos longues (podcasts, interviews, cours en ligne) en clips courts et dynamiques prêts pour les réseaux sociaux.

## Fonctionnalités

- 🎬 Ingestion de vidéos via URL YouTube
- 🎤 Transcription précise avec horodatage (Whisper)
- 🧠 Détection intelligente des moments clés avec LLM
- ✂️ Montage et recadrage automatiques (16:9 → 9:16)
- 🎞️ Génération de sous-titres dynamiques
- 🚀 Export optimisé pour TikTok, Instagram Reels, YouTube Shorts

## Installation

1. Cloner le dépôt :
```bash
git clone [URL_DU_REPO]
cd clipgenius-ai
```

2. Créer et activer un environnement virtuel :
```bash
python -m venv venv
source venv/bin/activate  # Sur Windows: .\venv\Scripts\activate
```

3. Installer les dépendances :
```bash
pip install -r requirements.txt
```

4. Configurer les variables d'environnement :
```bash
cp .env.example .env
# Éditer le fichier .env avec vos clés API
```

## Utilisation

```bash
python -m app.main --url "URL_DE_LA_VIDEO" --duration 60 --output-dir ./output
```

### Options :
- `--url` : URL de la vidéo YouTube à traiter
- `--duration` : Durée maximale des clips en secondes (par défaut: 60)
- `--output-dir` : Répertoire de sortie (par défaut: ./output)
- `--language` : Langue de la vidéo (par défaut: fr)

## Structure du Projet

```
app/
├── services/
│   ├── audio_processor.py  # Traitement audio avec Whisper
│   ├── video_downloader.py # Téléchargement des vidéos
│   ├── content_analyzer.py # Analyse du contenu avec LLM
│   └── video_editor.py     # Édition et formatage vidéo
├── utils/
│   └── helpers.py          # Fonctions utilitaires
└── main.py                 # Point d'entrée principal
```

## Configuration

Créez un fichier `.env` à la racine du projet avec les variables suivantes :

```
# Clés API
OPENAI_API_KEY=votre_cle_openai
GOOGLE_API_KEY=votre_cle_google

# Paramètres par défaut
DEFAULT_LANGUAGE=fr
MAX_CLIP_DURATION=60
```

## Contribution

Les contributions sont les bienvenues ! N'hésitez pas à ouvrir une issue ou une pull request.

## Licence

MIT
