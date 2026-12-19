import { test, expect } from '@playwright/test';

test.describe('Agents Management', () => {
  test('should display agents list', async ({ page }) => {
    await page.goto('/agents');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should have create agent button', async ({ page }) => {
    await page.goto('/agents');
    const createButton = page.locator('a[href="/agents/new"], button:has-text("Create"), button:has-text("New")');
    await expect(createButton.first()).toBeVisible();
  });
});

test.describe('Models Management', () => {
  test('should display models list', async ({ page }) => {
    await page.goto('/models');
    await expect(page.locator('h1')).toBeVisible();
  });
});

test.describe('Skills Management', () => {
  test('should display skills list', async ({ page }) => {
    await page.goto('/skills');
    await expect(page.locator('h1')).toBeVisible();
  });
});

test.describe('Runs Management', () => {
  test('should display runs list', async ({ page }) => {
    await page.goto('/runs');
    await expect(page.locator('h1')).toBeVisible();
  });
});

test.describe('Approvals Management', () => {
  test('should display approvals list', async ({ page }) => {
    await page.goto('/approvals');
    await expect(page.locator('h1')).toBeVisible();
  });
});

test.describe('Analytics', () => {
  test('should display analytics page', async ({ page }) => {
    await page.goto('/analytics');
    await expect(page.locator('h1')).toBeVisible();
  });
});

test.describe('Settings', () => {
  test('should display settings page', async ({ page }) => {
    await page.goto('/settings');
    await expect(page.locator('h1')).toBeVisible();
  });
});

test.describe('Responsive Design', () => {
  test('should work on mobile viewport', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should work on tablet viewport', async ({ page }) => {
    await page.setViewportSize({ width: 1024, height: 1366 });
    await page.goto('/');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should work on desktop viewport', async ({ page }) => {
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.goto('/');
    await expect(page.locator('h1')).toBeVisible();
  });
});