---
"@mdhaps/admin": minor
---

Require a verified source before importing public WordPress posts or feeds by domain.
Keep previews and images in short-lived, user-specific Redis storage until the editor
confirms draft creation. Existing transfer clients must send `rights: true` on preview
and apply, and `confirm: true` on apply. Domain transfers require `settings:manage`
and `content:write`. No database migration is required.
