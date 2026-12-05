# MONAPOWER

MONAPOWER est une application web Django de gestion de projets, d’appels d’offres, de finances et de documents. Elle comprend un tableau de bord et des fonctions de traitement de documents PDF.

## Technologies

- Python 3.14 et Django 6
- SQLite pour le développement local ; MySQL ou Azure SQL pour les environnements configurés
- Azure Functions pour les services de calcul et de traitement PDF facultatifs
- Docker et Gunicorn pour l’exécution en conteneur

## Lancer en local sous Windows

Dans PowerShell, depuis la racine du dépôt :

```powershell
py -3.14 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

$env:DJANGO_SECRET_KEY = (python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")
$env:DEBUG = "True"
$env:DB_ENGINE = "sqlite"
$env:SQLITE_PATH = "db.sqlite3"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1"
$env:DJANGO_CSRF_TRUSTED_ORIGINS = "http://localhost,http://127.0.0.1"

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Ouvre ensuite <http://127.0.0.1:8000/>. La commande `createsuperuser` est facultative si tu n’as pas besoin de l’interface d’administration.

Le fichier `.env.example` répertorie les variables utilisées par l’application. Django ne charge pas automatiquement ce fichier : configure les variables dans ton environnement. Ne mets jamais de vraies clés ou de mots de passe dans Git.

## Configuration

`DJANGO_SECRET_KEY` est obligatoire. `DB_ENGINE=sqlite` est réservé au développement avec `DEBUG=True`. Les environnements configurés peuvent utiliser `mysql` ou `sqlserver` ; voir `monapower/settings.py` pour les paramètres de connexion requis.

Les intégrations Azure de stockage et de traitement PDF ainsi que le service Azure Functions sont facultatifs. Le traitement IA distant est désactivé par défaut. Configure leurs variables et identités dans l’environnement d’exécution, jamais dans le code source.

## Docker et déploiement

Le `Dockerfile` construit l’application Django avec Gunicorn. En production, configure une base de données persistante, `DEBUG=False`, une clé Django secrète, les hôtes et origines autorisés, ainsi que le stockage des médias. N’utilise pas SQLite pour la production.

Les instructions et prérequis de déploiement Azure se trouvent dans [`infra/AZURE_DEPLOYMENT.md`](infra/AZURE_DEPLOYMENT.md). La présence du projet sur GitHub ne signifie pas que l’application est déjà hébergée ou accessible en ligne.
