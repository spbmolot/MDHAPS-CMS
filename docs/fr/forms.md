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

## Catalogue et confirmation

Chaque requête renvoie au plus 50 choix. La recherche porte sur le titre publié dans la langue du visiteur ou sur le slug. Remplacez `version` par la version du formulaire. Pour chercher une personne, utilisez `kind=specialist`. Transmettez `next_cursor` tel quel dans `cursor` et repartez du début si la recherche change.

```http
GET /api/public/forms/consultation/options?locale=fr&kind=service&version=1&q=maison
```

Envoyez `catalog_version=2` et les valeurs signées pour chaque prestation et spécialiste sélectionné. En cas de `409 offer_changed`, affichez les deux versions de `detail.option.offer`. Envoyez les deux signatures et `offers.<key>.confirmed=true` uniquement après accord. Sans comparaison, rechargez le formulaire. Si le délai passe de 12 à 16 semaines après l’envoi, la demande conserve 12 semaines.

## Transmettre les conditions au CRM

Par défaut, `v1` envoie les réponses sans pièces jointes. Pour `v2`, indiquez les clés exactes du formulaire. L’événement `lead.created` conserve `id`, `locale` et `form_version`. Seules les réponses autorisées figurent dans `values` et les noms, délais et versions acceptés dans `offers`. Une liste vide exclut les deux. Fichiers, signatures, anciennes conditions et notes internes sont exclus.

```dotenv
FORM_CRM_EVENT_VERSION=v2
FORM_CRM_FIELDS=service,specialist,email
FORM_CRM_IDEMPOTENT=false
```

Le destinataire HTTPS doit enregistrer la demande et sa clé unique `Idempotency-Key`, égale à `id`, dans la même transaction. En cas de répétition, il confirme le succès sans créer de ligne. Activez `FORM_CRM_IDEMPOTENT=true` uniquement après avoir testé la perte de réponse.

Par défaut, une issue incertaine suspend la livraison en état `reconcile`. Cherchez dans le CRM l’identifiant de la fiche. Si la demande existe, confirmez la réception. Autorisez un nouvel envoi uniquement si son absence est certaine. En cas de doute, laissez la vérification en attente. Une modification de l’adresse ou des paramètres peut bloquer le renvoi.
