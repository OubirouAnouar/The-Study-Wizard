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

La passerelle accepte, conserve et sert les PDF après vérification des droits. Elle appelle Ingestion Service pour indexer ou purger un document. Les confirmations de ces opérations suivent les [contrats interservices](docs/conception/api_contracts.md).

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

### Vérifier les documents dans Swagger

Utiliser les commandes de démarrage ci-dessus et les comptes ADMIN et STUDENT existants. Les routes suivantes ont pour préfixe `/api/v1`. Dans Swagger, ouvrir **Documents PDF**, choisir **Try it out**, puis sélectionner un PDF dans le champ `file`. Les originaux sont conservés sous un UUID dans `data/uploads/`, exclu de Git. La configuration accepte `UPLOAD_DIR`, `PDF_MAX_BYTES` (20 Mio par défaut), `INGESTION_SERVICE_URL` (localhost:8001) et `INGESTION_TIMEOUT_SECONDS` (120 s).

1. **ADMIN** — importer via `POST /university/documents`. Si l’ingestion répond correctement, vérifier 201, UNIVERSITY, ready et un nombre de passages positif. Si elle est arrêtée, vérifier 503, copier `error.document_id`, puis retrouver le guide failed dans `GET /university/documents`.
2. **STUDENT** — changer le jeton dans Authorize. La liste des guides officiels contient seulement les documents prêts. Importer via `POST /me/documents`, puis consulter `GET /me/documents`, `GET /documents/{document_id}` et `GET /documents/{document_id}/file`. Un second étudiant reçoit 404 pour ce PDF personnel. La publication officielle par STUDENT donne 403.
3. **Reprise** — après rétablissement de l’ingestion, appeler `POST /documents/{document_id}/retry` avec le compte autorisé. Le même original et le même identifiant sont réutilisés.
4. **Retrait** — utiliser un PDF de démonstration. STUDENT appelle `DELETE /me/documents/{document_id}` pour son PDF ; ADMIN utilise `DELETE /university/documents/{document_id}` pour un guide. Vérifier immédiatement 404 sur la lecture. Si la purge échoue, conserver l’identifiant et répéter le DELETE après rétablissement. Le code 204 confirme la fin du retrait.

### Démarrer Ingestion Service et Qdrant

Depuis la racine, sous PowerShell, démarrer les deux bases et le service sur la boucle locale. L’image Linux isole les dépendances CPU de la passerelle Windows. Prévoir environ 470 Mo pour les poids FP32 en plus de l’image. Préparer le modèle une fois dans le volume persistant, puis démarrer la passerelle.

```powershell
docker compose --env-file .env -f infrastructure/postgres/compose.yaml up -d --wait
docker compose -f infrastructure/qdrant/compose.yaml up -d --wait
Invoke-RestMethod http://127.0.0.1:6333/readyz
docker compose -f services/ingestion_service/compose.yaml up --build -d
docker compose -f services/ingestion_service/compose.yaml exec -T ingestion python -m services.ingestion_service.app.processors.embeddings
Invoke-RestMethod http://127.0.0.1:8001/health
.\.venv\Scripts\python.exe -m services.api_gateway.app.main
```

`GET /health` sur 8001 indique la disponibilité du processus. `POST /internal/v1/index` reçoit le PDF multipart et les champs `document_id`, `owner_id`, `visibility`. Il confirme le nombre de passages après écriture et comptage exact. `DELETE /internal/v1/documents/{document_id}/chunks` révoque durablement l’identifiant et confirme la purge par 204. Ces routes internes sont réservées à la passerelle. Une image scannée sans couche texte donne 422 avec `PDF_NO_TEXT`.

**Profil commun avec le futur Retrieval Service.** Utiliser `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, révision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, sur CPU. Sentence Transformers effectue le mean pooling du modèle, puis la normalisation L2. Encoder la question avec le même modèle, sans préfixe. La collection `study_wizard_minilm_v1` utilise 384 dimensions et la distance cosinus. Chaque passage appartient à une seule page numérotée à partir de 1. Le découpage par défaut utilise 96 tokens de contenu et un chevauchement de 16, dans la fenêtre du modèle de 128 tokens spéciaux compris. [Fiche du modèle](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)

Le Compose d’ingestion utilise `http://qdrant:6333` sur le réseau Docker de Qdrant. Il accepte les variables `QDRANT_COLLECTION`, `PDF_MAX_BYTES`, `CHUNK_TOKENS`, `CHUNK_OVERLAP` et `EMBEDDING_BATCH_SIZE` (16). Le Compose Qdrant accepte `QDRANT_PORT` pour le port hôte. La collection et ses index keyword sont initialisés au premier traitement. Le volume `model_cache` conserve les poids. Le volume `document_state` conserve les révocations et les verrous par document. Conserver ce volume avec les données Qdrant lors des redémarrages.

### Redémarrer l’installation existante et préparer les captures

Depuis la racine, avec Docker Desktop démarré, ces commandes réutilisent les conteneurs, les poids et les volumes existants. Lancer la dernière commande si la Gateway est arrêtée.

```powershell
docker compose --env-file .env -f infrastructure/postgres/compose.yaml up -d --wait
docker compose -f infrastructure/qdrant/compose.yaml up -d --wait
docker compose -f services/ingestion_service/compose.yaml up -d --no-build
.\.venv\Scripts\python.exe -m services.api_gateway.app.main
```

Pour le rapport, utiliser un PDF de démonstration. Capturer la réponse 201 dans [Swagger Gateway](http://127.0.0.1:8000/docs) avec l’identifiant, `ready` et le nombre de passages. Dans [le dashboard Qdrant](http://127.0.0.1:6333/dashboard), capturer le profil de collection et le payload d’un point de ce même document. Dans [la console Qdrant](http://127.0.0.1:6333/dashboard#/console), capturer son comptage avant et après retrait. La [sonde ingestion](http://127.0.0.1:8001/health) et les résultats Pytest complètent ces captures. Cadrer les réponses pour exclure les jetons et les données étudiantes.

### Vérifier une indexation réelle

1. Dans [Swagger Gateway](http://127.0.0.1:8000/docs), suivre la recette ADMIN ci-dessus avec un PDF de démonstration contenant du texte. Relever le `document_id`, le nombre de passages et l’état `ready`.
2. Dans [la console Qdrant](http://127.0.0.1:6333/dashboard#/console), exécuter la requête ci-dessous avec cet identifiant. Comparer le nombre exact au `chunk_count` de la passerelle. Dans la collection, inspecter un point du document et vérifier la page, le texte, le propriétaire et la visibilité.
3. Avec un jeton STUDENT, vérifier la présence du guide dans la liste officielle. Importer ensuite un PDF personnel et répéter la vérification Qdrant avec son nouvel identifiant. Un autre étudiant reçoit 404 pour cet original.
4. Retirer chaque document avec le compte autorisé. Réexécuter le comptage après chaque réponse 204 et vérifier zéro point pour cet identifiant.

```http
POST /collections/study_wizard_minilm_v1/points/count
{"filter":{"must":[{"key":"document_id","match":{"value":"IDENTIFIANT_DU_DOCUMENT"}}]},"exact":true}
```

Les commandes suivantes vérifient respectivement la Gateway, les erreurs et l’extraction du service, l’index vectoriel réel dans une collection temporaire, puis le parcours HTTP complet avec une base SQL temporaire. La dernière commande exige que l’ingestion soit démarrée sur 8001. Elle lance sa propre passerelle et affiche les durées des deux uploads.

```powershell
.\.venv\Scripts\python.exe -m pytest -q services/api_gateway/tests
docker compose -f services/ingestion_service/compose.yaml exec -T ingestion python -m pytest -q services/ingestion_service/tests/test_ingestion.py
docker compose -f services/ingestion_service/compose.yaml exec -T ingestion python -m pytest -q services/ingestion_service/tests/test_live_vectors.py
.\.venv\Scripts\python.exe -m pytest -qs tests/integration/test_pdf_ingestion.py
```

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
