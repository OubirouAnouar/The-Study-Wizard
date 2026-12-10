# Architecture distribuée de The Study Wizard

**Décision de conception V1, soumise à validation.** Un import transforme un PDF en passages consultables. Une question parcourt ces passages dans le périmètre d’un seul étudiant et d’un seul module. L’API Gateway détermine ce périmètre avant tout appel IA.

| Composant | Responsabilité et données | Interfaces prévues |
| --- | --- | --- |
| Frontend | Interface React et Tailwind CSS exécutée dans le navigateur. Présente les modules, le chat, les citations et l’état des services. | Appelle uniquement l’API Gateway pour les données applicatives. |
| API Gateway · 8000 | Authentification, autorisations, gestion des modules, documents et conversations, conservation des PDF, orchestration et traduction des erreurs. | REST public, clients REST des trois services, SQL vers PostgreSQL. |
| Ingestion Service · 8001 | Ouvre les octets reçus avec PyMuPDF, extrait le texte page par page, découpe et encode avec Sentence Transformers. Indexe les passages et confirme le nombre écrit. | Reçoit le PDF en multipart, écrit les points dans Qdrant par HTTP. |
| Retrieval Service · 8002 | Encode la question, cherche les passages pertinents et retourne texte, score et provenance. | Reçoit la question et le périmètre en JSON, lit Qdrant par HTTP. |
| Generation Service · 8003 | Construit le prompt, traite les extraits comme du contenu documentaire et vérifie les références de la réponse structurée du LLM. | Reçoit le contexte en JSON. Un adaptateur appelle le fournisseur configuré par HTTP(S). |
| PostgreSQL | Référence pour les propriétaires, autorisations, états des documents, conversations, messages et citations. | Seule l’API Gateway possède un accès applicatif. |
| Qdrant | Index dérivé contenant vecteurs, texte, identifiants de filtrage et pages. | Écriture par Ingestion Service, recherche par Retrieval Service. |
| Fournisseur LLM | Produit un texte et des identifiants de passages candidats. | Ollama local ou API distante, accessible par Generation Service. |

## Flux et cohérence

1. **Import synchrone.** La passerelle contrôle le propriétaire du module, la taille, le type et la signature du fichier. Elle réserve un identifiant et inscrit le document en état `indexing`. Elle écrit le PDF sur son volume sous une clé interne, puis transmet ses octets et identifiants à Ingestion Service. Seule la confirmation de toutes les écritures dans Qdrant autorise le passage à `ready`. La réponse HTTP de succès suit la validation SQL.
2. **Recherche.** La passerelle résout les identifiants autorisés en SQL. La liste envoyée au retrieval contient uniquement les documents `ready` du module. Une sélection explicite hors périmètre est rejetée. Une liste autorisée vide termine la recherche sans accès vectoriel. Retrieval Service applique simultanément les filtres utilisateur, module et liste de documents, puis le seuil de pertinence.
3. **Réponse.** Sans passage pertinent, la passerelle conserve un tour avec le statut `no_context`. Sinon, Generation Service exige des références appartenant aux passages fournis. La passerelle résout chaque citation vers le document et la page du contexte autorisé, puis écrit le tour complet en transaction. L’étudiant peut ouvrir le PDF au numéro de page indiqué.
4. **Isolation des défaillances.** Les appels sont synchrones, avec une échéance globale et des budgets internes décroissants. L’import dispose d’un budget distinct et plus long que la recherche. Une écriture partielle reste exclue des recherches. La politique de reprise figure dans [l’analyse des pannes](failure_analysis.md).

## Déploiement prévu

Compose décrit quatre applications FastAPI autonomes, avec points d’entrée, configuration et dépendances propres. Le navigateur charge les fichiers du Frontend depuis son conteneur web. Pour la démonstration locale, seuls le frontend (8080 vers 80) et la passerelle (8000) publient un port sur la boucle locale de l’hôte. Les ports 8001–8003, 5432, 6333 et, en mode local, 11434 sont internes. Les PDF, les données SQL et les points Qdrant résident sur trois volumes persistants distincts. Le choix du LLM se fait par configuration du service de génération. En mode distant, les passages transmis quittent l’hôte, ce choix devra être validé pour les supports utilisés.

Les services peuvent aussi démarrer séparément avec des URL configurées. Aucun import Python entre services. L’ingestion et la recherche partagent un contrat de collection (modèle, révision, dimension, normalisation et métrique). Un changement incompatible implique une nouvelle collection, une réindexation depuis les PDF et une bascule coordonnée.

[Vue globale](diagrams/source/architecture.puml) · [Déploiement](diagrams/source/deployment.puml) · [Contrats HTTP](api_contracts.md)
