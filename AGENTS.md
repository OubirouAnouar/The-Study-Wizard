# Consignes de développement de The Study Wizard

The Study Wizard est un projet universitaire de Master Data Analytics & AI pour le module Distributed & Decentralized Systems. Le binôme conçoit un assistant RAG qui répond à partir des PDF de cours et cite les pages utilisées.

## Frontières des services

Conserver quatre microservices exécutables et déployables indépendamment. Toute transformation en application monolithique est interdite. Le frontend utilise uniquement le Gateway. Les échanges interservices utilisent des contrats REST sur HTTP. Chaque service possède ses dépendances et sa configuration. Éviter tout import du code interne d’un autre service.

| Service | Port | Responsabilité |
| --- | --- | --- |
| API Gateway | 8000 | Gérer comptes, documents et conversations, orchestrer les appels et traiter délais et indisponibilités |
| Ingestion Service | 8001 | Recevoir les PDF, extraire le texte, découper, vectoriser et écrire les passages dans Qdrant avec leur provenance |
| Retrieval Service | 8002 | Vectoriser la question et rechercher les passages dans le corpus demandé et les documents autorisés, en filtrant PERSONAL par propriétaire |
| Generation Service | 8003 | Construire le prompt, appeler le LLM, associer les citations aux passages et signaler les pannes du fournisseur |

Une connexion commune dessert ADMIN et STUDENT. La passerelle fixe le rôle STUDENT à l’inscription. Les documents UNIVERSITY sont déposés par un ADMIN et accessibles aux étudiants authentifiés. Les documents PERSONAL et les conversations restent privés. Un retrait est effectif en SQL avant la purge Qdrant.

## Technologies et conventions

Utiliser Python et FastAPI pour les services, React et Tailwind CSS pour le frontend, PyMuPDF pour les PDF, Sentence Transformers pour les embeddings, Qdrant pour la recherche et PostgreSQL pour les données relationnelles. Prévoir Docker Compose, PlantUML, Pytest, Locust, Git et GitHub. Le choix du fournisseur LLM reste à valider.

Nommer les modules Python en `snake_case`. Séparer les schémas HTTP, les traitements et les accès aux données dans le service concerné. Maintenir les contrats dans `docs/conception/api_contracts.md`. Préserver la référence au document et à la page tout au long du parcours RAG. Garder les secrets et les données étudiantes hors de Git.

Avant chaque changement d’étape, vérifier le livrable de la feuille de route, consigner le résultat et les points ouverts dans `docs/STATUS.md`, puis faire valider l’étape par le binôme. Une arborescence créée ne valide pas la conception.
