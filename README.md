# The Study Wizard

*A Distributed RAG-Based Assistant for University Course Materials* est le projet n° 5 du module Distributed & Decentralized Systems, réalisé en binôme en Master Data Analytics & AI.

The Study Wizard permet de questionner deux corpus distincts : les guides officiels publiés par l’université et les PDF personnels du compte étudiant. Chaque réponse documentaire renvoie au fichier et à la page utilisés.

## Fonctionnement prévu

Le frontend React et Tailwind CSS communiquera avec l’API Gateway. À l’import, le service d’ingestion extraira le texte avec PyMuPDF, le découpera par passages et indexera leurs embeddings dans Qdrant avec Sentence Transformers. Lors d’une question, le service de recherche retrouvera les passages autorisés et le service de génération les transmettra au LLM. Le choix entre Ollama et une API externe reste ouvert.

Les quatre services Python et FastAPI communiqueront par HTTP. PostgreSQL conservera les données relationnelles. Le déploiement prévu utilise Docker Compose. Le binôme utilisera PlantUML pour la conception, Pytest et Locust pour les tests, puis Git et GitHub pour le versionnement.

## Accès et gestion des documents

La passerelle propose une connexion commune pour ADMIN et STUDENT. L’inscription publique crée un STUDENT. Les contrôles du backend reposent sur le rôle du compte, le propriétaire et la visibilité des documents. Le parcours officiel fonctionne sans module. La migration `0002` conserve les anciens PDF en PERSONAL. La révision `0003` ajoute le nom du profil. Les conversations restent privées.

Pour provisionner un ADMIN, l’opérateur disposant de l’accès PostgreSQL utilise le script local dans un terminal interactif. Il demande l’email et le mot de passe masqué, conserve une empreinte Argon2 et refuse de remplacer un compte existant.

```powershell
.\.venv\Scripts\python.exe -m services.api_gateway.app.provision_admin
```

La logique de visibilité et de révocation est disponible côté passerelle. Les endpoints métier et la purge Qdrant décrits dans les [contrats à intégrer avec Abdelghafor](docs/conception/api_contracts.md#transmission-à-abdelghafor) sont prévus pour les prochaines étapes.

### Démarrer et tester l’authentification

Depuis la racine, préparer le fichier local `.env` comme indiqué dans la section PostgreSQL pour une nouvelle installation. La commande de génération ci-dessous conserve une clé déjà renseignée. Le JWT utilise HS256 et expire après 30 minutes par défaut (`JWT_TTL_MINUTES`). Le rôle provient de la base à chaque requête protégée.

```powershell
.\.venv\Scripts\python.exe -m pip install -r services/api_gateway/requirements.txt
.\.venv\Scripts\python.exe -c "from dotenv import dotenv_values,set_key; from secrets import token_urlsafe; dotenv_values('.env').get('JWT_SECRET') or set_key('.env','JWT_SECRET',token_urlsafe(48))"
docker compose --env-file .env -f infrastructure/postgres/compose.yaml up -d --wait
.\.venv\Scripts\python.exe -m alembic -c services/api_gateway/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m services.api_gateway.app.main
```

1. Ouvrir [Swagger UI](http://127.0.0.1:8000/docs). Dans `POST /api/v1/auth/register`, utiliser **Try it out**, puis envoyer `name`, `email` et `password` (12 caractères minimum). Vérifier le statut 201 et le rôle STUDENT.
2. Exécuter `POST /api/v1/auth/login` avec le même email et le même mot de passe. Copier uniquement la valeur de `access_token` dans **Authorize → BearerJWT**, puis valider. Swagger ajoute le préfixe Bearer.
3. Exécuter `GET /api/v1/auth/me` et vérifier le nom, l’email et le rôle STUDENT.
4. Pour la démonstration ADMIN, ouvrir un second terminal à la racine et lancer le script de provisionnement ci-dessus. Saisir une adresse libre, puis un mot de passe personnel d’au moins 12 caractères et sa confirmation. Les saisies du mot de passe sont masquées.
5. Dans **Authorize**, choisir **Logout**, puis répéter la connexion avec le compte ADMIN. Autoriser son jeton et relire le profil : le rôle doit être ADMIN. Après un dernier **Logout**, `GET /api/v1/auth/me` doit répondre 401.

## Organisation du dépôt

| Répertoire | Contenu prévu |
| --- | --- |
| frontend/ | Interface étudiante |
| services/ | Passerelle et services d’ingestion, de recherche et de génération |
| infrastructure/ | Configuration Docker, PostgreSQL, Qdrant et supervision |
| data/ | Imports locaux, échantillons et données traitées |
| tests/ | Intégration, performance et tolérance aux pannes |
| scripts/ | Scripts de développement |
| docs/ | Conception, suivi, résultats et supports de soutenance |

## PostgreSQL de développement

Le Compose dédié lance PostgreSQL 18.6 sur `127.0.0.1:5432`. Le conteneur `study-wizard-postgres` conserve ses données dans le volume nommé `study-wizard-db_postgres_data`. Les commandes PowerShell suivantes partent de la racine du dépôt.

Sur une nouvelle copie, copier `.env.example` vers `.env` si le fichier local n’existe pas, puis définir `POSTGRES_PASSWORD` dans ce fichier ignoré par Git. Choisir le mot de passe avant le premier démarrage du volume. La passerelle et Alembic construisent leur URL à partir des mêmes variables. Une variable facultative `DATABASE_URL` de forme `postgresql+psycopg://...` remplace ces paramètres pour les clients Python.

```powershell
docker compose --env-file .env -f infrastructure/postgres/compose.yaml up -d --wait
.\.venv\Scripts\python.exe -m pip install -r services/api_gateway/requirements.txt
.\.venv\Scripts\python.exe -m alembic -c services/api_gateway/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m services.api_gateway.app.core.database
.\.venv\Scripts\python.exe -m alembic -c services/api_gateway/alembic.ini current
.\.venv\Scripts\python.exe -m pytest -q services/api_gateway/tests
```

La sonde en ligne de commande exécute `SELECT 1`. `GET /health` indique la disponibilité HTTP de la passerelle, qui démarre indépendamment de PostgreSQL. Les tests d’intégration utilisent le rôle de développement local pour créer une base temporaire de nom unique, y appliquer Alembic puis la retirer.

Pour arrêter PostgreSQL tout en conservant le volume :

```powershell
docker compose --env-file .env -f infrastructure/postgres/compose.yaml stop
```

**Paramètres d’intégration pour Abdelghafor.** Sur un réseau Compose commun, la passerelle utilisera `POSTGRES_HOST=postgres`, `POSTGRES_PORT=5432` et `POSTGRES_DB=the_study_wizard`. Le nom DNS suppose que la passerelle et le service `postgres` partagent ce réseau. En développement sur l’hôte, utiliser `127.0.0.1`. Les identifiants appartiennent à la configuration privée de la passerelle et de PostgreSQL. Les trois services IA communiquent par HTTP et les passages vectoriels résident dans Qdrant.

[État du projet](docs/STATUS.md) · [Feuille de route](docs/ROADMAP.md) · [Architecture](docs/conception/architecture.md)
