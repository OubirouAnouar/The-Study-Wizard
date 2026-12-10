# Modèle des données

Le [diagramme de données](diagrams/source/data_model.puml) sépare les enregistrements faisant autorité des points reconstruisibles à partir des PDF. Les identifiants de ressources sont des chaînes opaques. Les dates sont enregistrées en UTC.

| Entité PostgreSQL | Rôle et contraintes |
| --- | --- |
| User | Identifiant, adresse email normalisée unique, empreinte de mot de passe. |
| Course | Module appartenant à un seul User. Le propriétaire est obligatoire. |
| Document | Un seul Course, un nom affiché, une clé de stockage interne unique, un état, un nombre de passages et un code d’échec éventuel. La clé est dérivée de l’identifiant, jamais du nom fourni. |
| Conversation | Appartient à un seul Course, donc à un seul étudiant. Le titre et la date de création permettent de retrouver les conversations. |
| Message | Appartient à une Conversation. Le rôle est `user` ou `assistant`. Un numéro d’ordre unique dans la conversation fixe l’ordre des tours. Les messages assistant portent un résultat `answered` ou `no_context`. |
| Citation | Appartient à un Message assistant et vise un Document du même module. Conserve le chunk_id et la page PDF, comptée à partir de 1. Unicité du couple message et passage. |

Un User possède zéro à plusieurs Course. Un Course contient zéro à plusieurs Document et Conversation. Une Conversation vide est autorisée. Un tour réussi ajoute deux Message dans une seule transaction, avec zéro ou plusieurs Citation. La passerelle contrôle que chaque document cité appartient au module de la conversation. L’attribution des numéros d’ordre est sérialisée dans la transaction par conversation.

## Index Qdrant et fichier original

Un point représente un passage situé entièrement sur une seule page. Son identifiant `chunk_id` est un UUID déterministe construit à partir de l’identifiant du document, de la page et du rang du passage pour un profil d’indexation fixe. Son vecteur `embedding` comporte D nombres réels. Son payload contient `document_id`, `user_id`, `course_id`, `page_number` et `text`. Un document peut avoir plusieurs points. Chaque citation conserve l’identifiant d’un point. Ces liens entre magasins sont logiques, sans clé étrangère distribuée.

Le volume PDF est monté sur la passerelle. Le chemin réel reste interne. La lecture de l’original passe par le contrôle de propriété SQL. L’état initial `indexing` devient `ready` après confirmation de l’index ou `failed` en cas d’erreur connue. Si une panne empêche de finaliser la ligne, elle reste invisible à la recherche. La reprise est décrite dans [l’analyse des pannes](failure_analysis.md).
