import { test, expect } from '@playwright/test';

test.describe('API Health & Integration', () => {
  test('should have healthy backend API', async ({ request }) => {
    const response = await request.get('http://localhost:8000/api/v1/health');
    expect(response.ok()).toBeTruthy();
    
    const data = await response.json();
    expect(data.status).toBe('healthy');
  });

  test('should have OpenAPI spec available', async ({ request }) => {
    const response = await request.get('http://localhost:8000/api/v1/openapi.json');
    expect(response.ok()).toBeTruthy();
    
    const data = await response.json();
    expect(data.openapi).toBeDefined();
    expect(data.info.title).toBe('REGIS');
  });

  test('should handle authentication flow via API', async ({ request }) => {
    const timestamp = Date.now();
    const email = `api-${timestamp}@example.com`;
    const password = 'TestPassword123!';
    
    // Register
    const registerResponse = await request.post('http://localhost:8000/api/v1/auth/register', {
      data: { email, password, full_name: 'API Test' },
    });
    expect(registerResponse.ok()).toBeTruthy();
    
    // Login
    const loginResponse = await request.post('http://localhost:8000/api/v1/auth/login', {
      data: { email, password },
    });
    expect(loginResponse.ok()).toBeTruthy();
    
    const tokens = await loginResponse.json();
    expect(tokens.access_token).toBeDefined();
    expect(tokens.refresh_token).toBeDefined();
    
    // Get current user
    const meResponse = await request.get('http://localhost:8000/api/v1/auth/me', {
      headers: { Authorization: `Bearer ${tokens.access_token}` },
    });
    expect(meResponse.ok()).toBeTruthy();
    
    const user = await meResponse.json();
    expect(user.email).toBe(email);
  });

  test('should list projects via API', async ({ request }) => {
    const timestamp = Date.now();
    const email = `project-${timestamp}@example.com`;
    const password = 'TestPassword123!';
    
    // Login
    await request.post('http://localhost:8000/api/v1/auth/register', {
      data: { email, password },
    });
    const loginResponse = await request.post('http://localhost:8000/api/v1/auth/login', {
      data: { email, password },
    });
    const tokens = await loginResponse.json();
    
    // List projects
    const listResponse = await request.get('http://localhost:8000/api/v1/projects', {
      headers: { Authorization: `Bearer ${tokens.access_token}` },
    });
    expect(listResponse.ok()).toBeTruthy();
    
    const projects = await listResponse.json();
    expect(projects.items).toBeDefined();
    expect(Array.isArray(projects.items)).toBeTruthy();
  });
});

test.describe('Frontend API Integration', () => {
  test('should load dashboard without critical errors', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('h1')).toBeVisible();
  });

  test('should navigate between pages', async ({ page }) => {
    await page.goto('/');
    await page.click('a[href="/agents"]');
    await expect(page.locator('h1')).toBeVisible();
    
    await page.click('a[href="/models"]');
    await expect(page.locator('h1')).toBeVisible();
    
    await page.goto('/runs');
    await expect(page.locator('h1')).toBeVisible();
  });
});