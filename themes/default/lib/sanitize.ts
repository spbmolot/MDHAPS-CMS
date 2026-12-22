import 'server-only';
import sanitizeHtml from 'sanitize-html';

/**
 * Clean rich text from the CMS before rendering it with dangerouslySetInnerHTML.
 * Keeps what the admin editor (Tiptap) produces and drops scripts, event handlers
 * and javascript: URLs, so an editor account cannot inject code into the site.
 */
export function sanitizeRichText(html: string): string {
  return sanitizeHtml(html, {
    allowedTags: [...sanitizeHtml.defaults.allowedTags, 'img', 'h1', 'h2', 's', 'u'],
    allowedAttributes: {
      a: ['href', 'name', 'target', 'rel'],
      img: ['src', 'alt', 'title', 'width', 'height'],
      '*': ['style'],
    },
    // Only the text alignment the editor sets
    allowedStyles: {
      '*': { 'text-align': [/^(left|right|center|justify)$/] },
    },
    allowedSchemes: ['http', 'https', 'mailto', 'tel'],
    allowedSchemesByTag: { img: ['http', 'https', 'data'] },
    transformTags: {
      a: sanitizeHtml.simpleTransform('a', { rel: 'noopener noreferrer' }),
    },
  });
}

/** Extract a short text preview when an editor didn't write a separate excerpt. */
export function plainExcerpt(body: string): string {
  if (typeof body !== 'string') return '';
  return sanitizeHtml(body.replace(/<\/(p|li|div|h[1-6])>|<br\s*\/?>/gi, ' '), {
    allowedTags: [],
    allowedAttributes: {},
  })
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 350);
}
