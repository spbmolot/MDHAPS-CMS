import { expect, test } from '@playwright/test'
import { ADMIN_EMAIL, ADMIN_PASSWORD, API_URL, SITE_URL } from './env'

// Needs Meilisearch next to the API (MEILISEARCH_URL); CI starts one
test('readers find a published post with the site search, but not a draft', async ({ page, request }) => {
  const word = `quokka${Date.now()}`

  const login = await request.post(`${API_URL}/api/auth/login`, {
    data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD },
  })
  expect(login.ok()).toBeTruthy()
  const headers = { Authorization: `Bearer ${(await login.json()).access_token}` }

  for (const [slug, status] of [
    [`${word}-published`, 'published'],
    [`${word}-draft`, 'draft'],
  ]) {
    const created = await request.post(`${API_URL}/api/content/post`, {
      headers,
      data: {
        content_type_id: 'post',
        slug,
        status,
        fields: { title: `About ${word} (${status})`, body: `<p>The ${word} lives on an island.</p>` },
      },
    })
    expect(created.status()).toBe(201)
  }

  // Search from the header of any page
  await page.goto(SITE_URL)
  const box = page.getByRole('searchbox', { name: 'Search' })
  await box.fill(word)
  await box.press('Enter')
  await expect(page).toHaveURL(/\/search\?q=/)

  // Indexing is asynchronous: repeat the search until the post shows up
  await expect(async () => {
    await page.reload()
    await expect(page.getByText('Found: 1')).toBeVisible({ timeout: 1_000 })
  }).toPass({ timeout: 20_000 })

  const link = page.getByRole('link', { name: `About ${word} (published)` })
  await expect(link).toBeVisible()
  await expect(page.getByText(`About ${word} (draft)`)).toHaveCount(0)
  // the matching words are highlighted
  await expect(page.locator('mark', { hasText: word }).first()).toBeVisible()

  await link.click()
  await expect(page).toHaveURL(`${SITE_URL}/blog/${word}-published`)
})
