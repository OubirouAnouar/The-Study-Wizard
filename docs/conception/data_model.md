# Modèle des données · révision 0004

| Entité | Propriété et relations |
| --- | --- |
| User | Email normalisé unique, empreinte du mot de passe, rôle ADMIN ou STUDENT (défaut). Un utilisateur peut posséder plusieurs documents et conversations. |
| Course | Module historique rattaché à son propriétaire. Les nouveaux parcours fonctionnent sans module. |
| Document | owner_id obligatoire désigne le déposant. UNIVERSITY exige un ADMIN et aucun module. PERSONAL exige un STUDENT. Un éventuel module personnel appartient au même propriétaire. deleted_at révoque l’accès indépendamment de l’état d’indexation. |
| Conversation | owner_id obligatoire, course_id facultatif. Chaque lecture d’historique et ajout de message vérifie le propriétaire. Une conversation reste privée même si elle cite un guide public aux étudiants. |
| Message | Une conversation, un propriétaire cohérent avec celle-ci, une position unique par conversation et un rôle user ou assistant. outcome vaut answered, no_context ou null pour la question. |
| Citation | Relie une réponse answered à un passage identifié par son UUID, à un document et à une page positive. Le document est officiel ou appartient au propriétaire du message. |

PostgreSQL calcule sur Document les clés internes uploader_role et audience à partir de visibility et owner_id. Des contraintes composées contrôlent le rôle du déposant et la cohérence des citations. La passerelle vérifie en plus l’état de publication au moment de servir une source. Un retrait conserve la provenance historique en SQL. L’interface indique « source retirée » sans fournir d’accès au fichier.

La migration associe les anciens comptes au rôle STUDENT et les anciens documents à PERSONAL. Elle retrouve les propriétaires depuis les modules et les propage aux conversations, messages et citations. Les identifiants et les anciennes colonnes de module sont conservés. Une rétrogradation automatique perdrait le sens des guides officiels et est désactivée.

La révision 0004 ajoute à Citation le rang `position` (positif et unique par réponse) et le texte `passage`. Cela permet de retrouver l’ordre des marqueurs et l’extrait après relecture de l’historique. Les deux champs sont facultatifs pour préserver les lignes historiques. La Gateway renseigne les deux pour chaque nouvelle citation et vérifie la disponibilité du document avant de servir son nom ou son extrait.

Le projet Compose final utilise une base de démonstration dédiée en révision `0004`. Les volumes SQL, PDF, état d’ingestion et Qdrant forment un jeu de données à restaurer de façon cohérente.

## Données vectorielles

Un point porte un chunk_id UUID, un embedding et un payload document_id, visibility, owner_id, page_number, text. Pour UNIVERSITY, owner_id identifie l’admin déposant et ne limite pas le lectorat. Pour PERSONAL, il constitue un filtre obligatoire. Les anciens points dépourvus de visibility sont exclus jusqu’à réindexation de leurs PDF en PERSONAL. [Contrat d’intégration](api_contracts.md) · [Diagramme](diagrams/source/data_model.puml)
