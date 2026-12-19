/**
 * REGIS API Client Wrapper
 * 
 * Provides authentication, token management, and React hooks for the generated API client.
 * This is the main entry point for frontend code to interact with the REGIS backend.
 */

import { 
  OpenAPI, 
  type OpenAPIConfig,
} from './client/core/OpenAPI';

// Models
export * from './client/models';

// Services
import { 
  AgentsService,
  ApiKeysService,
  ApprovalRequestsService,
  AssessmentsService,
  AssetsService,
  AttemptTokensService,
  AuditLogsService,
  AuditVerificationService,
  AuthService,
  ChatService,
  DefaultService,
  DictionaryService,
  EventsService,
  HealthService,
  IdempotencyService,
  KnowledgeGraphService,
  NotificationsService,
  OpenaiFacadeService,
  OrganizationsService,
  ProjectsService,
  ProviderCredentialsService,
  ScopesService,
  SearchService,
  SkillsService,
  TasksService,
  UsageService,
  UsageRecordsService,
  UsersService,
  WebhooksService,
} from './client/services';

// ============================================================================
// Configuration
// ============================================================================

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

export const apiConfig: OpenAPIConfig = {
  BASE: API_BASE_URL,
  VERSION: '0.1.0',
  WITH_CREDENTIALS: true,
  CREDENTIALS: 'include',
  HEADERS: {
    'Content-Type': 'application/json',
  },
};

// Initialize OpenAPI config
Object.assign(OpenAPI, apiConfig);

// ============================================================================
// Token Storage
// ============================================================================

const TOKEN_STORAGE_KEY = 'regis_auth_token';
const REFRESH_TOKEN_STORAGE_KEY = 'regis_refresh_token';

export interface AuthTokens {
  accessToken: string;
  refreshToken: string;
  expiresIn: number;
}

function getStoredTokens(): AuthTokens | null {
  if (typeof window === 'undefined') return null;
  
  const accessToken = localStorage.getItem(TOKEN_STORAGE_KEY);
  const refreshToken = localStorage.getItem(REFRESH_TOKEN_STORAGE_KEY);
  const expiresAt = localStorage.getItem(`${TOKEN_STORAGE_KEY}_expires`);
  
  if (!accessToken || !refreshToken || !expiresAt) return null;
  
  return {
    accessToken,
    refreshToken,
    expiresIn: parseInt(expiresAt, 10) - Date.now(),
  };
}

function storeTokens(tokens: AuthTokens): void {
  if (typeof window === 'undefined') return;
  
  localStorage.setItem(TOKEN_STORAGE_KEY, tokens.accessToken);
  localStorage.setItem(REFRESH_TOKEN_STORAGE_KEY, tokens.refreshToken);
  localStorage.setItem(`${TOKEN_STORAGE_KEY}_expires`, String(Date.now() + tokens.expiresIn * 1000));
}

function clearTokens(): void {
  if (typeof window === 'undefined') return;
  
  localStorage.removeItem(TOKEN_STORAGE_KEY);
  localStorage.removeItem(REFRESH_TOKEN_STORAGE_KEY);
  localStorage.removeItem(`${TOKEN_STORAGE_KEY}_expires`);
}

function isTokenExpired(tokens: AuthTokens | null): boolean {
  if (!tokens) return true;
  // Consider token expired if less than 30 seconds remaining
  return tokens.expiresIn < 30000;
}

// ============================================================================
// Authentication Helpers
// ============================================================================

export async function login(email: string, password: string): Promise<UserRead> {
  const response = await auth.loginApiV1AuthLoginPost({ email, password });

  storeTokens({
    accessToken: response.access_token,
    refreshToken: response.refresh_token,
    expiresIn: response.expires_in,
  });

  // Update OpenAPI config with new token
  OpenAPI.TOKEN = response.access_token;

  return getCurrentUser();
}

export async function register(data: UserCreate): Promise<UserRead> {
  await auth.registerApiV1AuthRegisterPost(data);

  // Auto-login after registration
  return login(data.email, data.password);
}

export async function logout(): Promise<void> {
  try {
    await auth.revokeAllSessionsApiV1AuthSessionsDelete({ exclude_current: false });
  } catch {
    // Ignore errors on logout
  } finally {
    clearTokens();
    OpenAPI.TOKEN = undefined;
  }
}

export async function refreshAccessToken(): Promise<string | null> {
  const tokens = getStoredTokens();
  if (!tokens?.refreshToken) return null;

  try {
    const response = await auth.refreshTokenApiV1AuthRefreshPost({ refresh_token: tokens.refreshToken });

    storeTokens({
      accessToken: response.access_token,
      refreshToken: response.refresh_token,
      expiresIn: response.expires_in,
    });

    OpenAPI.TOKEN = response.access_token;
    return response.access_token;
  } catch {
    clearTokens();
    OpenAPI.TOKEN = undefined;
    return null;
  }
}

export async function getCurrentUser(): Promise<UserRead> {
  return auth.getCurrentUserInfoApiV1AuthMeGet();
}

export async function ensureAuthenticated(): Promise<UserRead | null> {
  const tokens = getStoredTokens();
  
  if (!tokens) return null;
  
  // Set token on OpenAPI config
  OpenAPI.TOKEN = tokens.accessToken;
  
  // Refresh if needed
  if (isTokenExpired(tokens)) {
    const newToken = await refreshAccessToken();
    if (!newToken) return null;
  }
  
  try {
    return await getCurrentUser();
  } catch {
    clearTokens();
    OpenAPI.TOKEN = undefined;
    return null;
  }
}

export function getAccessToken(): string | null {
  const tokens = getStoredTokens();
  return tokens?.accessToken ?? null;
}

export function isAuthenticated(): boolean {
  const tokens = getStoredTokens();
  return tokens !== null && !isTokenExpired(tokens);
}

// ============================================================================
// Request Interceptor for Auto Token Refresh
// ============================================================================

let isRefreshing = false;
let refreshPromise: Promise<string | null> | null = null;

export async function authenticatedRequest<T>(
  requestFn: () => Promise<T>
): Promise<T> {
  const tokens = getStoredTokens();
  
  if (tokens?.accessToken) {
    OpenAPI.TOKEN = tokens.accessToken;
  }
  
  try {
    return await requestFn();
  } catch (error: unknown) {
    // Check if it's a 401 error
    const is401 = error instanceof Response && error.status === 401;
    const is401Error = error && typeof error === 'object' && 'status' in error && (error as { status: number }).status === 401;
    
    if ((is401 || is401Error) && tokens?.refreshToken && !isRefreshing) {
      isRefreshing = true;
      refreshPromise = refreshAccessToken();
      
      try {
        const newToken = await refreshPromise;
        if (newToken) {
          OpenAPI.TOKEN = newToken;
          return await requestFn();
        }
      } finally {
        isRefreshing = false;
        refreshPromise = null;
      }
    }
    
    throw error;
  }
}

// ============================================================================
// Export all models and services for convenience
// ============================================================================

// Models are already exported via `export * from './client/models'` above

// Create singleton client instance
import { RegisClient } from './client/RegisClient';
const client = new RegisClient({
  BASE: process.env.NEXT_PUBLIC_API_BASE_URL || '',
});

// Export service instances (not classes)
export const agents = client.agents;
export const apiKeys = client.apiKeys;
export const approvalRequests = client.approvalRequests;
export const assessments = client.assessments;
export const assets = client.assets;
export const attemptTokens = client.attemptTokens;
export const auditLogs = client.auditLogs;
export const auditVerification = client.auditVerification;
export const auth = client.auth;
export const chat = client.chat;
export const defaultService = client.default;
export const dictionary = client.dictionary;
export const events = client.events;
export const health = client.health;
export const idempotency = client.idempotency;
export const knowledgeGraph = client.knowledgeGraph;
export const notifications = client.notifications;
export const openaiFacade = client.openaiFacade;
export const organizations = client.organizations;
export const projects = client.projects;
export const providerCredentials = client.providerCredentials;
export const scopes = client.scopes;
export const search = client.search;
export const skills = client.skills;
export const tasks = client.tasks;
export const usage = client.usage;
export const usageRecords = client.usageRecords;
export const users = client.users;
export const webhooks = client.webhooks;

// Also export the client itself for advanced usage
export { client as regisClient };