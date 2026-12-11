# Besoins du MVP

L’étudiant choisit le corpus des guides officiels ou celui de ses propres PDF, pose une question et peut vérifier la réponse à la page citée. Le parcours commence sans module. Deux rôles utilisent la même interface de connexion.

| Parcours | Acteur | Critère de recette |
| --- | --- | --- |
| Inscription publique | Visiteur | Le serveur crée un STUDENT. Un champ role fourni par le client est rejeté. |
| Connexion | ADMIN, STUDENT | Même formulaire et même endpoint. Le backend détermine le rôle depuis le compte. |
| Publication officielle | ADMIN | Importer un PDF UNIVERSITY, lister les guides, ouvrir l’original et suivre indexing, ready ou failed. |
| Retrait officiel | ADMIN | Dès la révocation SQL, le document sort des listes et des recherches. La suppression aboutit après purge des points Qdrant. |
| Documents personnels | STUDENT | Importer un PDF PERSONAL et consulter ses propres fichiers. Deux étudiants ne voient jamais leurs PDF personnels respectifs. |
| Questions et historique | STUDENT | Créer une conversation privée, choisir UNIVERSITY ou PERSONAL pour chaque question et relire ses tours avec leurs sources. |
| Recherche et citations | STUDENT | Seuls les documents prêts et autorisés alimentent le contexte. Une référence désigne un passage reçu et une page PDF à partir de 1. Sans contexte, le système l’indique. |
| Santé | Exploitation et utilisateurs authentifiés | Chaque processus expose sa sonde de vie. Le futur état agrégé distingue indisponibilité, délai et succès mesuré. |

Le provisionnement ADMIN est une opération locale réservée à l’opérateur. Les modules préexistants sont conservés pour la compatibilité des données. La gestion de modules, le remplacement des documents, les statistiques et l’administration avancée des utilisateurs sont hors du MVP.

## Exigences distribuées

Les quatre services restent indépendants et communiquent par HTTP. La passerelle tranche les droits avant chaque lecture, écriture, appel de recherche ou ouverture de source. Les services IA ne reçoivent pas d’accès PostgreSQL. Les tests d’intégration couvriront la propagation du périmètre, la panne de chaque dépendance, les délais, la purge idempotente et une suppression concurrente à une recherche. Les essais Locust mesureront séparément importation et question-réponse.
