# Security policy

[English](docs/en/security.md) · [Русский](docs/ru/security.md) · [العربية](docs/ar/security.md) · [Deutsch](docs/de/security.md) · [Español](docs/es/security.md) · [Français](docs/fr/security.md) · [हिन्दी](docs/hi/security.md) · [日本語](docs/ja/security.md) · [Português](docs/pt/security.md) · [中文](docs/zh/security.md)

## Private reports

Use [GitHub private vulnerability reporting](https://github.com/spbmolot/MDHAPS-CMS/security/advisories/new) when enabled. If the private form is unavailable, request a private contact from the repository owner. Keep technical details out of public issues, pull requests and chat. Never send real credentials, database dumps, personal data or customer archives.

Include the commit or release, installation method, affected component, role and required permissions. Describe impact and the smallest reproduction using fictional data on your own test installation. Remove tokens, cookies, IP addresses and secrets from logs. Coordinate disclosure with maintainers.

## Supported code

Security fixes target the latest code on `master`. Before upgrading, follow the [recovery procedure](docs/en/recovery.md). On suspected exposure revoke affected keys and sessions, rotate secrets, preserve restricted logs and review the audit log.
