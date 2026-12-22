# Politique de sécurité

## Signalements privés

Utilisez le [signalement privé des vulnérabilités sur GitHub](https://github.com/spbmolot/MDHAPS-CMS/security/advisories/new) si cette option est activée. Si le formulaire privé est indisponible, demandez au propriétaire du dépôt un moyen de contact confidentiel. Ne publiez aucun détail technique dans les tickets, pull requests ou discussions publics. N’envoyez jamais d’identifiants réels, de copies de bases de données, de données personnelles ni d’archives clients.

Précisez le commit ou la version, la méthode d’installation, le composant concerné, le rôle et les autorisations nécessaires. Décrivez les conséquences et les étapes minimales de reproduction sur votre propre installation de test avec des données fictives. Retirez des journaux les jetons, cookies, adresses IP et secrets. Coordonnez la divulgation avec les responsables du projet.

## Code pris en charge

Les correctifs de sécurité ciblent le dernier code de `master`. Avant une mise à niveau, suivez la [procédure de restauration](recovery.md). En cas de suspicion de fuite, révoquez les clés et sessions concernées, renouvelez les secrets, conservez les journaux à accès restreint et examinez le journal d’audit.
