# Feuille de route

Les pourcentages délimitent les étapes prévues. L’avancement constaté est consigné dans [le suivi](STATUS.md).

| Plage | Étape | Critère de passage |
| --- | --- | --- |
| 0–10 % | Conception et architecture | Le binôme valide exigences, responsabilités, six diagrammes, contrats, données et analyse des pannes. |
| 10–20 % | Initialisation technique | Chacun des quatre services démarre indépendamment avec sa configuration. |
| 20–30 % | Ingestion Service | Un PDF échantillon produit des passages rattachés au document et aux pages. |
| 30–40 % | Embeddings et indexation | Les passages vectorisés et leur provenance sont retrouvés dans Qdrant. |
| 40–50 % | Retrieval Service | Une question retourne des passages pertinents et respecte la visibilité et le propriétaire pour PERSONAL. |
| 50–60 % | Generation Service | Le LLM produit une réponse vérifiable avec citations et son indisponibilité est traitée. |
| 60–70 % | API Gateway | La passerelle orchestre imports et questions selon le rôle et la visibilité. |
| 70–80 % | Frontend | Le parcours connexion commune, choix du corpus, question et consultation des sources fonctionne depuis l’interface. |
| 80–90 % | Déploiement, intégration et tests | La pile Compose fonctionne et les observations Pytest, Locust et pannes sont consignées. |
| 90–100 % | Rapport, présentation et démonstration | Le rapport et les supports reprennent les résultats mesurés et la démonstration est répétée. |

Au 14 décembre 2026, la mission 07.1 a vérifié les critères techniques des étapes 20–30 % et 30–40 % sur un import réel, avec réindexation, isolation et purge. La revue du binôme précède le lancement de 08.1 (recherche filtrée). Le jalon transversal de démarrage des quatre services reste ouvert. [Résultats et contrat de reprise](STATUS.md#mission-071--validation-finale)
