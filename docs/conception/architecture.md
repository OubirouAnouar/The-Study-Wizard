# Architecture distribuée

| Composant | Responsabilité et interfaces |
| --- | --- |
| Frontend React, Vite et CSS | Connexion commune, publication des guides pour ADMIN, chat et PDF personnels pour STUDENT. Seule l’API Gateway reçoit ses requêtes métier. |
| API Gateway · 8000 | Vérifie le compte, applique les droits, conserve les PDF et l’historique, orchestre l’indexation, la recherche, la génération et les retraits. Seul client applicatif de PostgreSQL. |
| Ingestion Service · 8001 | Reçoit les PDF en multipart, extrait avec PyMuPDF, découpe par page, encode et écrit dans Qdrant. Supprime les points par document sur ordre interne de la passerelle. |
| Retrieval Service · 8002 | Encode la question avec le même profil que l’ingestion et recherche dans la liste autorisée en appliquant les filtres de visibilité et de propriétaire. |
| Generation Service · 8003 | Construit le prompt avec les passages reçus, appelle le LLM configurable et contrôle les identifiants cités. |
| PostgreSQL, volume PDF et Qdrant | Conservent respectivement les droits et données relationnelles, les originaux et les passages vectorisés. |

## Parcours

À l’import, la route et le rôle déterminent la visibilité. La passerelle enregistre le déposant vérifié et réserve le document en indexing. Elle confirme ready après écriture de tous les passages. Pendant une question, la passerelle vérifie le propriétaire de la conversation et résout les documents autorisés en SQL. Retrieval Service filtre ces identifiants dans le corpus demandé. La passerelle revalide les sources à réception et avant publication du tour pour couvrir un retrait concurrent. Elle rejette toute réponse fondée sur un passage révoqué. La génération conserve son contrat de références aux passages fournis.

Pour un retrait officiel, la passerelle valide ADMIN et inscrit deleted_at en transaction avant l’appel de purge. Aucun nouvel indexage ne doit réactiver un document retiré. La purge et les écritures d’index pour un même document doivent être ordonnées, y compris en cas de timeout ou de relance. Le contrat interne précise le comportement attendu.

## Déploiement et exploitation

Le Compose racine déploie sept conteneurs. Nginx sert React sur 8080 et transmet `/api/` à `gateway:8000`. Swagger utilise le port hôte 8100. Les trois pairs FastAPI, PostgreSQL et Qdrant restent sur le réseau Docker. Seul Generation contacte Groq. Les données de démonstration disposent de volumes distincts du développement. Ingestion et Retrieval réutilisent le même cache CPU MiniLM, avec une révision fixe et 384 dimensions. Le déploiement intégré limite la publication de ports au frontend et à la passerelle. Le Compose PostgreSQL de développement publie aussi son port sur la boucle locale pour IntelliJ. La Gateway applique Alembic au démarrage et propage un identifiant de requête aux pairs. [Architecture](diagrams/source/architecture.puml) · [Déploiement](diagrams/source/deployment.puml) · [Pannes](failure_analysis.md)
