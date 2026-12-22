# Roles, permissions and sessions

## Choose the smallest useful role

In Users → Roles create a role, assign it to a test user and sign in through a separate browser profile. Changes apply on the next request. Reload open tabs. Check both allowed and denied actions, including direct access to a saved URL.

| Task                               | Permissions to review                                                                            |
| ---------------------------------- | ------------------------------------------------------------------------------------------------ |
| Write own drafts and upload images | `content:write:own`, `media:write:own`. Also permits reading other drafts and the media library. |
| Moderate comments                  | `comments:moderate`                                                                              |
| Inspect translations and SEO       | `content:read`, `versions:read`, `translations:read`                                             |
| Translate and publish              | `translations:write`, `translations:publish`. Original publication uses `content:publish`.       |
| Design forms or handle leads       | `forms:manage` and `leads:manage` are separate.                                                  |

Check inherited permissions after saving. A role that can read other drafts does not isolate clients. Use [separate sites](fleet.md) for that boundary. Review custom roles and inactive accounts after an upgrade.

## Browser sessions

The console uses session cookies and the `X-MDHAPS-Session` header. Use `apiFetch` in admin code. The access and refresh lifetimes default to 15 minutes and 7 days. Refresh tokens rotate on use. A profile password change closes other sessions. If login fails repeatedly, wait for the temporary limit to expire and inspect Redis and allowed browser origins.

## Integration keys

Under `/settings/api-keys` create a separate scoped key per service, set expiry and store the returned value in a secret manager. Check the key against one permitted request and one restricted request on a test site. Revoke replaced keys. Integration scopes cannot grant all interactive privileges. Inspect `/settings/audit-log` after changing access. See [API](api.md).
