# The Study Wizard

*A Distributed RAG-Based Assistant for University Course Materials* est le projet n° 5 du module Distributed & Decentralized Systems, réalisé en binôme en Master Data Analytics & AI.

The Study Wizard permet de questionner deux corpus distincts : les guides officiels publiés par l’université et les PDF personnels du compte étudiant. Chaque réponse documentaire renvoie au fichier et à la page utilisés.

## Démonstration intégrée

Depuis la racine, utiliser Docker Desktop ou Docker Engine avec Compose v2 récent (prise en charge de `additional_contexts`) et Python 3. Sur une autre machine, cloner le dépôt, sélectionner la branche intégrée puis exécuter :

```sh
python scripts/prepare_demo.py config
```

Renseigner `LLM_API_KEY` dans le fichier local `.env`. Le script prépare des secrets PostgreSQL et JWT propres à la démonstration. Le premier build CPU et le téléchargement du MiniLM nécessitent Internet et plusieurs Go d’espace disque. Groq requiert Internet à chaque génération.

```sh
docker volume create study-wizard-ingestion_model_cache
docker compose up -d --build --wait
python scripts/prepare_demo.py accounts
docker compose ps
```

Sur le poste de soutenance déjà construit, utiliser `docker compose up -d --no-build --wait`. L’application s’ouvre sur [localhost:8080](http://localhost:8080), Swagger sur [localhost:8100/docs](http://localhost:8100/docs). Nginx transmet les appels API sur la même origine. Le développement séparé conserve le port 8000. Pour arrêter la démonstration, `docker compose stop` préserve tous les volumes. Les données du projet Compose final sont isolées du corpus de développement. Le cache MiniLM peut être réutilisé d’une installation locale existante.

Le parcours vidéo et les PDF synthétiques sont dans [DEMO.md](docs/DEMO.md). Les résultats datés figurent dans [STATUS.md](docs/STATUS.md).

## Fonctionnement

Le frontend React utilise Vite et les styles CSS réalisés par Abdelghafor. Il communique avec l’API Gateway. À l’import, l’ingestion extrait le texte avec PyMuPDF, le découpe par page et indexe les embeddings Sentence Transformers dans Qdrant. La recherche retrouve les passages autorisés. Le service de génération accepte ce contexte et dispose d’un client Groq configurable. La Gateway orchestre le chat et conserve les conversations privées avec leurs citations dans PostgreSQL.

Les quatre services FastAPI communiquent par HTTP. PostgreSQL conserve les données relationnelles. Le dépôt contient les contrats REST, les sources PlantUML et les suites Pytest.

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

### Démarrer et tester la recherche sémantique

Depuis la racine, utiliser PostgreSQL, Qdrant et le cache du modèle préparés en mission 07. Le build du retrieval réutilise les bibliothèques CPU de l’image locale d’ingestion. Le nouvel exécutable ne contient aucun import interservice. Sur un hôte sans cette image, la variable de build `RETRIEVAL_PYTHON_RUNTIME=python:3.13-slim-bookworm` permet une installation indépendante. Le cache du modèle est monté en lecture seule.

```powershell
docker compose --env-file .env -f infrastructure/postgres/compose.yaml up -d --wait
docker compose -f infrastructure/qdrant/compose.yaml up -d --wait
docker compose -f services/ingestion_service/compose.yaml up -d --no-build
docker compose -f services/retrieval_service/compose.yaml up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8002/health
.\.venv\Scripts\python.exe -m services.api_gateway.app.main
```

Pour les démarrages suivants, remplacer `--build` par `--no-build`. Dans un autre terminal, exécuter les suites avec les services démarrés.

```powershell
docker compose -f services/retrieval_service/compose.yaml exec -T retrieval python -m pytest -qs services/retrieval_service/tests
.\.venv\Scripts\python.exe -m pytest -qs tests/integration/test_pdf_ingestion.py
```

Dans [Swagger Gateway](http://127.0.0.1:8000/docs), autoriser un JWT STUDENT. Pour reproduire l’exemple, importer un PDF personnel dont la première page contient « La bibliotheque ouvre a neuf heures le lundi matin. ». Envoyer ce corps à `POST /api/v1/search`. Pour limiter la recherche à cet import, ajouter `document_ids` avec son UUID dans un tableau.

```json
{"scope":"PERSONAL","question":"A quelle heure ouvre la bibliotheque le lundi ?"}
```

La passerelle transmet l’identité vérifiée et les documents autorisés au [service interne](http://127.0.0.1:8002/docs). La requête Qdrant applique la sélection et la visibilité avant le classement, ainsi que le propriétaire pour PERSONAL. La Gateway revérifie les documents retournés en SQL. Le port 8002 est publié sur la boucle locale pour la recette et son endpoint interne accepte l’identité transmise par son appelant. Réserver cet accès à la passerelle sur le réseau de déploiement. Le navigateur utilise exclusivement le port 8000.

Le service limite la réponse avec `SEARCH_TOP_K` (5, configurable de 1 à 20) et `SEARCH_MIN_SCORE` (0,40 par défaut). Le délai Qdrant est réglable par `QDRANT_TIMEOUT_SECONDS` (8 s) et le budget HTTP côté Gateway par `RETRIEVAL_TIMEOUT_SECONDS` (60 s). Chaque passage contient le texte, le score, la page et les UUID du passage et du document. Une liste vide termine la recherche. [Résultats mesurés et exemple de réponse](docs/STATUS.md#mission-081--retrieval-service)

### Démarrer et tester Generation Service

Le service FastAPI sur 8003 appelle un fournisseur Chat Completions compatible OpenAI. Le modèle distant sélectionné est `openai/gpt-oss-20b` sur Groq. Son mode JSON permet de séparer le texte de chaque affirmation des références que le service doit vérifier. [Fiche du modèle Groq](https://console.groq.com/docs/model/openai/gpt-oss-20b)

Depuis la racine, renseigner `LLM_API_KEY` dans le fichier local ignoré `.env` pour utiliser le fournisseur. Les autres paramètres sont `LLM_BASE_URL` (https://api.groq.com/openai/v1), `LLM_MODEL`, `LLM_TIMEOUT` (30 secondes), `LLM_MAX_TOKENS` (1 536 tokens de complétion) et `LLM_TEMPERATURE` (0,2). Après un changement de configuration, relancer le Compose. La clé reste dans l’environnement du seul service de génération.

```powershell
docker compose --env-file .env -f services/generation_service/compose.yaml up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8003/health
docker build --target tests -t study-wizard-generation-tests services/generation_service
docker run --rm --network none study-wizard-generation-tests
```

Dans [Swagger Generation](http://127.0.0.1:8003/docs), utiliser `POST /internal/v1/generate` avec ce contexte **fictif**. En utilisation réelle, la Gateway doit autoriser le corpus avant l’envoi. La question et le texte des extraits sélectionnés peuvent quitter la machine. Utiliser des données autorisées pour ce transfert. Les UUID, propriétaires, pages, scores, PDF complets, JWT et historiques restent hors de la requête fournisseur.

```json
{"question":"À quelle heure ouvre la bibliothèque le lundi ?","passages":[{"chunk_id":"11111111-1111-4111-8111-111111111111","document_id":"22222222-2222-4222-8222-222222222222","page_number":1,"text":"La bibliothèque ouvre à neuf heures le lundi matin.","score":0.75}]}
```

**Exemple de format attendu, illustratif.**

```json
{"answer":"La bibliothèque ouvre à 9 heures le lundi matin. [1]","cited_chunk_ids":["11111111-1111-4111-8111-111111111111"]}
```

Pour la recette distante, démarrer les dépendances des missions 07 et 08.1 et configurer la clé dans Generation Service. Cette commande crée un PDF synthétique dans une base de recette, le recherche via la Gateway, transmet son unique passage au service 8003, mesure la durée et vérifie la citation. Le PDF de test est retiré à la fin. Avec `missing-key` comme mode, la même recette vérifie le refus 503 sur une installation dépourvue de clé.

```powershell
$env:GENERATION_RECIPE = 'provider'
.\.venv\Scripts\python.exe -m pytest -qs --tb=short tests/integration/test_generation_recipe.py
Remove-Item Env:GENERATION_RECIPE
```

Le prompt sépare les règles système des extraits non fiables. L’application contrôle l’existence des références et construit les marqueurs elle-même. Une citation valide assure la traçabilité vers le passage. L’exactitude de l’affirmation et la résistance du modèle aux consignes incluses dans les PDF doivent aussi être évaluées sur des générations réelles.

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

## Démonstration du chat dans Swagger

Depuis la racine du dépôt, avec la configuration locale, la venv et les images de développement existantes, démarrer la pile sous PowerShell. La dernière commande lance la Gateway au premier plan sur le port 8000.

```powershell
docker compose --env-file .env -f infrastructure/postgres/compose.yaml up -d --wait
docker compose -f infrastructure/qdrant/compose.yaml up -d --wait
docker compose -f services/ingestion_service/compose.yaml up -d --no-build
docker compose -f services/retrieval_service/compose.yaml up -d --no-build --wait
docker compose --env-file .env -f services/generation_service/compose.yaml up -d --no-build --wait
.\.venv\Scripts\python.exe -m alembic -c services/api_gateway/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m services.api_gateway.app.main
```

1. Ouvrir [Swagger Gateway](http://127.0.0.1:8000/docs). Créer un étudiant si nécessaire avec `POST /api/v1/auth/register`, se connecter avec `POST /api/v1/auth/login`, puis saisir son `access_token` dans **Authorize → BearerJWT**.
2. Importer via `POST /api/v1/me/documents` un PDF fictif dont la première page indique « La bibliothèque ouvre à neuf heures le lundi matin. ». Vérifier `status: "ready"` et copier le `document_id`.
3. Créer une conversation avec `POST /api/v1/conversations` et `{"title":"Horaires de la bibliothèque"}`. Copier le `conversation_id`.
4. Dans `POST /api/v1/conversations/{conversation_id}/messages`, saisir cet identifiant et envoyer le JSON ci-dessous avec l’UUID du PDF. La réponse 201 contient la question, la réponse et ses citations. Pour une démonstration UNIVERSITY, utiliser un guide fictif publié par ADMIN, conserver le JWT étudiant et changer le corpus et l’UUID.
5. Relire le tour avec `GET /api/v1/conversations/{conversation_id}/messages`. Le marqueur `[1]` correspond à `citations[0]`. Ouvrir le PDF via `GET /api/v1/documents/{document_id}/file` avec le JWT et afficher `page_number`. Une source retirée porte `available: false`.
6. Vérifier la liste avec `GET /api/v1/conversations`. Un deuxième étudiant reçoit 404 pour l’historique du premier. Revenir au compte propriétaire pour supprimer la conversation avec `DELETE /api/v1/conversations/{conversation_id}`, puis retirer le PDF fictif avec la route documentaire du corpus.

```json
{"question":"À quelle heure ouvre la bibliothèque le lundi ?","scope":"PERSONAL","document_ids":["11111111-1111-4111-8111-111111111111"]}
```

Chaque question est autonome. Groq reçoit la question et les extraits nécessaires. L’historique reste dans PostgreSQL. Pour rejouer la recette sur des PDF synthétiques avec une Gateway HTTP sur port libre et une base PostgreSQL temporaire, exécuter les commandes suivantes.

```powershell
$env:GENERATION_RECIPE = 'provider'
.\.venv\Scripts\python.exe -m pytest -qs tests/integration/test_chat_recipe.py
```

## Rotation des identifiants locaux

La démonstration utilise `FINAL_DB_PASSWORD` et `FINAL_JWT_SECRET` générés indépendamment des anciens identifiants de développement. Les identifiants des comptes dans `.env.demo-accounts` restent privés. Sur l’ancienne pile locale, le script suivant change le mot de passe du rôle avec libpq, vérifie une nouvelle connexion SQL et le rejet de l’ancien mot de passe, puis remplace atomiquement la configuration locale. La rotation de JWT invalide les anciennes sessions au redémarrage de la Gateway. Conserver le volume PostgreSQL existant.

```powershell
.\.venv\Scripts\python.exe scripts/rotate_dev_credentials.py
docker compose --env-file .env -f infrastructure/postgres/compose.yaml up -d --wait
.\.venv\Scripts\python.exe -m services.api_gateway.app.core.database
```

Redémarrer ensuite la Gateway de développement sur 8000. Si une interruption brutale laisse `.env.rotation-pending`, conserver ce fichier privé et vérifier lequel des deux jeux de paramètres ouvre une connexion avant de reprendre. Si une URL SQL externe remplace les paramètres locaux, effectuer la rotation auprès de cette base et mettre à jour sa configuration privée. La commande interactive `\password` de psql évite d’écrire un mot de passe en clair dans l’historique de commandes. [Documentation PostgreSQL](https://www.postgresql.org/docs/18/sql-alterrole.html)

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
