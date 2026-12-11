# État de The Study Wizard au 11 décembre 2026

**Phase 10–20 % en cours.** L’initialisation technique de l’API Gateway est vérifiée sur `feature/application`. La validation des quatre services ensemble reste à réaliser par le binôme.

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
