# Formulaires, demandes et envoi

## Créer un formulaire de consultation

1. Avec `forms:manage`, ouvrez `/forms`. Dans Studio, publiez au moins un service et un spécialiste. Choisissez le modèle de consultation et gardez `consultation` pour les liens automatiques. Sans catalogue, utilisez le modèle de retour d’expérience. L’adresse devient fixe après enregistrement.
2. Disposez les champs par glissement ou avec les flèches. Faites dépendre le téléphone du choix du contact placé au-dessus. Le choix du courriel doit afficher uniquement le champ correspondant. Actualisez les règles dépendantes avant de retirer une option. Vérifiez les libellés, champs obligatoires et textes de consentement dans chaque langue cible.
3. Testez tous les parcours dans l’aperçu. Cela ne compte aucune vue et ne crée aucune demande. Activez la réception et enregistrez. Depuis le site public, envoyez une vraie demande de test avec des données fictives. Vérifiez l’absence de réponses masquées.

Consultez l’avertissement avant de dépublier la dernière prestation ou le dernier spécialiste. Si une liste obligatoire est vide, le visiteur voit un message explicatif. Publiez un formulaire `contact` indépendant de ces listes pour lui proposer un autre moyen de contact. Actualisez la page après avoir republié les fiches.

Studio affiche le délai de la prestation choisie. S’il change entre la page de la prestation et le formulaire, les deux délais sont affichés. La demande conserve les conditions affichées et les numéros de version de la prestation choisie. Les clients personnalisés doivent transmettre la valeur signée `offer.token` de l’option choisie dans `offers.<key>.current` et, le cas échéant, `offer.previous.token` dans `offers.<key>.previous`. Remplacez `<key>` par la clé du champ. Rechargez le formulaire après 24 heures.

Pour afficher un lien, utilisez `link_service=` sans valeur ou `link_service=house` pour une seule prestation. Omettez ce paramètre pour afficher le formulaire complet. Les anciens thèmes sans `offers` peuvent toujours transmettre des demandes, sans historique des conditions.

## Pièces jointes et autorisations

Un formulaire accepte jusqu’à deux champs de fichier, chacun contenant un PDF, JPEG ou PNG de 5 Mio maximum. Les images sont limitées à 25 mégapixels. Les fichiers sont stockés avec les données du site et téléchargés via le point de terminaison protégé des demandes. La validation ne comprend aucun antivirus. Limitez l’accès aux sauvegardes et définissez des règles de suppression.

Avec `leads:manage`, le personnel peut filtrer les demandes, télécharger les pièces jointes, changer l’état, ajouter des notes, réessayer l’envoi et supprimer les demandes. Une demande enregistrée conserve les libellés transmis, les champs visibles, la langue et les détails du consentement même après modification du formulaire.

## Connecter un canal

| Canal    | Paramètres du serveur                                                                                                                    |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Courriel | `FORM_SMTP_HOST`, `FORM_SMTP_PORT`, `FORM_SMTP_SECURITY`, `FORM_SMTP_USERNAME`, `FORM_SMTP_PASSWORD`, `FORM_EMAIL_FROM`, `FORM_EMAIL_TO` |
| Telegram | `FORM_TELEGRAM_BOT_TOKEN`, `FORM_TELEGRAM_CHAT_ID`                                                                                       |
| CRM      | `FORM_CRM_URL`, `FORM_CRM_TOKEN`                                                                                                         |

Configurez `FORM_ADMIN_URL` et uniquement les canaux prévus sur le serveur. Redémarrez l’API et testez avec un destinataire de test autorisé. Vérifiez l’historique des envois avant toute nouvelle tentative. Si un CRM a accusé réception mais que sa réponse s’est perdue, rapprochez d’abord les identifiants de demande. Comparez vues, progression par champ et envois terminés dans les [analyses](analytics.md).
