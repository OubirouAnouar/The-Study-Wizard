# Besoins et périmètre de la V1

L’acteur principal est l’étudiant. Le MVP doit permettre de suivre une réponse jusqu’à la page du support dont elle provient. Les critères ci-dessous serviront à la recette.

| Besoin fonctionnel | Priorité | Critère observable prévu |
| --- | --- | --- |
| Créer un compte et s’authentifier | MVP | Une inscription puis une connexion donnent accès aux ressources du compte. Une requête protégée sans jeton reçoit 401. |
| Organiser les cours | MVP | L’étudiant crée, liste et renomme ses modules. Un module d’un autre compte reste inaccessible. |
| Gérer les PDF | MVP | L’étudiant importe un fichier dans un module, retrouve son état dans la liste et peut ouvrir son original. |
| Extraire et indexer automatiquement | MVP | À la fin d’un import réussi, des passages conservent leur numéro de page et le document devient interrogeable. |
| Rechercher par sens | MVP | Une question reformulée peut retrouver un passage du module, dans la sélection documentaire autorisée. |
| Dialoguer avec l’assistant | MVP | Une conversation regroupe les questions et réponses d’un module. Chaque question utilise ses propres passages comme contexte. |
| Répondre à partir des cours et afficher les sources | MVP | Une réponse documentaire cite au moins un passage récupéré. Chaque référence ouvre le document à la page PDF correspondante. Une recherche vide produit une réponse explicite sans citation. |
| Relire l’historique | MVP | Après reconnexion, l’étudiant retrouve ses conversations et les tours enregistrés dans l’ordre. |
| Consulter l’état des microservices | MVP | Une vue synthétique distingue les composants joignables et indisponibles, même en cas de réponse partielle. |
| Enrichir la gestion documentaire | Secondaire | Suppression, remplacement et réindexation à la demande seront spécifiés après la validation du parcours de base. |
| Exploiter le dialogue antérieur comme contexte | Secondaire | Une version ultérieure pourra interpréter une question faisant référence à un tour précédent. |

## Exigences non fonctionnelles

| Qualité | Engagement de conception et vérification future |
| --- | --- |
| Modularité | Une interface versionnée sépare ingestion, recherche et génération. Un changement de fournisseur LLM doit rester local à Generation Service. |
| Indépendance | Chaque service possède sa configuration et pourra être démarré seul, avec ses dépendances simulées en test. |
| Sécurité et isolation | La passerelle dérive l’identité du jeton, vérifie chaque ressource et contrôle l’accès au PDF. Vérifier le cloisonnement avec deux comptes. Stocker une empreinte de mot de passe et garder les secrets hors dépôt. |
| Fiabilité | Confirmer un import après indexation complète et conserver ensemble les deux messages d’un tour et leurs citations. |
| Tolérance aux pannes | Borner les appels et distinguer une panne d’une recherche sans résultat. Les autres parcours doivent rester disponibles si leurs dépendances le permettent. |
| Performance | Mesurer séparément durée d’import selon taille et pages, latence de recherche et durée de génération. Les limites et objectifs chiffrés restent à calibrer sur la machine de démonstration. |
| Maintenabilité | Conserver contrats, schémas et diagrammes versionnés. Prévoir des tests Pytest par service et des tests interservices. |
| Reproductibilité | Fixer versions des images, dépendances et profil vectoriel avant les essais. Utiliser la même configuration Compose documentée pour reproduire la démonstration. |
