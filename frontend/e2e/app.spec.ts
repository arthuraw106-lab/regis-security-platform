import { test, expect } from '@playwright/test';

test.describe('Frontend Pages', () => {
  test('should load dashboard page', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load agents page', async ({ page }) => {
    await page.goto('/agents');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load models page', async ({ page }) => {
    await page.goto('/models');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load skills page', async ({ page }) => {
    await page.goto('/skills');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load dictionary page', async ({ page }) => {
    await page.goto('/dictionary');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load analytics page', async ({ page }) => {
    await page.goto('/analytics');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load audit page', async ({ page }) => {
    await page.goto('/audit');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load settings page', async ({ page }) => {
    await page.goto('/settings');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load knowledge page', async ({ page }) => {
    await page.goto('/knowledge');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load runs page', async ({ page }) => {
    await page.goto('/runs');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should load approvals page', async ({ page }) => {
    await page.goto('/approvals');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should navigate via sidebar', async ({ page }) => {
    await page.goto('/');
    
    // Click on agents in sidebar
    await page.click('a[href="/agents"]');
    await expect(page).toHaveURL(/.*agents/);
    await expect(page.locator('h1')).toBeVisible();
    
    // Click on models
    await page.click('a[href="/models"]');
    await expect(page).toHaveURL(/.*models/);
    await expect(page.locator('h1')).toBeVisible();
    
    // Click on runs (if link exists)
    const runsLink = page.locator('a[href="/runs"]');
    if (await runsLink.count() > 0) {
      await runsLink.click();
      await expect(page).toHaveURL(/.*runs/);
      await expect(page.locator('h1')).toBeVisible();
    }
  });
});

test.describe('Navigation', () => {
  test('should have sidebar with navigation items', async ({ page }) => {
    await page.goto('/');
    
    await expect(page.locator('nav')).toBeVisible();
    // Check for at least the main nav items using first() to avoid strict mode violations
    await expect(page.locator('a[href="/agents"]').first()).toBeVisible();
    await expect(page.locator('a[href="/models"]').first()).toBeVisible();
    await expect(page.locator('a[href="/skills"]').first()).toBeVisible();
    // runs link may not exist in sidebar, check if it does
    const runsLink = page.locator('a[href="/runs"]');
    if (await runsLink.count() > 0) {
      await expect(runsLink.first()).toBeVisible();
    }
  });
});