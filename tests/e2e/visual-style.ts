import { expect, type Locator } from '@playwright/test';

// Firefox and WebKit can report a fractional computed font size under CSS zoom.
// Check the exact setting, then compare with a reference at the same canvas zoom.
export async function expectPreviewHeadingSize(
  heading: Locator,
  layer: 'project' | 'desktop' | 'tablet' | 'mobile',
  px: number
) {
  const key = layer === 'project' ? '--project-headingSize' : `--v-${layer}-headingSize`;
  await expect(heading).toHaveCSS(key, `${px}px`);
  await expect
    .poll(
      () =>
        heading.evaluate((element, size) => {
          const canvas = element.closest('[data-testid="visual-page"]');
          if (!canvas) throw new Error('Expected a heading inside the visual editor');
          const reference = document.createElement('span');
          reference.style.cssText = `position:absolute;visibility:hidden;pointer-events:none;font-size:${size}px !important`;
          canvas.appendChild(reference);
          try {
            const expected = getComputedStyle(reference).fontSize;
            const actual = getComputedStyle(element).fontSize;
            return actual === expected ? 'match' : `expected ${expected}, received ${actual}`;
          } finally {
            reference.remove();
          }
        }, px),
      { message: `Check ${layer} heading size of ${px}px at preview zoom` }
    )
    .toBe('match');
}
