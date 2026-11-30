# ArchiveSure Solutions – Intranet de démonstration

Application Flask + SQLite pour un TP de sécurité.

## Lancer sans Docker

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Ouvrir ensuite http://127.0.0.1:5000

La base SQLite est créée automatiquement dans `instance/archivesure.db`.

## Lancer avec Docker Compose

```bash
docker compose up --build -d
```

Ouvrir http://localhost:5000. Le volume Docker `archivesure_data` conserve la base
SQLite lorsque le conteneur est arrêté ou recréé.

Pour arrêter : `docker compose down`
Pour arrêter sans supprimer les données : `docker compose down`
Pour supprimer aussi les données : `docker compose down -v`

## Gestion des conteneurs

Dans le formulaire d'une location, saisir un conteneur par ligne sous la forme :

```text
ARS-001;120
ARS-002;85
```

Le premier champ est le numéro de conteneur, le second le nombre de cartons.

## Note pour le TP

Cette application est volontairement une maquette pédagogique. Elle n'implémente
pas l'authentification, les rôles, la protection CSRF, ni un durcissement de production.
Ne pas y saisir de vraies données personnelles. Pour une exposition autre que dans
un réseau de TP isolé, désactiver le mode debug, définir une clé secrète robuste et
ajouter les contrôles de sécurité nécessaires.
