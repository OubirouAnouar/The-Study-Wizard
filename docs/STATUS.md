# État de The Study Wizard au 16 décembre 2026

## Intégration finale

Branche locale `feature/integration-final`. Anouar a porté le backend sur `feature/application`, jusqu’au commit chat `a9ce1c5`. Le commit React `4aa03ce` d’Abdelghafor (`abdelkf`) en descend directement. L’intégration a conservé son historique, ses écrans et son design. Les adaptations finales portent sur le choix facultatif du document, la navigation pendant une génération, le déploiement et la recette.

| Vérification exécutée le 16 décembre | Résultat |
| --- | --- |
| Gateway, droits, transactions et pannes sur PostgreSQL temporaire | 58 réussis |
| Ingestion, dont indexation CPU/Qdrant | 11 réussis |
| Retrieval, dont Qdrant réel | 18 réussis |
| Generation, fournisseur simulé | 32 réussis |
| Intégration HTTP, dont les deux recettes Groq | 4 réussis |
| **Total Pytest distinct** | **123 réussis, 0 échec** |
| Build frontend | Vite 5.4.21, 46 modules, JS 59,82 kB gzip |
| Déploiement local | Sept conteneurs sains, frontend 8080 et Swagger 8100. Images IA et cache préexistants réutilisés. Deux nouvelles images construites. |
| PostgreSQL | La base finale est en révision 0004 (head), sans écart détecté par Alembic. Rotation du mot de passe du rôle de développement sur son volume existant, connexion avec le nouveau mot de passe vérifiée, ancien refusé, clé JWT renouvelée. |
| UML | Six sources rendues et six SVG contrôlés dans `docs/conception/diagrams/exports`. |

Le démarrage global a été répété avec `docker compose up -d --no-build --wait`. Le préflight CORS de développement pour Authorization et Content-Type depuis localhost:5173 a renvoyé 200. L’installation intégrale depuis des caches vides sur une deuxième machine reste à vérifier.

**Validation de l’interface.** Le parcours Chrome a utilisé l’application React construite et les véritables endpoints derrière Nginx. Connexions ADMIN/STUDENT, import par les deux interfaces, changement de corpus et de document, deux réponses Groq, ouverture du PDF cité à la page 1, relecture après actualisation, suppression de la conversation et retour à la connexion sur JWT invalide ont été vérifiés. Les captures utilisent exclusivement les comptes et documents fictifs. L’inscription STUDENT et un JWT effectivement expiré sont également couverts par Pytest.

**Contrôle avant publication.** L’analyse locale a parcouru les 11 commits et 192 blobs accessibles par les références Git. La recherche des secrets locaux connus, des formats de clés usuels et d’affectations directes suspectes n’a signalé aucun résultat. Aucun PDF, fichier .env ou capture historique ne figurait parmi ces blobs. Les deux PDF et les deux captures ajoutés pour la démonstration ont été relus visuellement. Cette vérification couvre les références récupérées et les fichiers présents, sans prétendre détecter tout secret arbitraire.

### Fichiers de l’intégration finale

| Ensemble | Fichiers ajoutés ou modifiés |
| --- | --- |
| Configuration | `compose.yaml`, `.env.example`, `.gitignore` |
| Frontend | `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/nginx.conf`, `frontend/src/api.js`, `frontend/src/pages/Chat.jsx`, `frontend/src/styles.css` |
| Gateway | `services/api_gateway/Dockerfile`, `services/api_gateway/.dockerignore` |
| Exploitation | `scripts/prepare_demo.py`, `scripts/check_distributed.py`, `scripts/rotate_dev_credentials.py` |
| Documentation | `README.md`, `docs/DEMO.md`, `docs/STATUS.md`, `docs/ROADMAP.md`, et sous `docs/conception/` : `architecture.md`, `api_contracts.md`, `data_model.md`, `failure_analysis.md` |
| Diagrammes | Sources `architecture.puml`, `deployment.puml`, `data_model.puml` et six exports SVG : architecture, déploiement, modèle de données, ingestion, RAG et cas d’utilisation |
| Supports fictifs | `docs/demo/guide-universitaire.pdf`, `docs/demo/cours-personnel.pdf`, `docs/screenshots/final-admin.png`, `docs/screenshots/final-student.png` |

### Mesures pour le rapport

La recette `scripts/check_distributed.py` a utilisé le proxy du frontend, les deux PDF fictifs d’une page, deux comptes authentifiés, PostgreSQL, Qdrant, MiniLM sur CPU et le modèle distant Groq. Seul le chronométrage de génération isolée commence dans le conteneur Gateway. Il inclut le réseau jusqu’au service de génération et à Groq.

| Mesure observée | Durée | Résultat |
| --- | ---: | --- |
| Premier import UNIVERSITY après démarrage | 31,174 s | 1 passage prêt |
| Premier appel de recherche après démarrage | 28,116 s | Page 1 retrouvée |
| Import PERSONAL suivant | 0,549 s | 1 passage prêt |
| Recherche PERSONAL suivante | 0,331 s | Page 1 retrouvée |
| Tour HTTP complet UNIVERSITY | 1,569 s | Neuf heures le lundi, guide p. 1 |
| Tour HTTP complet PERSONAL | 0,821 s | Plusieurs copies des données, cours p. 1 |
| Génération isolée | 0,662 s | Réponse Groq |
| Deux recherches lancées simultanément | 0,597 et 1,295 s | 2 HTTP 200 |
| Question hors sujet | 0,786 s | Tour `no_context` |
| Question pendant l’arrêt de Generation | 4,576 s | HTTP 503, historique identique |
| Recherche pendant l’arrêt | 0,421 s | HTTP 200 |
| Tour après redémarrage de Generation | 1,047 s | HTTP 201 avec citation |

Les premières mesures incluent notamment le chargement du modèle dans chaque processus. Les deux corpus et les formulations diffèrent. Cette recette sur une machine de développement, à faible concurrence et sur deux documents, ne permet pas d’isoler le seul effet du cache, d’estimer un percentile ni de conclure sur la capacité en charge.

### Recherche et limites

Les deux PDF rédigés en phrases donnent des citations vérifiables. La cause du `no_context` observé sur la liste ADIA reste indéterminée. Une ligne de tableau extraite sans ses en-têtes, un nom propre peu descriptif ou un écart de langue peuvent réduire la pertinence. Le seuil cosinus reste à 0,40 et le top-k à 5 par défaut. Pour diagnostiquer un cas autorisé, vérifier successivement le corpus, `ready`, le texte extrait par page et les résultats de `POST /api/v1/search` sur le seul document. Utiliser une liste fictive pour toute reproduction publique. Les questions de chat restent indépendantes.



## Mission 08.3 — Chat RAG et conversations privées

**Validation technique réussie le 15 décembre 2026 sur `feature/application`.** Les six opérations de conversation sont disponibles dans Swagger sur 8000. L’étudiant choisit son corpus à chaque question. Le tour, ses deux messages et ses références ordonnées sont écrits dans une transaction. La Gateway vérifie le propriétaire avant les appels HTTP, puis verrouille la conversation et revalide les documents avant l’écriture. Les références sont résolues depuis les passages autorisés. Le texte et le nom d’une source retirée sont masqués dans les citations historiques.

La migration additive `0004` conserve le rang de chaque nouvelle citation et l’extrait associé. Les valeurs manquantes restent null pour les citations antérieures. La base de développement est en révision `0004 (head)` et `alembic check` confirme la concordance avec les modèles.

| Suite | Tests réussis |
| --- | ---: |
| Gateway sur PostgreSQL temporaire, dont 15 nouveaux tests | 58 |
| Ingestion, dont index réel | 11 |
| Retrieval, dont recherche réelle | 18 |
| Generation avec fournisseur simulé | 32 |
| Intégration HTTP, dont les deux recettes Groq | 4 |
| **Total distinct** | **123** |

Aucun échec. Les tests Gateway couvrent les accès croisés, la révocation pendant la génération, les références et marqueurs invalides, l’insuffisance de contexte, les indisponibilités, le quota, les délais, les écritures concurrentes et le rollback après l’insertion SQL d’une citation. Les 61 tests Docker des services internes ont émis le même avertissement de dépréciation Starlette/AnyIO dans leurs suites respectives.

**Recette réelle.** Une instance HTTP de la Gateway sur port libre a utilisé une base PostgreSQL temporaire migrée et les trois services existants sur 8001–8003, avec leurs véritables embeddings, Qdrant et Groq (`openai/gpt-oss-20b`). Deux étudiants authentifiés et un ADMIN de recette ont servi aux essais. Deux formulations portant sur des horaires fictifs ont été envoyées dans chacun des deux corpus. Mesures côté client du POST complet, écriture SQL comprise, lors de la dernière exécution dédiée du test (14,67 s au total).

| Corpus | Question 1 | Question 2 |
| --- | ---: | ---: |
| PERSONAL | 1,585 s | 1,518 s |
| UNIVERSITY | 1,858 s | 1,619 s |

Moyenne des quatre tours : **1,645 s**. Exemple réel sur PERSONAL : « La bibliothèque ouvre à neuf heures le lundi. [1] ». La citation référence `recette-personal.pdf`, page 1, document `e4fa69af-5ac5-487b-a683-55e0c393fac6`, passage `a0cdd3fc-c121-5edf-b4dd-fdedc0d1771c`, texte « La bibliotheque ouvre a neuf heures le lundi matin. ». Les quatre réponses et leurs citations ont été relues en SQL, puis les huit messages relus par HTTP. Le second étudiant a obtenu 404 en lecture, écriture et suppression sur la conversation d’autrui et en sélectionnant le PDF privé depuis sa propre conversation.

Les conversations et les PDF fictifs ont été retirés, puis la base temporaire a été supprimée par la fixture. L’empreinte SHA-256 de la liste JSON canonique des dix points Qdrant (UUID, vecteurs et payloads) était identique avant les suites et après nettoyage : `cfbf44a9e7488a03950cc97c397bceb4c71331559fb076bc7ff07f2a6c60f66b`.

**Point ouvert.** Chaque question est autonome. Le binôme peut maintenant valider le passage à la mission 09 sur la procédure Swagger du README et le contrat d’affichage des citations. Le frontend reste à réaliser.

**Mission 08.2 validée techniquement, fournisseur réel compris.** Le catalogue Groq authentifié a répondu 200 et confirmé la disponibilité du modèle configuré `openai/gpt-oss-20b`. Le conteneur Generation Service disposait déjà de la configuration et était healthy sur 8003.

## Mission 08.2.1 — recette Groq sur PDF fictifs

La recette existante `tests/integration/test_generation_recipe.py`, exécutée en mode `provider`, a réussi en **8,20 s** (1 test, 0 échec). Elle a importé le PDF via une Gateway de test avec base SQL isolée, retrouvé le texte de la page 1 par recherche authentifiée, obtenu une réponse distante et vérifié l’égalité exacte entre le UUID cité et celui du passage. Le retrait a répondu 204. Les 107 tests du bilan précédent n’ont pas été relancés pendant cette validation ciblée.

| Appel de génération sur 8003, Groq compris | Résultat observé | Durée HTTP |
| --- | --- | ---: |
| Horaires du lundi, recette existante | « La bibliothèque ouvre à neuf heures le lundi. [1] », page 1 | 0,935 s |
| Horaires du lundi, second PDF de démonstration | Même réponse en français, page 1 | 0,707 s |
| Durée du prêt, question en anglais | « fourteen days [1] », page 2 | 0,732 s |
| Masse de Neptune, avec un contexte de bibliothèque volontairement insuffisant | Message d’insuffisance, aucune citation | 0,903 s |

Sur le second PDF `c4106fad-92f9-4faa-acab-1dd70e5c7d17`, les UUID cités ont été résolus dans les résultats réellement fournis au service. Le passage `5d0dd91e-2e4a-5d18-8d2b-a9b16b78d082` correspondait à l’ouverture à neuf heures, page 1, et `b6ab3d98-fdfa-57c5-b058-611e1166c5d2` au prêt de quatorze jours, page 2.

La recherche sur Neptune a elle-même renvoyé zéro passage. Un appel direct avec une liste vide a donné **422 EMPTY_CONTEXT**, citations vides, en **0,013 s** sans solliciter le fournisseur. Cette mesure est exclue des quatre durées distantes. Après purge du second PDF de test (204), la collection applicative contenait les dix points initiaux avec la même empreinte SHA-256 avant et après les essais, vecteurs et payloads compris (`1ba3f77b6fcdee7c0cbfaf02d99156b247f5d0f818769fb3ddb3b308017fad3c`).

## Mission 08.2 — Generation Service

Le conteneur FastAPI sur 8003 utilise Chat Completions, avec `openai/gpt-oss-20b` sur Groq par défaut. Le catalogue officiel liste ce modèle de production et sa fiche documente le mode JSON et les capacités multilingues. L’accès du compte au modèle et la qualité des réponses en français et en anglais restent à vérifier avec une clé. [Catalogue Groq](https://console.groq.com/docs/models) · [Fiche modèle](https://console.groq.com/docs/model/openai/gpt-oss-20b)

| Suite exécutée | Réussis | Échoués | Durée |
| --- | ---: | ---: | ---: |
| API Gateway | 43 | 0 | 16,51 s |
| Ingestion | 11 | 0 | 21,70 s |
| Retrieval | 18 | 0 | 14,58 s |
| Recettes précédentes, indexation et recherche | 2 | 0 | 54,31 s |
| Génération isolée, transport HTTP simulé, conteneur sans réseau | 32 | 0 | 1,14 s |
| Recette HTTP réelle avec passage retrouvé et clé absente | 1 | 0 | 11,71 s |
| **Total** | **107** | **0** | |

Le test de citations simulé cite deux fois la deuxième source fournie. La réponse restitue un seul UUID, le bon document et la page 7 lors de la résolution dans le contexte. Les cas de référence inconnue, texte contenant une citation fabriquée, réponse tronquée, timeout, quota et accès refusé déclenchent les erreurs prévues. Le test de prompt vérifie que les consignes contenues dans un extrait restent des données dans le message utilisateur. La résistance effective du LLM aux injections et la fidélité des affirmations restent à évaluer sur le fournisseur réel.

La recette locale a importé un PDF fictif via la Gateway de test. Retrieval a renvoyé le passage sur l’ouverture de la bibliothèque en page 1. Generation a reçu ce passage par HTTP et a répondu `503 LLM_NOT_CONFIGURED` en **0,010 s**. Le retrait du document de test a répondu 204. Aucun appel distant ni temps de génération LLM mesuré. Le [README](../README.md#démarrer-et-tester-generation-service) décrit la même recette en mode `provider` pour la validation restante.

Pour 08.3, le contrat précise l’ordre des citations, leur résolution à partir des UUID autorisés et le traitement des contextes vides ou insuffisants. Le binôme doit encore valider la génération distante et le passage d’étape avant la persistance des conversations. [Contrats HTTP](conception/api_contracts.md)

## Mission 08.1 — Retrieval Service

Le conteneur Linux CPU utilise le snapshot local de MiniLM à la révision de l’ingestion, en lecture seule. La première recette avait révélé un appel de métadonnées du tokenizer malgré le mode hors ligne. L’ouverture du chemin local du snapshot a corrigé le chargement. La recherche utilise Qdrant v1.15.5 et la collection `study_wizard_minilm_v1` en 384 dimensions/Cosine. Les dix points, vecteurs et payloads ont la même empreinte SHA-256 avant et après recette (`1ba3f77b6fcdee7c0cbfaf02d99156b247f5d0f818769fb3ddb3b308017fad3c`).

| Exécution finale | Réussis | Échoués | Durée |
| --- | ---: | ---: | ---: |
| Gateway | 43 | 0 | 27,77 s |
| Ingestion sous Docker | 11 | 0 | 37,28 s |
| Retrieval sous Docker, dont 3 tests sur collection Qdrant dédiée | 18 | 0 | 35,34 s |
| Recettes HTTP complètes d’indexation et de recherche authentifiée | 2 | 0 | 42,72 s |
| **Total** | **74** | **0** | |

La Gateway refuse la recherche anonyme (401), ADMIN (403) et une identité fournie dans le corps (422). Les deux étudiants retrouvent le guide officiel. Seul le propriétaire retrouve le PDF personnel. Une sélection explicite privée d’un autre compte ou retirée donne 404. Une sélection personnelle implicite vide donne 200 avec zéro passage. Lors du test interne, la liste comprenait un document hors corpus et le PDF d’un autre propriétaire. Seuls les passages du périmètre demandé sont revenus. Les tests d’erreurs couvrent un port Qdrant sans serveur, une collection absente, un timeout de transport injecté et une panne d’encodage injectée.

**Classement et seuil.** Sur trois phrases de démonstration, la question sur l’ouverture de la bibliothèque donne 0,753 pour les horaires et 0,447 pour le prêt de livres. Le meilleur score de la question sur un moteur diesel est 0,052. Le seuil configurable de 0,40 écarte cette question hors sujet. Le passage sur le prêt illustre la limite du seuil puisque le sujet est proche et que le texte ne donne pas l’horaire. L’évaluation sur de vrais questionnaires de cours reste ouverte. Le Top-K vaut 5 par défaut, avec plafond de configuration à 20.

**Mesures HTTP via la Gateway.** Pour la question `A quelle heure ouvre la bibliotheque le lundi ?`, le premier appel PERSONAL avec chargement du modèle dure 10,145 s. À chaud, PERSONAL donne 0,426 et 0,593 s, puis UNIVERSITY 0,459, 0,533 et 0,438 s. Ces durées incluent les contrôles de la Gateway, le réseau, l’encodage et Qdrant. Réponse réelle sur le PDF synthétique UNIVERSITY retiré en fin de test :

```json
{"passages":[{"chunk_id":"a7537e5b-140d-5b04-bd09-7c732dfbb94e","document_id":"449cd892-2bf6-4e9b-a29d-c2688e3a007f","page_number":1,"text":"La bibliotheque ouvre a neuf heures le lundi matin.","score":0.7476902}]}
```

**Mission 08.2.** La Gateway pourra transmettre `{question, passages}` à la génération pour un contexte non vide. Celle-ci devra retourner `{answer, cited_chunk_ids}` avec des références appartenant au contexte. La Gateway revalidera les sources et résoudra les citations document/page avant publication. Le choix du fournisseur LLM et la validation du passage d’étape par le binôme restent ouverts. [Contrats REST](conception/api_contracts.md)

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
