# Forms, leads and delivery

## Create a consultation form

1. With `forms:manage` open `/forms`. In Studio publish at least one service and one specialist. Choose the consultation template and keep `consultation` for automatic links. On a site without a catalogue use the feedback template. The address becomes fixed after saving.
2. Arrange fields by dragging or using arrows. Make the phone field depend on a contact selector above it. An email choice should show only the email field. Update dependent rules before removing an option. Check labels, required fields and consent text in every target language.
3. Test all branches in Preview. This neither records a view nor creates a lead. Enable accepting submissions and save. Open the form from the public site and make a real test submission with fictional data. Check that hidden responses are absent.

Check the editor warning before unpublishing the last service or specialist. If a required list has no options, visitors see an explanation. Publish a separate `contact` form without these dependencies to offer another way to get in touch. Reload the page after restoring catalog entries.

Studio displays the duration for the selected service. If it changes between the service page and the form, visitors see both versions. The lead stores the displayed terms and version numbers for the selected service. Custom clients must send the selected option’s signed `offer.token` as `offers.<key>.current` and, when available, `offer.previous.token` as `offers.<key>.previous`. Replace `<key>` with the field key. Fetch the form again after 24 hours.

To render a link, use an empty `link_service=` or request one service with `link_service=house`. Omit this parameter when rendering the full form. Earlier themes without `offers` can still submit leads, which have no recorded terms.

## Attachments and permissions

A form accepts up to two file fields, each with one PDF, JPEG or PNG up to 5 MiB. The image limit is 25 megapixels. Uploaded files are stored with the site data and downloaded through the protected lead endpoint. File validation does not include antivirus scanning. Restrict backup access and define a deletion policy.

Staff with `leads:manage` can filter submissions, download attachments, update status, add notes, retry delivery and delete leads. A saved lead keeps the submitted labels, visible fields, language and consent details even if the form is later changed.

## Connect a channel

| Channel  | Server settings                                                                                                                          |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Email    | `FORM_SMTP_HOST`, `FORM_SMTP_PORT`, `FORM_SMTP_SECURITY`, `FORM_SMTP_USERNAME`, `FORM_SMTP_PASSWORD`, `FORM_EMAIL_FROM`, `FORM_EMAIL_TO` |
| Telegram | `FORM_TELEGRAM_BOT_TOKEN`, `FORM_TELEGRAM_CHAT_ID`                                                                                       |
| CRM      | `FORM_CRM_URL`, `FORM_CRM_TOKEN`                                                                                                         |

Configure `FORM_ADMIN_URL` and only the intended channels in server settings. Restart the API and test with an approved test recipient. Check the delivery history before retrying. If a CRM acknowledged a request but its response was lost, reconcile the lead identifier first. Compare views, field progress and completed submissions in [analytics](analytics.md).

## Catalog and confirmation

Each request returns up to 50 options. Search matches the published title in the visitor’s language or the slug. Replace `version` with the form version in this example. Use `kind=specialist` to find staff. Pass `next_cursor` unchanged as `cursor` and start over when the query changes.

```http
GET /api/public/forms/consultation/options?locale=fr&kind=service&version=1&q=maison
```

Send `catalog_version=2` and signed values for each chosen service and specialist. On `409 offer_changed`, show both versions from `detail.option.offer`. Send both signatures and `offers.<key>.confirmed=true` only after the visitor agrees. Reload the form if no comparison is available. If the duration changes from 12 to 16 weeks after submission, the lead still says 12.

## Deliver terms to a CRM

The default `v1` sends answers without attachments. For `v2`, list exact field keys from your form. The `lead.created` event retains `id`, `locale` and `form_version`. Only permitted answers appear in `values` and agreed names, durations and versions in `offers`. An empty list excludes both. Files, signatures, earlier terms and staff notes are excluded.

```dotenv
FORM_CRM_EVENT_VERSION=v2
FORM_CRM_FIELDS=service,specialist,email
FORM_CRM_IDEMPOTENT=false
```

The HTTPS receiver must store the lead and its unique `Idempotency-Key`, equal to `id`, in one transaction. On a repeat it should return success without inserting another row. Enable `FORM_CRM_IDEMPOTENT=true` only after testing a lost response.

By default an uncertain outcome pauses delivery in `reconcile`. Look up the ID from the lead card in the CRM. Mark it received if present. Authorize another attempt only if you verify it is missing. If unsure, leave it pending review. Changes to the address or settings can block a retry.
