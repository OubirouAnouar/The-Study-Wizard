# Contrats HTTP prévus pour la V1

Les routes ci-dessous constituent la proposition de contrat. Les exemples sont fictifs. Le frontend utilise exclusivement l’API Gateway sur le port 8000. Les services internes acceptent les appels de la passerelle sur le réseau de service. Les routes applicatives sont versionnées. Chaque appel propage un identifiant de requête dans `X-Request-ID`.

## Conventions

Les paramètres entre accolades sont des identifiants de chemin obligatoires. Sauf indication, les tables décrivent tous les champs obligatoires, les échanges utilisent JSON et les lectures ont un corps de requête vide. Les tableaux conservent le type de leurs éléments même lorsqu’ils sont vides. Les identifiants sont des chaînes, les pages et positions des entiers à partir de 1. Un champ marqué `?` est facultatif. Les requêtes publiques de données portent `Authorization: Bearer <jeton>`. L’inscription, la connexion et la sonde de vie sont accessibles sans jeton. Les clients ne choisissent jamais leur `user_id`.

| Type de réponse | Champs JSON |
| --- | --- |
| User | user_id, email |
| Course | course_id, name |
| Document | document_id, course_id, filename, status (indexing, ready ou failed), chunk_count (entier, 0 avant confirmation), error_code (chaîne ou null) |
| Conversation | conversation_id, course_id, title, created_at (date UTC au format ISO 8601) |
| Passage | chunk_id (UUID), document_id, page_number, text, score (nombre) |
| Citation | chunk_id, document_id, page_number |
| Message | message_id, position, role, text, outcome (answered, no_context ou null pour la question), citations (tableau de Citation) |
| Tour | conversation_id, messages (question puis réponse, au format Message) |
| Vie | service (nom du composant), status (up) |

## API publique · API Gateway

La passerelle expose aussi une route technique publique à la racine. `GET /` accepte une requête sans corps ni jeton et retourne HTTP 200 avec `{"service":"API Gateway","docs":"/docs","health":"/health"}`. Les liens désignent Swagger UI et la sonde de vie. Le schéma OpenAPI est disponible sur `/openapi.json`.

Préfixe `/api/v1` pour toutes les lignes de cette table. Les codes spécifiques complètent les erreurs communes ci-dessous. Une liste est renvoyée dans une enveloppe `items`. Les champs de texte fournis doivent être non vides après suppression des espaces de début et de fin.

| Méthode et chemin | Paramètres et corps de requête | Succès et réponse | Échecs spécifiques |
| --- | --- | --- | --- |
| POST /auth/register | JSON {email, password} | 201 User | 409 email déjà inscrit, 422 email ou mot de passe invalide |
| POST /auth/login | JSON {email, password} | 200 {access_token, token_type: "Bearer", expires_in} en secondes | 401 identifiants invalides |
| POST /courses | JSON {name} | 201 Course | 422 nom vide |
| GET /courses | Aucun | 200 {items: Course[]} du propriétaire | 503 accès SQL |
| PATCH /courses/{course_id} | JSON {name} | 200 Course | 404 module, 422 nom vide |
| POST /courses/{course_id}/documents | Multipart, champ binaire file, nom du fichier dans la partie. Import synchrone. | 201 Document ready | 404 module, 413 taille, 415 type, 422 PDF inexploitable, 503 ingestion, index ou stockage, 504 délai |
| GET /courses/{course_id}/documents | Aucun autre paramètre | 200 {items: Document[]} tous états | 404 module |
| GET /documents/{document_id}/file | Aucun autre paramètre | 200 octets application/pdf, nom affiché via Content-Disposition | 404 document, 409 original en cours ou absent pour un import échoué, 503 stockage indisponible |
| POST /courses/{course_id}/search | JSON {question, document_ids?}, sélection de chaînes | 200 {passages: Passage[]}, tableau vide autorisé | 404 périmètre inconnu, 409 document non prêt, 503 recherche/index, 504 délai |
| POST /courses/{course_id}/conversations | JSON {title} | 201 Conversation vide | 404 module, 422 titre vide |
| GET /courses/{course_id}/conversations | Aucun autre paramètre | 200 {items: Conversation[]} par création décroissante | 404 module |
| GET /conversations/{conversation_id}/messages | Aucun autre paramètre | 200 {items: Message[]} par position croissante | 404 conversation |
| POST /conversations/{conversation_id}/messages | JSON {question, document_ids?}. Le module vient de la conversation. | 201 Tour, y compris no_context | 404 périmètre inconnu, 409 document non prêt, 502 références invalides, 503 dépendance, 504 délai |
| GET /status | Jeton, aucun paramètre | 200 {status, services} même si un service interne est en panne | 401 jeton invalide |

Pour la recherche et le chat, omettre `document_ids` sélectionne tous les documents prêts du module. Un tableau fourni doit être non vide et sans doublons (422). La passerelle vérifie toute la sélection avant l’appel interne. Une ressource absente ou appartenant à un autre étudiant donne le même 404. Si aucun document n’est prêt et que le filtre est omis, le résultat est vide.

L’état agrégé vaut `up` ou `degraded`. Le tableau `services` contient pour chacun des quatre microservices son nom et `up`, `down` ou `timeout`. La passerelle indique son propre état et sonde les trois pairs en parallèle avec un délai court. Il s’agit de joignabilité HTTP. Chaque service, y compris la passerelle, expose **GET /health** à sa racine, sans paramètre ni corps, avec 200 Vie si le processus répond. Une absence de réponse se manifeste côté appelant comme une erreur de connexion ou un timeout.

## API interne

Les chemins ci-dessous sont complets. La passerelle propage l’identité vérifiée et réduit le périmètre de recherche avant l’appel. Les ports internes sont réservés au réseau de déploiement.

| Responsable | Méthode et chemin | Corps et paramètres | Succès et réponse | Échecs spécifiques |
| --- | --- | --- | --- | --- |
| Ingestion Service · 8001 | POST /internal/v1/index | Multipart avec file (octets PDF), user_id, course_id, document_id (champs texte) | 200 {document_id, chunk_count} après confirmation de tous les points, chunk_count > 0 | 413 taille, 415 type, 422 document invalide ou sans texte, 503 Qdrant, 504 délai |
| Retrieval Service · 8002 | POST /internal/v1/search | JSON {question, user_id, course_id, document_ids}, liste autorisée obligatoire et non vide | 200 {passages: Passage[]} par pertinence décroissante | 422 filtre manquant ou vide, 503 modèle ou index inaccessible/incompatible, 504 délai |
| Generation Service · 8003 | POST /internal/v1/generate | JSON {question, passages}, tableau non vide de Passage | 200 {answer, cited_chunk_ids}, tableau non vide d’identifiants distincts appartenant au contexte | 422 contexte vide, 502 sortie LLM invalide, 503 fournisseur inaccessible, 504 délai |

Ingestion Service effectue des upserts sur les identifiants déterministes des passages. L’API Gateway vérifie que la confirmation correspond au document attendu. Retrieval Service applique une conjonction stricte entre l’utilisateur, le module et la liste de documents. Le profil vectoriel et le couple limite de résultats/seuil sont configurés côté service. Generation Service attend une réponse structurée avec texte et identifiants de passages. La passerelle construit les citations publiques depuis les passages retournés par Retrieval Service. Le texte attendu est dépourvu de renvois bibliographiques libres. Generation Service rejette les marqueurs de citation ou numéros de page présentés comme sources dans ce texte. Le frontend rend les références exclusivement depuis le tableau structuré de citations. Ce contrôle établit la provenance des références. La fidélité du contenu de la réponse sera évaluée séparément sur des questions de cours.

## Exemple de parcours

Exemple de métadonnées retournées après l’envoi multipart de cours.pdf dans le module c1. Chaque bloc représente un corps HTTP indépendant.

```json
{"document_id":"d1","course_id":"c1","filename":"cours.pdf","status":"ready","chunk_count":3,"error_code":null}
```

Le frontend envoie une question à POST /api/v1/conversations/v1/messages.

```json
{"question":"Quel rôle joue la passerelle ?","document_ids":["d1"]}
```

Après autorisation, la passerelle appelle Retrieval Service.

```json
{"question":"Quel rôle joue la passerelle ?","user_id":"u1","course_id":"c1","document_ids":["d1"]}
```

Réponse de recherche, également utilisée pour la recherche documentaire publique.

```json
{"passages":[{"chunk_id":"230859dc-7141-5521-9818-bc87f06ad520","document_id":"d1","page_number":4,"text":"La passerelle orchestre les appels aux services.","score":0.81}]}
```

Requête de génération puis réponse interne.

```json
{"question":"Quel rôle joue la passerelle ?","passages":[{"chunk_id":"230859dc-7141-5521-9818-bc87f06ad520","document_id":"d1","page_number":4,"text":"La passerelle orchestre les appels aux services.","score":0.81}]}
```

```json
{"answer":"Elle orchestre les appels aux services.","cited_chunk_ids":["230859dc-7141-5521-9818-bc87f06ad520"]}
```

La passerelle retourne le tour après son enregistrement. Le frontend peut ouvrir /api/v1/documents/d1/file avec authentification et afficher la page 4.

```json
{"conversation_id":"v1","messages":[
  {"message_id":"m1","position":1,"role":"user","text":"Quel rôle joue la passerelle ?","outcome":null,"citations":[]},
  {"message_id":"m2","position":2,"role":"assistant","text":"Elle orchestre les appels aux services.","outcome":"answered","citations":[{"chunk_id":"230859dc-7141-5521-9818-bc87f06ad520","document_id":"d1","page_number":4}]}
]}
```

Pour `no_context`, la réponse du tour porte un texte explicite, `outcome: "no_context"` et `citations: []`. Aucun appel de génération n’est nécessaire.

## Erreurs et limites temporelles

Toutes les routes applicatives utilisent la même enveloppe d’erreur. Les champs obligatoires sont code, message et request_id. Sur un échec d’import après réservation, document_id est ajouté pour permettre de consulter la liste. Les messages publics ne contiennent ni secrets ni traces internes.

```json
{"error":{"code":"INDEX_UNAVAILABLE","message":"L’indexation du document est indisponible.","request_id":"r17","document_id":"d1"}}
```

401 signale un jeton absent, invalide ou expiré sur les routes protégées. 422 signale aussi un champ requis absent ou invalide. 502 signale une réponse amont inexploitable, 503 une dépendance indisponible (y compris PostgreSQL pour les opérations SQL) et 504 une échéance amont dépassée. Une erreur interne imprévue donne 500 avec l’enveloppe commune. Le navigateur prévoit une marge supérieure au délai global de la passerelle. Un timeout après écriture peut laisser le résultat inconnu pour le client. Avant une relance manuelle, relire la liste des documents ou l’historique. Aucun POST public n’est rejoué automatiquement.
