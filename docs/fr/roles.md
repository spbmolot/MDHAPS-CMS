# Rôles, autorisations et sessions

## Choisir le rôle minimal utile

Dans Utilisateurs → Rôles, créez un rôle, attribuez-le à un compte de test et connectez-vous via un profil de navigateur distinct. Les changements s’appliquent à la prochaine requête. Rechargez les onglets ouverts. Vérifiez les actions autorisées et refusées, y compris l’accès direct à une URL enregistrée.

| Tâche | Autorisations à examiner |
| ---------------------------------- | ------------------------------------------------------------------------------------------------ |
| Rédiger ses brouillons et téléverser des images | `content:write:own`, `media:write:own`. Permet aussi de lire les autres brouillons et la médiathèque. |
| Modérer les commentaires | `comments:moderate` |
| Vérifier les traductions et le SEO | `content:read`, `versions:read`, `translations:read` |
| Traduire et publier | `translations:write`, `translations:publish`. La publication de l’original utilise `content:publish`. |
| Concevoir des formulaires ou traiter les demandes | `forms:manage` et `leads:manage` sont distinctes. |

Vérifiez les autorisations héritées après enregistrement. Un rôle pouvant lire les autres brouillons n’isole pas les clients. Utilisez des [sites distincts](fleet.md) pour cela. Revoyez les rôles personnalisés et les comptes inactifs après une mise à niveau.

## Sessions du navigateur

La console utilise des cookies de session et l’en-tête `X-MDHAPS-Session`. Utilisez `apiFetch` dans le code d’administration. Les durées par défaut d’accès et de renouvellement sont de 15 minutes et 7 jours. Les jetons de renouvellement changent à chaque utilisation. Changer le mot de passe du profil ferme les autres sessions. En cas d’échecs répétés, attendez la fin de la limitation temporaire et vérifiez Redis et les origines autorisées du navigateur.

## Clés d’intégration

Sous `/settings/api-keys`, créez une clé de portée limitée par service, fixez son expiration et conservez la valeur renvoyée dans un gestionnaire de secrets. Testez-la sur un site de test avec une requête autorisée et une restreinte. Révoquez les clés remplacées. Les portées d’intégration ne peuvent accorder tous les privilèges interactifs. Consultez `/settings/audit-log` après toute modification des accès. Voir [API](api.md).
