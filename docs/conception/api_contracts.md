# Contrats HTTP prévus pour la V1

Les routes ci-dessous constituent la proposition de contrat. Les exemples sont fictifs. En développement, le frontend utilise la Gateway sur 8000. Dans le Compose racine, il appelle `/api/v1` sur sa propre origine via Nginx. Swagger utilise le port hôte 8100. Les services internes acceptent les appels de la passerelle sur le réseau de service. Les routes applicatives sont versionnées. Chaque appel propage un identifiant de requête dans `X-Request-ID`.

## Conventions

Les paramètres entre accolades sont des identifiants de chemin obligatoires. Sauf indication, les tables décrivent tous les champs obligatoires, les échanges utilisent JSON et les lectures ont un corps de requête vide. Les tableaux conservent le type de leurs éléments même lorsqu’ils sont vides. Les identifiants sont des chaînes, les pages et positions des entiers à partir de 1. Un champ marqué `?` est facultatif. Les requêtes publiques de données portent `Authorization: Bearer <jeton>`. L’inscription, la connexion et la sonde de vie sont accessibles sans jeton. Le backend déduit le rôle et l’identité du compte. Les routes publiques rejettent tout champ role, owner_id ou user_id fourni dans la requête (422).

| Type de réponse | Champs JSON |
| --- | --- |
| User | user_id, name (texte ou null pour un compte sans nom renseigné), email, role (ADMIN ou STUDENT) |
| Document | document_id, visibility, filename, status (indexing, ready ou failed), chunk_count (entier, 0 avant confirmation), error_code (chaîne ou null) |
| Conversation | conversation_id, title, created_at (date UTC au format ISO 8601) |
| Passage | chunk_id (UUID), document_id, page_number, text, score (nombre) |
| Citation | chunk_id, document_id, page_number, available (booléen), filename et passage (texte ou null) |
| Message | message_id, position, role, text, outcome (answered, no_context ou null pour la question), citations (tableau de Citation) |
| Tour | conversation_id, messages (question puis réponse, au format Message) |
| Vie | service (nom du composant), status (up) |

## API publique · API Gateway

La passerelle expose aussi une route technique publique à la racine. `GET /` accepte une requête sans corps ni jeton et retourne HTTP 200 avec `{"service":"API Gateway","docs":"/docs","health":"/health"}`. Les liens désignent Swagger UI et la sonde de vie. Le schéma OpenAPI est disponible sur `/openapi.json`.

Préfixe `/api/v1` pour toutes les lignes de cette table. Les codes spécifiques complètent les erreurs communes ci-dessous. Une liste est renvoyée dans une enveloppe `items`. Les champs de texte fournis doivent être non vides après suppression des espaces de début et de fin.

| Méthode et chemin | Paramètres et corps de requête | Succès et réponse | Échecs spécifiques |
| --- | --- | --- | --- |
| POST /auth/register | Sans jeton, {name, email, password}. Nom de 1 à 120 caractères après nettoyage, mot de passe de 12 à 1024 caractères, email normalisé en minuscules | 201 User, role=STUDENT | 409 email déjà utilisé, 422 champs invalides, 503 PostgreSQL indisponible |
| POST /auth/login | Sans jeton, {email, password}, formulaire commun | 200 {access_token, token_type: "Bearer", expires_in, role}. Durée en secondes, 1800 par défaut | 401 identifiants invalides, 422 requête invalide, 503 base ou signature indisponible |
| GET /auth/me | Authorization: Bearer, aucun corps | 200 User du compte courant, rôle relu dans PostgreSQL | 401 jeton absent, invalide, expiré ou compte inconnu, 503 base indisponible |
| POST /university/documents | ADMIN, multipart file | 201 Document UNIVERSITY prêt | 403 rôle, 413 taille, 415 type, 422 PDF, 503/504 index |
| GET /university/documents | ADMIN ou STUDENT | 200 {items: Document[]}. ADMIN voit les états d’indexation, STUDENT les guides prêts. Documents retirés exclus. | 401, 503 SQL |
| DELETE /university/documents/{document_id} | ADMIN, sans corps | 204 après révocation et confirmation de purge, y compris si déjà purgé | 403 rôle, 404 absent ou personnel, 503/504 purge à reprendre |
| POST /me/documents | STUDENT, multipart file | 201 Document PERSONAL prêt | 403 rôle, 413, 415, 422, 503/504 |
| GET /me/documents | STUDENT | 200 {items: Document[]} personnels du propriétaire avec leur état | 403, 503 |
| DELETE /me/documents/{document_id} | STUDENT propriétaire, sans corps | 204 après révocation SQL, purge confirmée et effacement local | 403 rôle, 404 document inaccessible, 502/503/504 purge à reprendre |
| GET /documents/{document_id} | Compte autorisé, sans corps | 200 Document, mêmes règles de visibilité que les listes | 404 absent, retiré ou inaccessible |
| POST /documents/{document_id}/retry | ADMIN pour UNIVERSITY ou STUDENT propriétaire pour PERSONAL, sans corps | 200 Document prêt après confirmation sur le même identifiant | 404 inaccessible, 409 prêt ou tentative active, 502 confirmation invalide, 503/504 dépendance |
| GET /documents/{document_id}/file | Compte autorisé, sans corps | 200 application/pdf. STUDENT accède aux guides prêts et à ses propres originaux disponibles. ADMIN accède aux originaux officiels. | 404 absent, retiré ou inaccessible, 409 original indisponible, 503 stockage |
| POST /search | STUDENT, {question, scope, document_ids?} | 200 {passages: Passage[]} | 403 rôle, 404 sélection inaccessible, 409 sélection non prête, 422 scope invalide, 503/504 |
| POST /conversations | STUDENT, {title} | 201 Conversation privée | 403, 422 |
| GET /conversations | STUDENT | 200 {items: Conversation[]} du compte | 403, 503 |
| GET /conversations/{conversation_id} | STUDENT propriétaire | 200 Conversation | 403 rôle, 404 conversation inaccessible |
| DELETE /conversations/{conversation_id} | STUDENT propriétaire, sans corps | 204 après suppression transactionnelle des citations, messages et conversation | 403 rôle, 404 conversation inaccessible |
| GET /conversations/{conversation_id}/messages | STUDENT propriétaire | 200 {items: Message[]} par position croissante | 403 rôle, 404 conversation inaccessible |
| POST /conversations/{conversation_id}/messages | STUDENT propriétaire, {question, scope, document_ids?} | 201 Tour avec citations ou no_context | 403, 404, 409, 422, 502 réponse invalide, 503/504 |
| GET /status | Jeton, aucun paramètre | 200 {status, services} | 401 |

Le titre comporte 1 à 200 caractères. La liste des conversations est triée par création décroissante et l’historique par position croissante. Le tour renvoie exactement deux messages. Le marqueur `[n]` désigne `citations[n-1]`. Le client peut afficher le nom, la page et l’extrait directement. Si `available` vaut false, afficher « source retirée » et désactiver l’ouverture. Le nom et l’extrait sont alors null. Une ancienne citation peut avoir un extrait null. La suppression d’une conversation conserve les documents du corpus.

Chaque question est indépendante. La Gateway transmet les passages autorisés au service de génération. Seuls la question, les références numériques et les extraits nécessaires sont envoyés à Groq. Un échec amont ou SQL annule le tour. Une citation inconnue, dupliquée ou incohérente avec les marqueurs entraîne 502. Une indisponibilité ou un quota épuisé entraîne 503, un délai dépassé 504. Le délai Gateway pour la génération est configurable avec `GENERATION_TIMEOUT_SECONDS` (45 s par défaut). Après une interruption réseau, relire l’historique avant de proposer une nouvelle soumission.

Le scope obligatoire d’une question est UNIVERSITY ou PERSONAL. L’absence de document_ids sélectionne tous les documents prêts et non retirés du corpus permis. La sélection explicite doit être non vide, sans doublons et entièrement autorisée. Un document retiré ou hors périmètre renvoie le même 404 qu’une ressource absente. Une liste autorisée vide termine le parcours avant Qdrant. La suppression logique reste visible au backend pour permettre une reprise de purge par le même DELETE. Une citation historique peut référencer un document retiré, dont l’ouverture est refusée.

L’état agrégé vaut `up` ou `degraded`. Le tableau `services` contient pour chacun des quatre microservices son nom et `up`, `down` ou `timeout`. La passerelle indique son propre état et sonde les trois pairs en parallèle avec un délai court. Il s’agit de joignabilité HTTP. Chaque service, y compris la passerelle, expose **GET /health** à sa racine, sans paramètre ni corps, avec 200 Vie si le processus répond. Une absence de réponse se manifeste côté appelant comme une erreur de connexion ou un timeout.

## API interne

Les chemins ci-dessous sont complets. La passerelle propage l’identité vérifiée et réduit le périmètre de recherche avant l’appel. Les ports internes sont réservés au réseau de déploiement.

| Responsable | Méthode et chemin | Corps et paramètres | Succès et réponse | Échecs spécifiques |
| --- | --- | --- | --- | --- |
| Ingestion Service · 8001 | POST /internal/v1/index | Multipart file, document_id, visibility, owner_id | 200 {document_id, chunk_count} après écriture confirmée | 409 document révoqué, 413, 415, 422, 503/504 |
| Ingestion Service · 8001 | DELETE /internal/v1/documents/{document_id}/chunks | Sans corps. Identifiant fourni par la passerelle après autorisation et révocation SQL | 204 après confirmation de suppression de tous les points, même si zéro point | 503 index indisponible, 504 délai |
| Retrieval Service · 8002 | POST /internal/v1/search | JSON {question, requester_id, scope, document_ids}, liste autorisée non vide | 200 {passages: Passage[]} | 422 filtre absent/invalide, 503 modèle/index, 504 délai |
| Generation Service · 8003 | POST /internal/v1/generate | JSON {question, passages}, liste non vide | 200 {answer, cited_chunk_ids}, références appartenant au contexte | 422 contexte vide, 502 sortie invalide, 503/504 |

### Transmission à Abdelghafor

#### Génération interne, missions 08.2 et 08.3

Le service sur 8003 reçoit une question nettoyée (1 à 4 000 caractères) et au plus 20 passages dans l’ordre du retrieval. Chaque passage conserve ses UUID `chunk_id` unique et `document_id`, sa page entière positive, son texte et son score fini. Le fournisseur reçoit uniquement la question, les numéros de référence internes et le texte des passages. La réponse publique du fournisseur est analysée en affirmations et listes de références entières. Le service refuse toute référence hors contexte, affirmation sans référence ou citation ajoutée directement dans son texte (502).

En sortie de `POST /internal/v1/generate`, `answer` porte les marqueurs affichables. Le marqueur `[n]` désigne `cited_chunk_ids[n-1]`, dans l’ordre de première citation. La passerelle retrouve le document et la page par cet UUID dans les passages autorisés. Plusieurs affirmations peuvent citer le même UUID. Les numéros du fournisseur restent internes.

| Situation | Résultat |
| --- | --- |
| Retrieval retourne zéro passage | La Gateway retourne le tour `no_context` avec message explicite et citations vides, sans appeler la génération. |
| Un appel interne fournit explicitement zéro passage | 422 `EMPTY_CONTEXT` avec explication et `error.cited_chunk_ids: []`, sans appel au LLM. |
| Passages présents, fournisseur indiquant une information insuffisante | 200 avec message d’insuffisance et `cited_chunk_ids: []`. La Gateway le persiste comme `no_context`. |
| Clé absente, accès refusé, quota atteint, indisponibilité | 503, respectivement `LLM_NOT_CONFIGURED`, `LLM_ACCESS_DENIED`, `LLM_RATE_LIMIT` ou `LLM_UNAVAILABLE`. |
| Échéance dépassée | 504 `LLM_TIMEOUT`. |
| Réponse tronquée, mal formée ou citation invalide | 502 `LLM_INVALID_RESPONSE`. |

L’enveloppe d’erreur conserve le `request_id`. En 08.3, revalider en SQL les documents cités avant publication et enregistrer question, réponse et citations dans la même transaction. La sonde `GET /health` mesure la disponibilité HTTP du service indépendamment de l’accès au fournisseur.

La mission 08.1 implémente les deux routes de recherche. La Gateway exige le JWT STUDENT, déduit `requester_id` du compte et relit les sources en SQL après la réponse. Une réponse amont invalide donne 502. La question nettoyée doit contenir entre 1 et 4 000 caractères. Les deux routes rejettent les propriétés inconnues. Une sélection omise est permise uniquement sur la route publique. Le service interne exige toujours une liste non vide d’UUID distincts et fait confiance à la Gateway pour son origine. En déploiement, réserver le port interne aux appelants autorisés ; la publication sur boucle locale sert à la démonstration.

Les passages sont classés par score cosinus décroissant. Le service configure le nombre maximal de résultats (5 par défaut, plage 1–20) et le seuil de score. Une recherche réussie peut renvoyer `{"passages":[]}`. Pour la mission 08.2, transmettre les passages autorisés et leur question, contrôler que chaque `cited_chunk_id` appartient à ce contexte puis résoudre le document et la page côté Gateway. Un contexte vide produit `no_context` sans appel au LLM.

Depuis la mission 07, un PDF sans couche texte exploitable reçoit 422 avec le code `PDF_NO_TEXT`. La passerelle conserve ce code et ajoute le `document_id` pour le suivi de l’import. La sonde d’ingestion porte le nom `Ingestion Service`. Le profil d’embedding et les paramètres de la collection sont décrits dans le [README](../../README.md#démarrer-ingestion-service-et-qdrant).

Pour les deux imports, transmettre un seul champ multipart nommé `file`. La passerelle fixe les métadonnées d’autorisation, impose `PDF_MAX_BYTES` (20 Mio par défaut) et vérifie la structure PDF. Une confirmation d’index doit porter le document_id exact et un chunk_count entier strictement positif. Une réponse amont inexploitable donne 502. Après un échec d’indexation, l’enveloppe d’erreur contient document_id : utiliser la route retry. Une tentative indexing interrompue devient reprenable après le budget d’ingestion majoré de 30 secondes.

Les deux DELETE utilisent le même contrat interne de purge. La révocation SQL précède l’appel HTTP. Les listes, métadonnées et originaux excluent immédiatement le document. En cas de purge non confirmée, l’erreur contient document_id et le même DELETE termine le retrait après rétablissement du service. Le PDF local est effacé après confirmation 204. La ligne SQL révoquée conserve la provenance pour les citations.

- Indexation : remplacer user_id/course_id obligatoires par visibility/owner_id. Le déposant d’un guide officiel est un ADMIN. Les anciens points doivent être réindexés comme PERSONAL depuis une autorisation SQL explicite. Exclure les points sans métadonnées de visibilité.
- Qdrant : conserver le vecteur, le point UUID chunk_id et le payload {document_id, visibility, owner_id, page_number, text}. UNIVERSITY filtre sur document_id dans la liste autorisée ET visibility=UNIVERSITY. PERSONAL ajoute visibility=PERSONAL ET owner_id=requester_id. Appliquer les conditions dans la requête Qdrant avant le classement. Ne jamais élargir une sélection vide ou inconnue.
- Suppression : effacer par filtre exact document_id sur toute la collection active, attendre la confirmation de Qdrant. Mémoriser le retrait côté ingestion de façon durable et ordonner les opérations concurrentes par document pour éviter une réécriture tardive. La passerelle exclut d’abord le document en SQL. Pour valider un tour, relire les sources dans sa transaction en verrouillant les lignes Document dans un ordre stable (FOR SHARE) jusqu’au commit. Un retrait déjà validé interdit la réponse. Un retrait ultérieur bloque l’ouverture du fichier et les recherches suivantes. Tout échec de purge reste réessayable. Aucun identifiant de document retiré n’est réutilisé.
- Génération : mêmes champs question/passages et answer/cited_chunk_ids. Aucun filtre d’autorisation délégué au LLM. La passerelle résout les pages depuis le contexte autorisé.
- Recette interservices prévue : deux étudiants partagent le même guide, seul le propriétaire retrouve son PDF personnel, un guide retiré est absent malgré une panne de purge, aucun point ne réapparaît après un import concurrent. Conserver les tests de timeout, de panne d’un pair et les quatre sondes GET /health.

## Exemple de parcours

Exemple de métadonnées retournées après l’envoi multipart de cours.pdf dans la collection officielle. Chaque bloc représente un corps HTTP indépendant.

```json
{"document_id":"dda05931-e472-48ba-8a21-4797d3174b81","visibility":"UNIVERSITY","filename":"cours.pdf","status":"ready","chunk_count":3,"error_code":null}
```

Le frontend envoie une question à POST /api/v1/conversations/b61f1535-a7f7-464b-b59f-4048392681aa/messages.

```json
{"question":"Quel rôle joue la passerelle ?","scope":"UNIVERSITY","document_ids":["dda05931-e472-48ba-8a21-4797d3174b81"]}
```

Après autorisation, la passerelle appelle Retrieval Service.

```json
{"question":"Quel rôle joue la passerelle ?","requester_id":"d32c12b8-7d37-4ca2-ba86-dcfd18425d67","scope":"UNIVERSITY","document_ids":["dda05931-e472-48ba-8a21-4797d3174b81"]}
```

Réponse de recherche, également utilisée pour la recherche documentaire publique.

```json
{"passages":[{"chunk_id":"230859dc-7141-5521-9818-bc87f06ad520","document_id":"dda05931-e472-48ba-8a21-4797d3174b81","page_number":4,"text":"La passerelle orchestre les appels aux services.","score":0.81}]}
```

Requête de génération puis réponse interne.

```json
{"question":"Quel rôle joue la passerelle ?","passages":[{"chunk_id":"230859dc-7141-5521-9818-bc87f06ad520","document_id":"dda05931-e472-48ba-8a21-4797d3174b81","page_number":4,"text":"La passerelle orchestre les appels aux services.","score":0.81}]}
```

```json
{"answer":"Elle orchestre les appels aux services. [1]","cited_chunk_ids":["230859dc-7141-5521-9818-bc87f06ad520"]}
```

La passerelle retourne le tour après son enregistrement. Le frontend peut ouvrir /api/v1/documents/dda05931-e472-48ba-8a21-4797d3174b81/file avec authentification et afficher la page 4.

```json
{"conversation_id":"b61f1535-a7f7-464b-b59f-4048392681aa","messages":[
  {"message_id":"b404f05b-e30a-4d56-8204-9a750ddc3f66","position":1,"role":"user","text":"Quel rôle joue la passerelle ?","outcome":null,"citations":[]},
  {"message_id":"23585327-3bc0-4a14-9b83-a74bdad77459","position":2,"role":"assistant","text":"Elle orchestre les appels aux services. [1]","outcome":"answered","citations":[{"chunk_id":"230859dc-7141-5521-9818-bc87f06ad520","document_id":"dda05931-e472-48ba-8a21-4797d3174b81","page_number":4,"available":true,"filename":"cours.pdf","passage":"La passerelle orchestre les appels aux services."}]}
]}
```

Pour `no_context`, la réponse du tour porte un texte explicite, `outcome: "no_context"` et `citations: []`. Un contexte vide court-circuite la génération. Un contexte récupéré mais jugé insuffisant par le fournisseur produit également ce résultat.

## Erreurs et limites temporelles

Toutes les routes applicatives utilisent la même enveloppe d’erreur. Les champs obligatoires sont code, message et request_id. Sur un échec d’import après réservation, document_id est ajouté pour permettre de consulter la liste. Les messages publics ne contiennent ni secrets ni traces internes.

```json
{"error":{"code":"INDEX_UNAVAILABLE","message":"L’indexation du document est indisponible.","request_id":"r17","document_id":"dda05931-e472-48ba-8a21-4797d3174b81"}}
```

401 signale un jeton absent, invalide ou expiré sur les routes protégées. 422 signale aussi un champ requis absent ou invalide. 502 signale une réponse amont inexploitable, 503 une dépendance indisponible (y compris PostgreSQL pour les opérations SQL) et 504 une échéance amont dépassée. Une erreur interne imprévue donne 500 avec l’enveloppe commune. Le navigateur prévoit une marge supérieure au délai global de la passerelle. Un timeout après écriture peut laisser le résultat inconnu pour le client. Avant une relance manuelle, relire la liste des documents ou l’historique. Aucun POST public n’est rejoué automatiquement.
