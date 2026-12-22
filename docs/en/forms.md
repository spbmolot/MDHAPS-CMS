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
