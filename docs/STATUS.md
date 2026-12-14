# État de The Study Wizard au 14 décembre 2026

**Mission 07 validée techniquement.** Sur `feature/application` au commit `7b6d58f`, un import via la Gateway aboutit à une écriture réelle dans Qdrant. La recette de retrait confirme la purge. La validation du démarrage des quatre microservices ensemble reste ouverte. Le passage à la mission 08.1 reste soumis à la revue du binôme.

## Mission 07.1 — validation finale

PostgreSQL répond à la sonde SQL en révision Alembic `0003 (head)`. Qdrant v1.15.5 est healthy sur 6333. Ingestion Service répond sur 8001 dans le conteneur Linux CPU existant. La Gateway, initialement arrêtée, a redémarré sur 8000 et sa sonde répond `up`. Les images, dépendances et volumes existants ont servi à la recette.

| Suite exécutée | Réussis | Échoués | Durée |
| --- | ---: | ---: | --- |
| Gateway, base PostgreSQL temporaire | 43 | 0 | 16,21 s |
| Ingestion sous Docker, 6 tests d’extraction et d’erreurs, 5 tests avec modèle et Qdrant réel | 11 | 0 | 27,11 s |
| Recette HTTP Gateway → ingestion → Qdrant avec contrôle SQL | 1 | 0 | 12,61 s |
| **Total** | **55** | **0** | |

La suite Docker signale un avertissement de dépréciation dans le client de test Starlette/AnyIO. Aucune correction applicative nécessaire.

- **Réindexation.** Pour chaque visibilité, deux indexations sous le même identifiant donnent deux points pour les pages 1 et 2. Une version réduite donne ensuite un seul point. Deux purges successives laissent zéro point. Après une interruption simulée du second lot, deux points avaient été écrits et la reprise en donne exactement trois. Lors d’un retrait concurrent, l’indexation renvoie 409 et la purge laisse zéro point.
- **Parcours utilisateur.** Une Gateway de recette sur port temporaire a appelé le service d’ingestion sur 8001. Pour le PDF synthétique de 1 014 octets et deux pages, les uploads HTTP complets ont duré **0,746 s en UNIVERSITY** et **0,621 s en PERSONAL**. Chaque réponse 201 confirmait deux passages, concordant avec PostgreSQL (`ready`) et les deux points Qdrant. Le second étudiant a lu le guide (200) et reçu 404 pour le fichier personnel. Les deux retraits ont répondu 204, avec un comptage exact de zéro par identifiant. Le PDF sans texte a donné 422.
- **Données existantes.** La collection applicative indiquait dix points avant la recette HTTP. Après nettoyage des seules données de recette, le comptage exact donne dix points répartis entre deux identifiants UNIVERSITY distincts, cinq chacun. Les essais de réindexation ont utilisé une collection temporaire dédiée.

### Contrat à reprendre en mission 08.1

Utiliser sur CPU `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, révision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, avec mean pooling et normalisation L2. Encoder directement la question. La fenêtre est de 128 tokens spéciaux compris. La collection `study_wizard_minilm_v1` utilise un vecteur dense sans nom de 384 dimensions, distance Cosine, un shard et une réplique. Ses trois index keyword portent sur `document_id`, `visibility` et `owner_id`.

Le payload contient exactement `chunk_id`, `document_id`, `owner_id` (chaînes UUID), `visibility` (UNIVERSITY ou PERSONAL), `page_number` (entier à partir de 1) et `text` (texte du passage). L’ID du point est le même UUID que `chunk_id`, dérivé par UUIDv5 du document et de la paire page/position initiale en tokens. Le vecteur est porté par le point. Pour une citation, conserver `chunk_id`, `document_id` et `page_number`.

Pour `POST /api/v1/search`, la Gateway authentifie le compte, résout en SQL les documents prêts, autorisés et non retirés, puis transmet `{question, requester_id, scope, document_ids}` à `POST /internal/v1/search` sur 8002. Une sélection autorisée vide termine le parcours avant Qdrant. Appliquer les conditions **avant le classement** dans la requête vectorielle. Exiger le bon corpus et un `document_id` dans la liste autorisée. Pour PERSONAL, exiger aussi `owner_id == requester_id`. Pour UNIVERSITY, le propriétaire désigne l’ADMIN déposant. Retourner `{passages: [{chunk_id, document_id, page_number, text, score}]}`. Le seuil de pertinence et le nombre maximal de passages restent à évaluer en 08.1. [Contrats HTTP](conception/api_contracts.md)

## Mission 06 — gestion des documents PDF dans la passerelle

Sur `feature/application`, les neuf routes documentaires couvrent importation, listes, métadonnées, téléchargement, reprise et retrait. ADMIN publie et retire les guides UNIVERSITY. STUDENT lit les guides prêts et gère ses PDF PERSONAL. Le modèle SQL existant suffit, sans migration supplémentaire. PostgreSQL est healthy en révision `0003`, et Alembic ne détecte aucun écart.

Le stockage privé et PostgreSQL conservent l’original et sa provenance si l’ingestion est indisponible. Le client HTTP transmet le fichier multipart, les droits dérivés du compte et l’identifiant de requête. Une confirmation portant le bon document et un nombre de passages positif autorise ready. La reprise garde le même identifiant. Le retrait est validé en SQL avant la purge distante et reste effectif pendant une panne.

**43 tests réussis en 14,71 s**, dont les 32 tests existants. Les tests documentaires utilisent une base PostgreSQL temporaire et un répertoire isolé. Ils vérifient les droits, les homonymes, la validité et la limite du PDF, la cohérence fichiers/SQL, le refus de connexion à un port sans serveur, la reprise, le retrait, une purge à réessayer et une confirmation tardive après révocation. Les confirmations positives du pair sont fournies uniquement par le transport HTTP simulé des tests. Le contrôle des dépendances Python réussit.

À la vérification finale, les trois sondes des pairs locaux indiquent down. La validation d’une indexation et d’une purge réelles reste à effectuer avec Ingestion Service et Qdrant. Les commandes et la [recette Swagger](../README.md#vérifier-les-documents-dans-swagger) permettent de reproduire le parcours.

## Mission 05 — authentification vérifiée

Sur `feature/application`, la passerelle expose l’inscription STUDENT, la connexion commune et le profil protégé. Le nom est obligatoire pour l’inscription. La migration additive `0003 (head)` le laisse facultatif pour les comptes historiques et ceux du script ADMIN. Le script existant reste compatible. Les mots de passe sont hachés avec Argon2. Les JWT signés expirent après 30 minutes par défaut. La clé locale a été générée dans le fichier ignoré `.env`. Les dépendances de rôle relisent le compte courant dans PostgreSQL.

**32 tests réussis en 9,80 s**, dont les 19 tests précédents. Un serveur Uvicorn sur une socket de boucle locale et une base PostgreSQL temporaire ont servi les parcours HTTP réels : inscription 201, connexion ADMIN et STUDENT 200, profil 200. Les tests couvrent également email en double, rejet du rôle fourni à l’inscription, données invalides, mot de passe incorrect, jeton absent, incorrectement signé ou expiré, droits insuffisants et changement de rôle après émission. La panne de base donne 503 sur la connexion et laisse la sonde de vie à 200. Aucun compte de démonstration ni jeton de test n’a été créé dans la base de développement par la validation.

PostgreSQL est healthy. Alembic ne détecte aucun écart entre le modèle et la base de développement après migration. Le contrôle des dépendances Python réussit. Les commandes locales et la procédure Swagger figurent dans le [README](../README.md#démarrer-et-tester-lauthentification). La couverture de cette mission porte sur l’authentification de la passerelle.

## Mission 04.1 — deux rôles et deux corpus

Le modèle de données et les règles d’accès de la passerelle sont adaptés. ADMIN publie les guides UNIVERSITY. STUDENT peut consulter ces guides et ses propres PDF PERSONAL. Chaque conversation appartient directement au compte. Le module est facultatif. Le script local de provisionnement ADMIN utilise Argon2 et une saisie masquée. L’inscription publique STUDENT et la connexion commune sont spécifiées pour l’étape d’authentification.

PostgreSQL confirme `0002 (head)`, la sonde SQL répond `up` et Alembic ne détecte aucune divergence. La base de développement contenait zéro ligne dans chacune des six tables avant et après la migration. Sur une base temporaire, la suite a migré un jeu de données complet depuis 0001, puis vérifié le propriétaire, le document, la conversation et la citation conservés.

**19 tests réussis en 5,86 s** sur la suite complète, dont la migration d’un historique peuplé, le provisionnement ADMIN en base temporaire, la lecture des guides partagés, l’isolement des PDF et conversations, et le retrait officiel. Le conteneur est healthy, pip check réussit et l’empreinte SHA-256 de la migration 0001 est identique avant et après la mission.

La recherche documentaire SQL filtre visibilité, propriétaire, état prêt et retrait. Un ADMIN peut révoquer un document officiel en SQL. Les changements HTTP, payload Qdrant, purge idempotente et vérifications distribuées à réaliser figurent dans les [contrats pour Abdelghafor](conception/api_contracts.md#transmission-à-abdelghafor). La purge réelle dépend de son implémentation par Ingestion Service. Aucune validation de bout en bout avec Qdrant n’est revendiquée.

## Mission 04 — PostgreSQL vérifié sur feature/application

Le conteneur dédié `study-wizard-postgres` est démarré et son contrôle `pg_isready` indique `healthy`. Le serveur rapporte PostgreSQL 18.6. Le port publié est `127.0.0.1:5432` et Docker confirme le montage du volume `study-wizard-db_postgres_data` sur `/var/lib/postgresql`. Cette publication locale sert au développement de la passerelle depuis IntelliJ. Le Compose global reste du ressort du binôme.

La révision Alembic `0001 (head)` a été appliquée à la base dédiée initialement vide. Le catalogue contient `users`, `courses`, `documents`, `conversations`, `messages` et `citations`, ainsi que la table technique `alembic_version`. Inspection réelle des colonnes, clés et index : six clés primaires métier, six clés étrangères, sept contraintes uniques, six contrôles CHECK et quatre index supplémentaires. La comparaison Alembic avec les modèles SQLAlchemy ne propose aucune opération.

Les identifiants opaques de l’API sont représentés par des UUID en SQL. Les colonnes internes de module et de résultat, utilisées dans les clés composées, garantissent qu’une citation appartient au module du document et vise une réponse `answered`. Ces colonnes restent internes. La requête documentaire réutilisable filtre aussi sur le propriétaire du module. Les contrôles d’authentification relèvent de la prochaine étape.

**Résultat de validation : 15 tests réussis en 4,83 s**, dont les huit tests de la mission 03. Les sept nouveaux couvrent connexion et migration, annulation d’une transaction et restitution de la connexion, relations ORM, filtre de propriétaire, rejet de citation interutilisateurs, état d’indexation invalide et base inaccessible. Après les tests, la base de développement contient zéro utilisateur et le catalogue ne contient aucune base temporaire de la suite. La sonde SQL réelle indique `up`. Le contrôle des dépendances Python réussit.

Les commandes de démarrage, arrêt, migration et test ainsi que les paramètres d’intégration destinés à Abdelghafor figurent dans le [README](../README.md). Aucun blocage PostgreSQL observé à la validation. Prochaine étape côté application après revue du binôme : préparer l’inscription et la connexion.

## Mission 03 — initialisation technique de la passerelle

- Python 3.13.16 dans la `.venv` existante. Avant installation, seul pip 26.0.1 était présent. Les versions directes vérifiées figurent dans `services/api_gateway/requirements.txt`. Le contrôle `pip check` réussit.
- Démarrage Uvicorn sur 127.0.0.1:8000. Des requêtes HTTP réelles ont obtenu 200 sur `/`, `/health`, `/docs` et `/openapi.json`. La sonde locale retourne `{"service":"API Gateway","status":"up"}`.
- La configuration charge les variables du processus et le fichier facultatif `.env` à la racine. Les URL des pairs, l’origine du frontend, l’adresse d’écoute et le délai de sonde sont configurables. Les requêtes reçoivent un identifiant de suivi. Les erreurs applicatives suivent l’enveloppe prévue.
- Huit tests Pytest réussis en 0,91 s. Ils couvrent démarrage, routes, CORS, erreurs, configuration et réponses des pairs. Le transport HTTP simulé est limité aux tests de sonde. La sonde réelle a classé les trois pairs locaux `down`. Le futur endpoint authentifié `/api/v1/status` pourra réutiliser cette sonde parallèle.
- Node.js 24.22.1 et npm 11.19.1 disponibles. Client Docker 29.9.2 détecté, moteur Linux Docker Desktop injoignable. PostgreSQL refuse la connexion TCP sur 127.0.0.1:5432 (10061). Les commandes psql et pg_isready sont absentes du PATH.
- Prochaine étape côté application : rendre une instance PostgreSQL accessible, puis valider une connexion SQLAlchemy avec Psycopg 3 via une URL locale de forme `postgresql+psycopg://<utilisateur>:<mot_de_passe>@localhost:5432/<base>`. En Compose, le nom du service remplacera localhost. Les identifiants réels resteront hors dépôt. Les autres services relèvent du collaborateur.

Depuis la racine du dépôt, sous PowerShell :

```powershell
.\.venv\Scripts\python.exe -m services.api_gateway.app.main
```

Les commandes de test et de vérification des pairs peuvent être lancées séparément :

```powershell
.\.venv\Scripts\python.exe -m pytest -q services/api_gateway/tests
.\.venv\Scripts\python.exe -m services.api_gateway.app.clients.health
```

## Travaux réalisés

- Mission 01 : arborescence et fichiers de suivi créés. L’interpréteur de la `.venv` avait été vérifié en Python 3.13.16 et les exclusions Git avaient été contrôlées sur 15 chemins.
- Mission 02 : besoins et priorités du MVP, responsabilités, modèle des données, contrats publics et internes et analyse des pannes rédigés.
- Six sources PlantUML rédigées pour les vues d’architecture, d’usage, de déploiement, d’import, de question-réponse et de données.
- [Chapitre 3](report/chapitre_03_conception.md) préparé en douze sections avec renvois aux figures.

## Décisions décrites pour la V1

Les quatre services communiquent par REST synchrone. Le frontend utilise uniquement l’API Gateway. Le PDF voyage en multipart et les métadonnées en JSON pour les requêtes sans fichier. La passerelle possède l’accès SQL et le volume PDF. L’ingestion écrit les points Qdrant et le retrieval les recherche dans le périmètre autorisé. Seuls les documents confirmés prêts sont interrogeables.

Les deux services vectoriels doivent utiliser le même profil. La génération retourne des identifiants de passages contrôlés. La passerelle construit les citations document/page depuis le contexte et enregistre le tour de conversation en transaction.

## Vérifications de la mission 02

La revue a suivi l’import et le chat entre les contrats, les séquences, le modèle et les cas de panne. Le contrôle statique a vérifié les six sources, les alias utilisés dans les relations, les fragments des séquences, les routes illustrées, les ports et les six références du chapitre. Les huit exemples JSON ont été analysés. La question, les passages et la citation de l’exemple conservent leurs identifiants et leur page d’un service à l’autre.

Aucun moteur PlantUML exécutable ni JAR de rendu n’a été trouvé dans le PATH ou les emplacements locaux examinés. La validation par le moteur, l’inspection visuelle et les douze exports SVG/PNG restent en attente. Un moteur local utilisable, avec son moteur de mise en page si nécessaire, est le prérequis. Les contrôles effectués sont documentaires. Aucun test applicatif ni mesure de performance n’a été réalisé.

## Points de conception consignés à l’issue de la mission 02

1. **Prochaine action :** le binôme relit [l’architecture](conception/architecture.md), [les contrats](conception/api_contracts.md) et les six vues. Confirmer le périmètre proposé du MVP, le volume PDF géré par la passerelle, les états d’import et la politique de reprise. L’utilisateur décide du passage à l’étape suivante.
2. Choisir le modèle d’embedding et sa révision, la dimension, la normalisation, la métrique, la taille des passages, le seuil de pertinence et le nombre maximal de résultats.
3. Choisir le fournisseur et le modèle LLM de démonstration. En mode distant, valider l’envoi d’extraits des supports au fournisseur.
4. Fixer les limites d’import, les budgets de temps, les règles de mot de passe et la durée des jetons. Les budgets de performance devront ensuite être confrontés aux mesures.
5. Dès qu’un moteur PlantUML sera disponible, rendre les six sources, examiner la lisibilité des figures et joindre les exports au rapport.
