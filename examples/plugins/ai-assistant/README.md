# AI Assistant

The MDHAPS plugin proposes translations, rewrites, SEO and Open Graph tags,
and image descriptions. A person reviews the result and chooses when to save.
The plugin never writes to the CMS.

| Button            | Where                          | What it does                                                            |
| ----------------- | ------------------------------ | ----------------------------------------------------------------------- |
| AI translate      | translation editor             | Fills the translation draft from the original text                      |
| Rewrite           | content editor                 | Previews a new tone for a selected field, including text in page blocks |
| Generate SEO      | content editor                 | Fills meta title, description and Open Graph text                       |
| Generate alt text | media library (image selected) | Fills the alt-text input from the image itself (vision)                 |

## Providers

One OpenAI-compatible client serves both providers:

- **ollama** — a local or remote [Ollama](https://ollama.com) server. Use its
  OpenAI-compatible endpoint: base URL `http://localhost:11434/v1` (the `/v1`
  matters), no API key needed. Example models: `llama3.1` for text, `llava` for
  vision.
- **openai-compatible** — OpenAI itself or any API with the same
  `POST /chat/completions` shape (OpenRouter, vLLM, LM Studio, …). Base URL
  e.g. `https://api.openai.com/v1`, API key required, sent as
  `Authorization: Bearer`. Example models: `gpt-4o-mini` (both text and vision).

## Settings

| setting                | meaning                                                                                            |
| ---------------------- | -------------------------------------------------------------------------------------------------- |
| `provider`             | `ollama` or `openai-compatible` — informational, the client is the same                            |
| `baseUrl`              | endpoint root **without** `/chat/completions`; Ollama: `http://localhost:11434/v1`                 |
| `apiKey`               | optional for Ollama; stored masked, never logged                                                   |
| `model`                | chat model for translations and SEO (required)                                                     |
| `temperature`          | default 0.3 — low, translations should be deterministic                                            |
| `visionModel`          | multimodal model for alt texts; without it the alt-text button answers with an `unsupported` error |
| `allowPrivateNetworks` | see below — **keep off on public sites**                                                           |

## Requirements and limits

- **The media URL must be reachable from the plugin-host machine.** The admin
  sends an absolute URL built on the site's public origin; in production the
  plugin host downloads the image over the public domain. If uploads sit
  behind authentication or an internal address the alt-text generation will
  fail with `fetch_error`.
- Images: max 25 MB. A declared `content-length` above the limit is rejected
  before downloading; the stream is cut off as soon as the limit is exceeded.
  Only `image/*` content types are accepted.
- LLM requests time out after 110 s (below the API route proxy timeout of
  120 s); there are no retries — click the button again.
- A translation suggestion sets the form to Draft. Review the result and status
  before saving. Saving Draft over an existing published translation takes that
  translation offline until you publish it again.
- Rewrites use `POST /api/ext/ai-assistant/rewrite`. Pass a single `text` value
  (1–30,000 characters) and a `tone` of `neutral`, `formal`, `friendly` or
  `concise`. The editor shows the suggested text first. Applying it to the field
  is a separate step. Editing the source invalidates the suggestion.
- The SEO action uses text from nested fields. The editor stores social previews
  in `meta.og_title` and `meta.og_description`. The theme falls back to the
  localized title and description when the social preview is empty.
- The admin sends text from objects, lists and blocks as a flat dictionary
  with keys such as `blocks.0.button.label`. It applies suggestions to the
  corresponding fields and preserves the block order, types, media, link
  destinations and other non-text values. The plugin itself translates the
  string values of this dictionary. Review rich text after translation since
  the model relies on prompt instructions to preserve HTML.
- SEO: meta title ≤ 70 and description ≤ 170 characters (hard cut after the
  model's own 60/160 targets).

## `allowPrivateNetworks` and SSRF

The alt-text route downloads an arbitrary URL at an editor's request, and
editors are not a trusted role. By default the plugin refuses hosts in
private/loopback/link-local ranges: `localhost` (any case, with or without a
trailing dot), `*.localhost`, `*.local`, `*.internal`, `127.0.0.0/8`,
`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`,
`100.64.0.0/10`, `0.0.0.0/8`, multicast/reserved, `::1`, `::`, `fc00::/7`,
`fe80::/10`, and IPv4-mapped/IPv4-compatible IPv6 (`::ffff:a.b.c.d`) in any
hex or compressed form. Decimal, hex and octal IPv4 literals
(`http://2130706433/`, `http://0x7f000001/`, `http://127.1/`) are canonicalized
to dotted decimal by the WHATWG URL parser and blocked by the same rules.
Refusals answer with the structured error `forbidden_url`.

**Redirects are followed with re-validation.** Fetching uses
`redirect: 'manual'` and follows `Location` itself — at most 5 hops. Every
target, relative ones included, is resolved against the current URL and passes
the full scheme + private-host check before the next request, so a public host
cannot smuggle the fetcher into `http://127.0.0.1/...` with a 30x. Chains
longer than 5 hops answer `too_many_redirects`; non-http(s) targets answer
`forbidden_url`.

**Known limitation (v1):** the check looks at the URL hostname as written —
there is no DNS resolution check, so a public hostname that resolves to a
private address (or DNS rebinding) is not caught. In practice the admin sends
the CMS's own media domain, but do not treat this as a complete SSRF defence.

Enable `allowPrivateNetworks` only when the whole CMS is internal — e.g. a dev
machine where media is served from `localhost` and Ollama runs locally. That
is exactly the default development setup; on a public production site keep it
off.

## Errors

Failures never break the admin forms: every route answers status 200 with
`{ "error": { "code", "message" } }`. Codes: `bad_request` (malformed
payload), `unsupported` (feature not configured), `llm_error` (model API
error/timeout), `bad_response` (unusable model output), `fetch_error` (image
download failed), `forbidden_url` (private network address or a non-http(s)
redirect target), `too_many_redirects` (redirect chain over 5 hops).
