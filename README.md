# The Study Wizard

*A Distributed RAG-Based Assistant for University Course Materials* est le projet n° 5 du module Distributed & Decentralized Systems, réalisé en binôme en Master Data Analytics & AI.

Retrouver le passage qui justifie une réponse devient difficile lorsque les supports d’un module sont répartis sur plusieurs PDF. The Study Wizard doit permettre à un étudiant de classer ses documents par module, de les importer et de poser des questions. Chaque réponse fondée sur les cours devra renvoyer au document et à la page correspondants.

## Fonctionnement prévu

Le frontend React et Tailwind CSS communiquera avec l’API Gateway. À l’import, le service d’ingestion extraira le texte avec PyMuPDF, le découpera par passages et indexera leurs embeddings dans Qdrant avec Sentence Transformers. Lors d’une question, le service de recherche retrouvera les passages autorisés et le service de génération les transmettra au LLM. Le choix entre Ollama et une API externe reste ouvert.

Les quatre services Python et FastAPI communiqueront par HTTP. PostgreSQL conservera les données relationnelles. Le déploiement prévu utilise Docker Compose. Le binôme utilisera PlantUML pour la conception, Pytest et Locust pour les tests, puis Git et GitHub pour le versionnement.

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

Le dépôt est au stade du cadrage. La prochaine revue porte sur les responsabilités des composants et leurs communications. [État du projet](docs/STATUS.md) · [Feuille de route](docs/ROADMAP.md) · [Cadrage architectural](docs/conception/architecture.md)
