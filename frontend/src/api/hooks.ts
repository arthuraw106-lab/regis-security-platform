/**
 * React Hooks for REGIS API
 * 
 * Provides easy-to-use hooks for authentication, data fetching, and mutations.
 * Uses the generated API client with correct method signatures.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import {
  login,
  logout,
  register,
  getCurrentUser,
  ensureAuthenticated,
  isAuthenticated,
  getAccessToken,
  authenticatedRequest,
  type UserRead,
  type TaskStatus,
  type TaskRunStatus,
  type SkillCategory,
  type SkillStatus,
  type ApprovalStatus,
  type AgentStatus,
  type AgentVersionStatus,
  type AgentRunStatus,
  type ScopeStatus,
  type AssessmentKind,
  type AssessmentStatus,
  type FindingSeverity,
  type FindingStatus,
  type ReportStatus,
  projects,
  agents,
  tasks,
  skills,
  scopes,
  notifications,
  webhooks,
  providerCredentials,
  approvalRequests,
  auditLogs,
  usage,
  dictionary,
  knowledgeGraph,
  search,
  assessments,
} from './index';
import { useTaskRunRealtime } from '@/hooks/use-realtime';

// ============================================================================
// Authentication Hooks
// ============================================================================

/**
 * Hook to manage authentication state
 */
export function useAuth() {
  const [user, setUser] = useState<UserRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const initialized = useRef(false);

  const checkAuth = useCallback(async () => {
    try {
      const currentUser = await ensureAuthenticated();
      setUser(currentUser);
      setError(null);
    } catch (err) {
      setUser(null);
      setError(err instanceof Error ? err : new Error('Authentication failed'));
    } finally {
      setLoading(false);
      initialized.current = true;
    }
  }, []);

  useEffect(() => {
    if (!initialized.current) {
      checkAuth();
    }
  }, [checkAuth]);

  const signIn = useCallback(async (email: string, password: string) => {
    setLoading(true);
    setError(null);
    try {
      const userData = await login(email, password);
      setUser(userData);
      return userData;
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Login failed'));
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  const signUp = useCallback(async (data: { email: string; password: string; full_name?: string }) => {
    setLoading(true);
    setError(null);
    try {
      const userData = await register(data);
      setUser(userData);
      return userData;
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Registration failed'));
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  const signOut = useCallback(async () => {
    setLoading(true);
    try {
      await logout();
      setUser(null);
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Logout failed'));
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const userData = await getCurrentUser();
      setUser(userData);
      return userData;
    } catch {
      setUser(null);
      return null;
    }
  }, []);

  return {
    user,
    loading,
    error,
    isAuthenticated: !!user,
    signIn,
    signUp,
    signOut,
    refreshUser,
    checkAuth,
  };
}

/**
 * Hook to get current access token
 */
export function useAccessToken(): string | null {
  const [token, setToken] = useState<string | null>(null);

  useEffect(() => {
    const updateToken = () => {
      setToken(getAccessToken());
    };

    updateToken();
    
    // Listen for storage changes (e.g., login in another tab)
    const handleStorageChange = (e: StorageEvent) => {
      if (e.key === 'regis_auth_token' || e.key === 'regis_refresh_token') {
        updateToken();
      }
    };
    
    window.addEventListener('storage', handleStorageChange);
    return () => window.removeEventListener('storage', handleStorageChange);
  }, []);

  return token;
}

// ============================================================================
// Data Fetching Hooks
// ============================================================================

interface UseQueryOptions<T> {
  enabled?: boolean;
  retry?: number;
  retryDelay?: number;
  onSuccess?: (data: T) => void;
  onError?: (error: Error) => void;
}

interface UseQueryResult<T> {
  data: T | null;
  loading: boolean;
  error: Error | null;
  refetch: () => Promise<void>;
}

function sleep(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms));
}

export function useQuery<T>(
  queryKey: string,
  queryFn: () => Promise<T>,
  options: UseQueryOptions<T> = {}
): UseQueryResult<T> {
  const { enabled = true, retry = 3, retryDelay = 1000, onSuccess, onError } = options;
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const execute = useCallback(async (isRetry = false) => {
    if (!enabled && !isRetry) return;

    // Abort previous request
    if (abortRef.current) {
      abortRef.current.abort();
    }
    abortRef.current = new AbortController();

    setLoading(true);
    setError(null);

    let attempt = 0;
    while (attempt <= retry) {
      try {
        const result = await authenticatedRequest(queryFn);
        setData(result);
        setError(null);
        onSuccess?.(result);
        break;
      } catch (err) {
        attempt++;
        if (attempt > retry || abortRef.current?.signal.aborted) {
          const error = err instanceof Error ? err : new Error('Query failed');
          setError(error);
          onError?.(error);
          break;
        }
        await sleep(retryDelay * attempt);
      } finally {
        if (attempt > retry || !isRetry) {
          setLoading(false);
        }
      }
    }
  }, [enabled, queryFn, retry, retryDelay, onSuccess, onError]);

  useEffect(() => {
    execute();
    return () => {
      if (abortRef.current) {
        abortRef.current.abort();
      }
    };
  }, [execute]);

  return {
    data,
    loading,
    error,
    refetch: () => execute(true),
  };
}

/**
 * Hook for mutations (POST, PUT, PATCH, DELETE)
 */
interface UseMutationOptions<TData, TVariables> {
  onSuccess?: (data: TData, variables: TVariables) => void;
  onError?: (error: Error, variables: TVariables) => void;
  onSettled?: (data: TData | null, error: Error | null, variables: TVariables) => void;
}

interface UseMutationResult<TData, TVariables> {
  mutate: (variables: TVariables) => Promise<TData>;
  mutateAsync: (variables: TVariables) => Promise<TData>;
  loading: boolean;
  error: Error | null;
  data: TData | null;
}

export function useMutation<TData, TVariables>(
  mutationFn: (variables: TVariables) => Promise<TData>,
  options: UseMutationOptions<TData, TVariables> = {}
): UseMutationResult<TData, TVariables> {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [data, setData] = useState<TData | null>(null);
  const dataRef = useRef(data);
  const errorRef = useRef(error);

  useEffect(() => {
    dataRef.current = data;
  }, [data]);

  useEffect(() => {
    errorRef.current = error;
  }, [error]);

  const mutate = useCallback(
    async (variables: TVariables): Promise<TData> => {
      setLoading(true);
      setError(null);
      try {
        const result = await authenticatedRequest(() => mutationFn(variables));
        setData(result);
        options.onSuccess?.(result, variables);
        return result;
      } catch (err) {
        const error = err instanceof Error ? err : new Error('Mutation failed');
        setError(error);
        options.onError?.(error, variables);
        throw error;
      } finally {
        setLoading(false);
        options.onSettled?.(dataRef.current, errorRef.current, variables);
      }
    },
    [mutationFn, options]
  );

  return {
    mutate,
    mutateAsync: mutate,
    loading,
    error,
    data,
  };
}

// ============================================================================
// Specific API Hooks
// ============================================================================

// Projects
export function useProjects(page = 1, pageSize = 20) {
  return useQuery(
    `projects:${page}:${pageSize}`,
    () => projects.listProjectsApiV1ProjectsGet({ page, pageSize }),
    { enabled: isAuthenticated() }
  );
}

export function useProject(projectId: string) {
  return useQuery(
    `project:${projectId}`,
    () => projects.getProjectApiV1ProjectsProjectIdGet({ projectId }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useCreateProject() {
  return useMutation(
    (data: Parameters<typeof projects.createProjectApiV1ProjectsPost>[0]) =>
      projects.createProjectApiV1ProjectsPost(data)
  );
}

export function useUpdateProject(projectId: string) {
  return useMutation(
    (data: Parameters<typeof projects.updateProjectApiV1ProjectsProjectIdPatch>[0]) =>
      projects.updateProjectApiV1ProjectsProjectIdPatch({ projectId, ...data })
  );
}

export function useDeleteProject(projectId: string) {
  return useMutation(
    () => projects.deleteProjectApiV1ProjectsProjectIdDelete({ projectId })
  );
}

// Agents
export function useAgents(projectId: string, page = 1, pageSize = 20, status?: string) {
  return useQuery(
    `agents:${projectId}:${page}:${pageSize}:${status ?? 'all'}`,
    () => agents.listAgentsApiV1ProjectsProjectIdAgentsGet({
      projectId,
      status: status as AgentStatus | null | undefined,
      limit: pageSize,
      offset: (page - 1) * pageSize,
    }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useAgent(projectId: string, agentId: string) {
  return useQuery(
    `agent:${projectId}:${agentId}`,
    () => agents.getAgentApiV1ProjectsProjectIdAgentsAgentIdGet({
      agentId,
      projectId,
    }),
    { enabled: isAuthenticated() && !!projectId && !!agentId }
  );
}

export function useCreateAgent(projectId: string) {
  return useMutation(
    (data: Parameters<typeof agents.createAgentApiV1ProjectsProjectIdAgentsPost>[0]) =>
      agents.createAgentApiV1ProjectsProjectIdAgentsPost({ projectId, ...data })
  );
}

export function useUpdateAgent(projectId: string, agentId: string) {
  return useMutation(
    (data: Parameters<typeof agents.updateAgentApiV1ProjectsProjectIdAgentsAgentIdPatch>[0]) =>
      agents.updateAgentApiV1ProjectsProjectIdAgentsAgentIdPatch({ projectId, agentId, ...data })
  );
}

export function useDeleteAgent(projectId: string, agentId: string) {
  return useMutation(
    () => agents.deleteAgentApiV1ProjectsProjectIdAgentsAgentIdDelete({ projectId, agentId })
  );
}

// Tasks
export function useTasks(projectId: string, page = 1, pageSize = 20, status?: string) {
  return useQuery(
    `tasks:${projectId}:${page}:${pageSize}:${status ?? 'all'}`,
    () => tasks.listTasksApiV1ProjectsProjectIdTasksGet({ projectId, page, pageSize, status: status as TaskStatus | undefined }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useTask(projectId: string, taskId: string) {
  return useQuery(
    `task:${projectId}:${taskId}`,
    () => TasksService.getTaskApiV1ProjectsProjectIdTasksTaskIdGet({ taskId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!taskId }
  );
}

export function useCreateTask(projectId: string) {
  return useMutation(
    (data: Parameters<typeof tasks.createTaskApiV1ProjectsProjectIdTasksPost>[0]) =>
      tasks.createTaskApiV1ProjectsProjectIdTasksPost({ projectId, ...data })
  );
}

export function useUpdateTask(projectId: string, taskId: string) {
  return useMutation(
    (data: Parameters<typeof tasks.updateTaskApiV1ProjectsProjectIdTasksTaskIdPatch>[0]) =>
      tasks.updateTaskApiV1ProjectsProjectIdTasksTaskIdPatch({ taskId, projectId, ...data })
  );
}

export function useDeleteTask(projectId: string, taskId: string) {
  return useMutation(
    () => tasks.deleteTaskApiV1ProjectsProjectIdTasksTaskIdDelete({ taskId, projectId })
  );
}

// Task Runs
export function useTaskRuns(projectId: string, page = 1, pageSize = 20, taskId?: string, status?: string) {
  return useQuery(
    `taskRuns:${projectId}:${taskId ?? 'all'}:${page}:${pageSize}:${status ?? 'all'}`,
    () => tasks.listTaskRunsApiV1ProjectsProjectIdTasksRunsGet({ projectId, page, pageSize, taskId, status: status as TaskRunStatus | null | undefined }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useTaskRun(projectId: string, runId: string) {
  return useQuery(
    `taskRun:${projectId}:${runId}`,
    () => tasks.getTaskRunApiV1ProjectsProjectIdTasksRunsRunIdGet({ runId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!runId }
  );
}

export function useCreateTaskRun(projectId: string, taskId: string) {
  return useMutation(
    (data: Parameters<typeof tasks.createTaskRunApiV1ProjectsProjectIdTasksTaskIdRunsPost>[0]) =>
      tasks.createTaskRunApiV1ProjectsProjectIdTasksTaskIdRunsPost({ taskId, projectId, ...data })
  );
}

export function useTaskRunWithRealtime(projectId: string, runId: string) {
  const queryResult = useTaskRun(projectId, runId);
  const realtime = useTaskRunRealtime(runId, projectId);

  return {
    ...queryResult,
    isConnected: realtime.isConnected,
    connectionError: realtime.connectionError,
  };
}

export function useTaskRunNodes(projectId: string, runId: string) {
  return useQuery(
    `taskRunNodes:${projectId}:${runId}`,
    () => tasks.getTaskRunNodesApiV1ProjectsProjectIdTasksRunsRunIdNodesGet({ runId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!runId }
  );
}

export function usePlanNode(projectId: string, runId: string, nodeId: string) {
  return useQuery(
    `planNode:${projectId}:${runId}:${nodeId}`,
    () => tasks.getPlanNodeApiV1ProjectsProjectIdTasksRunsRunIdNodesNodeIdGet({ runId, nodeId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!runId && !!nodeId }
  );
}

export function useNodeAttempts(projectId: string, runId: string, nodeId: string) {
  return useQuery(
    `nodeAttempts:${projectId}:${runId}:${nodeId}`,
    () => tasks.getNodeAttemptsApiV1ProjectsProjectIdTasksRunsRunIdNodesNodeIdAttemptsGet({ runId, nodeId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!runId && !!nodeId }
  );
}

export function useCancelTaskRun(projectId: string) {
  return useMutation(
    (runId: string) => tasks.cancelTaskRunApiV1ProjectsProjectIdTasksRunsRunIdCancelPost({ runId, projectId })
  );
}

export function usePauseTaskRun(projectId: string) {
  return useMutation(
    (runId: string) => tasks.pauseTaskRunApiV1ProjectsProjectIdTasksRunsRunIdPausePost({ runId, projectId })
  );
}

export function useResumeTaskRun(projectId: string) {
  return useMutation(
    (runId: string) => tasks.resumeTaskRunApiV1ProjectsProjectIdTasksRunsRunIdResumePost({ runId, projectId })
  );
}

// Skills
export function useSkills(projectId: string, page = 1, pageSize = 20, category?: string, status?: string) {
  return useQuery(
    `skills:${projectId}:${page}:${pageSize}:${category ?? 'all'}:${status ?? 'all'}`,
    () => skills.listSkillsApiV1ProjectsProjectIdSkillsGet(projectId, category as SkillCategory | undefined, status as SkillStatus | undefined, page, pageSize),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useSkill(projectId: string, skillId: string) {
  return useQuery(
    `skill:${projectId}:${skillId}`,
    () => skills.getSkillApiV1ProjectsProjectIdSkillsSkillIdGet(skillId, projectId),
    { enabled: isAuthenticated() && !!projectId && !!skillId }
  );
}

export function useCreateSkill(projectId: string) {
  return useMutation(
    (data: Parameters<typeof skills.createSkillApiV1ProjectsProjectIdSkillsPost>[1]) =>
      skills.createSkillApiV1ProjectsProjectIdSkillsPost(projectId, data)
  );
}

export function useUpdateSkill(projectId: string, skillId: string) {
  return useMutation(
    (data: Parameters<typeof skills.updateSkillApiV1ProjectsProjectIdSkillsSkillIdPatch>[1]) =>
      skills.updateSkillApiV1ProjectsProjectIdSkillsSkillIdPatch(skillId, projectId, data)
  );
}

export function useSyncSkills(projectId: string) {
  return useMutation(
    () => skills.syncSkillsApiV1ProjectsProjectIdSkillsSyncPost(projectId)
  );
}

// Scopes
export function useScopes(projectId: string, page = 1, pageSize = 20, status?: string, includeSuperseded = false) {
  return useQuery(
    `scopes:${projectId}:${page}:${pageSize}:${status ?? 'all'}:${includeSuperseded}`,
    () => scopes.listScopesApiV1ProjectsProjectIdScopesGet(projectId, page, pageSize, status as ScopeStatus | null | undefined, includeSuperseded),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useScope(projectId: string, scopeId: string) {
  return useQuery(
    `scope:${projectId}:${scopeId}`,
    () => scopes.getScopeApiV1ProjectsProjectIdScopesScopeIdGet(scopeId, projectId),
    { enabled: isAuthenticated() && !!projectId && !!scopeId }
  );
}

export function useCreateScope(projectId: string) {
  return useMutation(
    (data: Parameters<typeof scopes.createScopeApiV1ProjectsProjectIdScopesPost>[1]) =>
      scopes.createScopeApiV1ProjectsProjectIdScopesPost(projectId, data)
  );
}

export function useUpdateScope(projectId: string, scopeId: string) {
  return useMutation(
    (data: Parameters<typeof scopes.updateScopeApiV1ProjectsProjectIdScopesScopeIdPatch>[1]) =>
      scopes.updateScopeApiV1ProjectsProjectIdScopesScopeIdPatch(scopeId, projectId, data)
  );
}

// Notifications
export function useNotifications(page = 1, pageSize = 20, projectId?: string, isRead?: boolean, type?: string) {
  return useQuery(
    `notifications:${projectId ?? 'all'}:${page}:${pageSize}:${isRead ?? 'all'}:${type ?? 'all'}`,
    () => notifications.listNotificationsEndpointApiV1NotificationsGet(projectId, isRead, type, page, pageSize),
    { enabled: isAuthenticated() }
  );
}

export function useUnreadCount(projectId?: string) {
  return useQuery(
    `notifications:unread:${projectId ?? 'all'}`,
    () => notifications.getUnreadCountEndpointApiV1NotificationsUnreadCountGet(projectId),
    { enabled: isAuthenticated() }
  );
}

export function useMarkNotificationRead(notificationId: string) {
  return useMutation(
    () => notifications.markNotificationReadApiV1NotificationsNotificationIdReadPatch(notificationId)
  );
}

export function useMarkAllNotificationsRead() {
  return useMutation(
    () => notifications.markAllNotificationsReadApiV1NotificationsReadAllPost()
  );
}

// Webhooks
export function useWebhooks(projectId: string, activeOnly = true) {
  return useQuery(
    `webhooks:${projectId}:${activeOnly}`,
    () => webhooks.listWebhooksApiV1ProjectsProjectIdWebhooksGet(projectId, activeOnly),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useWebhook(projectId: string, webhookId: string) {
  return useQuery(
    `webhook:${projectId}:${webhookId}`,
    () => webhooks.getWebhookApiV1ProjectsProjectIdWebhooksWebhookIdGet(webhookId, projectId),
    { enabled: isAuthenticated() && !!projectId && !!webhookId }
  );
}

export function useCreateWebhook(projectId: string) {
  return useMutation(
    (data: Parameters<typeof webhooks.createWebhookApiV1ProjectsProjectIdWebhooksPost>[1]) =>
      webhooks.createWebhookApiV1ProjectsProjectIdWebhooksPost(projectId, data)
  );
}

export function useUpdateWebhook(projectId: string, webhookId: string) {
  return useMutation(
    (data: Parameters<typeof webhooks.updateWebhookApiV1ProjectsProjectIdWebhooksWebhookIdPatch>[1]) =>
      webhooks.updateWebhookApiV1ProjectsProjectIdWebhooksWebhookIdPatch(webhookId, projectId, data)
  );
}

export function useDeleteWebhook(projectId: string, webhookId: string) {
  return useMutation(
    () => webhooks.deleteWebhookApiV1ProjectsProjectIdWebhooksWebhookIdDelete(webhookId, projectId)
  );
}

export function useTestWebhook(projectId: string, webhookId: string) {
  return useMutation(
    () => webhooks.testWebhookApiV1ProjectsProjectIdWebhooksWebhookIdTestPost(webhookId, projectId)
  );
}

// Provider Credentials
export function useProviderCredentials(projectId: string) {
  return useQuery(
    `providerCredentials:${projectId}`,
    () => providerCredentials.listProviderCredentialsApiV1ProjectsProjectIdProvidersCredentialsGet(projectId),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useProviderCredential(projectId: string, providerId: string, label?: string) {
  return useQuery(
    `providerCredential:${projectId}:${providerId}:${label ?? ''}`,
    () => providerCredentials.getProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsProviderIdGet(providerId, projectId, label),
    { enabled: isAuthenticated() && !!projectId && !!providerId }
  );
}

export function useCreateProviderCredential(projectId: string) {
  return useMutation(
    (data: Parameters<typeof providerCredentials.createProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsPost>[1]) =>
      providerCredentials.createProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsPost(projectId, data)
  );
}

export function useUpdateProviderCredential(projectId: string, providerId: string, label?: string) {
  return useMutation(
    (data: Parameters<typeof providerCredentials.updateProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsProviderIdPatch>[1]) =>
      providerCredentials.updateProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsProviderIdPatch(providerId, projectId, label, data)
  );
}

export function useDeleteProviderCredential(projectId: string, providerId: string, label?: string) {
  return useMutation(
    () => providerCredentials.deleteProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsProviderIdDelete(providerId, projectId, label)
  );
}

// Usage
export function useUsageSummary(projectId: string, startDate?: string, endDate?: string) {
  return useQuery(
    `usage:${projectId}:${startDate ?? 'auto'}:${endDate ?? 'auto'}`,
    () => usage.getUsageSummaryApiV1ProjectsProjectIdUsageSummaryGet(projectId, startDate, endDate),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useProjectBudget(projectId: string) {
  return useQuery(
    `budget:${projectId}`,
    () => usage.getProjectBudgetApiV1ProjectsProjectIdUsageBudgetGet(projectId),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useUpdateProjectBudget(projectId: string) {
  return useMutation(
    (data: Parameters<typeof usage.updateProjectBudgetApiV1ProjectsProjectIdUsageBudgetPatch>[1]) =>
      usage.updateProjectBudgetApiV1ProjectsProjectIdUsageBudgetPatch(projectId, data)
  );
}

// Audit Logs
export function useAuditLogs(projectId: string, page = 1, pageSize = 20, action?: string) {
  return useQuery(
    `auditLogs:${projectId}:${page}:${pageSize}:${action ?? 'all'}`,
    () => AuditLogsService.listAuditLogsApiV1ProjectsProjectIdAuditLogsGet({ projectId, page, pageSize, action }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useAuditLog(projectId: string, logId: string) {
  return useQuery(
    `auditLog:${projectId}:${logId}`,
    () => AuditLogsService.getAuditLogApiV1ProjectsProjectIdAuditLogsLogIdGet({ projectId, logId }),
    { enabled: isAuthenticated() && !!projectId && !!logId }
  );
}

// Approval Hooks
export function useApprovalRequests(projectId: string, page = 1, pageSize = 20, status?: string, scopeId?: string) {
  return useQuery(
    `approvalRequests:${projectId}:${page}:${pageSize}:${status ?? 'all'}:${scopeId ?? 'all'}`,
    () => ApprovalRequestsService.listApprovalRequestsApiV1ProjectsProjectIdApprovalRequestsGet({ projectId, page, pageSize, status: status as ApprovalStatus | undefined, scopeId }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useApprovalRequest(projectId: string, requestId: string) {
  return useQuery(
    `approvalRequest:${projectId}:${requestId}`,
    () => ApprovalRequestsService.getApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdGet({ projectId, requestId }),
    { enabled: isAuthenticated() && !!projectId && !!requestId }
  );
}

export function useApproveApprovalRequest(projectId: string) {
  return useMutation(
    ({ requestId, reason }: { requestId: string; reason?: string }) =>
      ApprovalRequestsService.approveApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdApprovePost({ projectId, requestId, reason })
  );
}

export function useRejectApprovalRequest(projectId: string) {
  return useMutation(
    ({ requestId, reason }: { requestId: string; reason?: string }) =>
      ApprovalRequestsService.rejectApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdRejectPost({ projectId, requestId, reason })
  );
}

export function useCreateApprovalRequest(projectId: string) {
  return useMutation(
    (data: Parameters<typeof ApprovalRequestsService.createApprovalRequestApiV1ProjectsProjectIdApprovalRequestsPost>[0]['requestBody']) =>
      ApprovalRequestsService.createApprovalRequestApiV1ProjectsProjectIdApprovalRequestsPost({ projectId, requestBody: data })
  );
}

// ============================================================================
// Agent Version Hooks
// ============================================================================

export function useAgentVersions(agentId: string, projectId: string, page = 1, pageSize = 20, status?: string) {
  return useQuery(
    `agentVersions:${projectId}:${agentId}:${page}:${pageSize}:${status ?? 'all'}`,
    () => AgentsService.listAgentVersionsApiV1ProjectsProjectIdAgentsAgentIdVersionsGet({
      agentId,
      projectId,
      requestBody: {} as UserRead,
      status: status as AgentVersionStatus | null | undefined,
      limit: pageSize,
      offset: (page - 1) * pageSize,
    }),
    { enabled: isAuthenticated() && !!projectId && !!agentId }
  );
}

export function useCreateAgentVersion(projectId: string, agentId: string) {
  return useMutation(
    (data: Parameters<typeof AgentsService.createAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsPost>[0]['requestBody']) =>
      AgentsService.createAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsPost({ projectId, agentId, requestBody: { data, user: {} as UserRead } })
  );
}

export function useValidateAgentVersion(projectId: string, agentId: string) {
  return useMutation(
    ({ version_id }: { version_id: string }) =>
      AgentsService.validateAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsVersionIdValidatePost({
        projectId,
        agentId,
        versionId: version_id,
        requestBody: { request: {}, user: {} as UserRead },
      })
  );
}

export function useApproveAgentVersion(projectId: string, agentId: string) {
  return useMutation(
    ({ version_id }: { version_id: string }) =>
      AgentsService.approveAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsVersionIdApprovePost({
        projectId,
        agentId,
        versionId: version_id,
        requestBody: { request: {}, user: {} as UserRead },
      })
  );
}

export function useRetireAgentVersion(projectId: string, agentId: string) {
  return useMutation(
    ({ version_id }: { version_id: string }) =>
      AgentsService.retireAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsVersionIdRetirePost({
        projectId,
        agentId,
        versionId: version_id,
        requestBody: { request: {}, user: {} as UserRead },
      })
  );
}

// ============================================================================
// Agent Run Hooks
// ============================================================================

export function useAgentRuns(agentId: string, projectId: string, page = 1, pageSize = 20, status?: string) {
  return useQuery(
    `agentRuns:${projectId}:${agentId}:${page}:${pageSize}:${status ?? 'all'}`,
    () => AgentsService.listAgentRunsApiV1ProjectsProjectIdAgentsAgentIdRunsGet({
      agentId,
      projectId,
      requestBody: {} as UserRead,
      status: status as AgentRunStatus | null | undefined,
      limit: pageSize,
      offset: (page - 1) * pageSize,
    }),
    { enabled: isAuthenticated() && !!projectId && !!agentId }
  );
}

export function useCreateAgentRun(projectId: string, agentId: string) {
  return useMutation(
    (data: Parameters<typeof AgentsService.createAgentRunApiV1ProjectsProjectIdAgentsAgentIdRunsPost>[0]['requestBody']) =>
      AgentsService.createAgentRunApiV1ProjectsProjectIdAgentsAgentIdRunsPost({ projectId, agentId, requestBody: { data, user: {} as UserRead } })
  );
}

export function useCancelAgentRun(projectId: string, agentId: string) {
  return useMutation(
    (runId: string) =>
      AgentsService.cancelAgentRunApiV1ProjectsProjectIdAgentsAgentIdRunsRunIdCancelPost({
        projectId,
        agentId,
        runId,
        requestBody: {} as UserRead,
      })
  );
}

// ============================================================================
// Dictionary Hooks
// ============================================================================

export function useKnowledgeSources(orgId: string, page = 1, pageSize = 20, kind?: string, status?: string) {
  return useQuery(
    `knowledgeSources:${orgId}:${page}:${pageSize}:${kind ?? 'all'}:${status ?? 'all'}`,
    () => DictionaryService.listKnowledgeSourcesApiV1DictionarySourcesGet({ orgId, kind, status: status as any, page, pageSize }),
    { enabled: isAuthenticated() && !!orgId }
  );
}

export function useCreateKnowledgeSource(orgId: string) {
  return useMutation(
    (data: Parameters<typeof DictionaryService.createKnowledgeSourceApiV1DictionarySourcesPost>[0]['requestBody']) =>
      DictionaryService.createKnowledgeSourceApiV1DictionarySourcesPost({ orgId, requestBody: data })
  );
}

export function useUpdateKnowledgeSource(orgId: string, sourceId: string) {
  return useMutation(
    (data: Parameters<typeof DictionaryService.updateKnowledgeSourceApiV1DictionarySourcesSourceIdPatch>[0]['requestBody']) =>
      DictionaryService.updateKnowledgeSourceApiV1DictionarySourcesSourceIdPatch({ sourceId, orgId, requestBody: data })
  );
}

export function useConcepts(orgId: string, page = 1, pageSize = 20, scope?: string, status?: string, kind?: string, category?: string, q?: string) {
  return useQuery(
    `concepts:${orgId}:${page}:${pageSize}:${scope ?? 'all'}:${status ?? 'all'}:${kind ?? 'all'}:${category ?? 'all'}:${q ?? 'all'}`,
    () => DictionaryService.listConceptsApiV1DictionaryConceptsGet({ orgId, scope: scope as any, status: status as any, kind: kind as any, category, q, page, pageSize }),
    { enabled: isAuthenticated() && !!orgId }
  );
}

export function useConcept(orgId: string, conceptId: string) {
  return useQuery(
    `concept:${orgId}:${conceptId}`,
    () => DictionaryService.getConceptApiV1DictionaryConceptsConceptIdGet({ conceptId, orgId }),
    { enabled: isAuthenticated() && !!orgId && !!conceptId }
  );
}

export function useCreateConcept(orgId: string) {
  return useMutation(
    (data: Parameters<typeof DictionaryService.createConceptApiV1DictionaryConceptsPost>[0]['requestBody']) =>
      DictionaryService.createConceptApiV1DictionaryConceptsPost({ orgId, requestBody: data })
  );
}

export function useUpdateConcept(orgId: string, conceptId: string) {
  return useMutation(
    (data: Parameters<typeof DictionaryService.updateConceptApiV1DictionaryConceptsConceptIdPatch>[0]['requestBody']) =>
      DictionaryService.updateConceptApiV1DictionaryConceptsConceptIdPatch({ conceptId, orgId, requestBody: data })
  );
}

export function useDeleteConcept(orgId: string, conceptId: string) {
  return useMutation(
    () => DictionaryService.deleteConceptApiV1DictionaryConceptsConceptIdDelete({ conceptId, orgId })
  );
}

export function useDictionarySuggestions(orgId: string, prefix: string, lang: string = 'en', limit = 10, kinds?: string[], categories?: string[]) {
  return useQuery(
    `dictionarySuggestions:${orgId}:${prefix}:${lang}:${limit}`,
    () => DictionaryService.getDictionarySuggestionsApiV1DictionarySuggestionsGet({ orgId, prefix, lang: lang as any, limit, kinds: kinds as any, categories }),
    { enabled: isAuthenticated() && !!orgId && !!prefix }
  );
}

export function useReviewTasks(orgId: string, page = 1, pageSize = 20, state?: string, kind?: string, assignedToMe = false) {
  return useQuery(
    `reviewTasks:${orgId}:${page}:${pageSize}:${state ?? 'all'}:${kind ?? 'all'}:${assignedToMe}`,
    () => DictionaryService.listReviewTasksApiV1DictionaryReviewGet({ orgId, state: state as any, kind: kind as any, assignedToMe, page, pageSize }),
    { enabled: isAuthenticated() && !!orgId }
  );
}

// ============================================================================
// Knowledge Graph Hooks
// ============================================================================

export function useKnowledgeNeighbors(orgId: string, conceptId: string, maxDepth = 2, relationshipTypes?: string[], limit = 50) {
  return useQuery(
    `knowledgeNeighbors:${orgId}:${conceptId}:${maxDepth}:${limit}`,
    () => KnowledgeGraphService.getNeighborsApiV1KnowledgeGraphNeighborsGet({ conceptId, orgId, depth: maxDepth, relTypes: relationshipTypes as any, direction: 'both', minConfidence: 'suggested' as any, statusFilter: 'approved' as any, limit }),
    { enabled: isAuthenticated() && !!orgId && !!conceptId }
  );
}

export function useKnowledgePath(orgId: string, sourceId: string, targetId: string, maxDepth = 5) {
  return useQuery(
    `knowledgePath:${orgId}:${sourceId}:${targetId}:${maxDepth}`,
    () => KnowledgeGraphService.findPathApiV1KnowledgeGraphPathGet({ fromConceptId: sourceId, toConceptId: targetId, orgId, maxDepth, statusFilter: 'approved' as any }),
    { enabled: isAuthenticated() && !!orgId && !!sourceId && !!targetId }
  );
}

export function useKnowledgeDuplicates(orgId: string, threshold = 0.85, limit = 50) {
  return useQuery(
    `knowledgeDuplicates:${orgId}:${threshold}:${limit}`,
    () => KnowledgeGraphService.findDuplicatesApiV1KnowledgeDuplicatesGet({ orgId, threshold, limit }),
    { enabled: isAuthenticated() && !!orgId }
  );
}

export function useConceptRelationships(orgId: string, conceptId: string, page = 1, pageSize = 20) {
  return useQuery(
    `conceptRelationships:${orgId}:${conceptId}:${page}:${pageSize}`,
    () => KnowledgeGraphService.listRelationshipsApiV1KnowledgeConceptsConceptIdRelationshipsGet({ conceptId, orgId, direction: 'outgoing', page, pageSize }),
    { enabled: isAuthenticated() && !!orgId && !!conceptId }
  );
}

export function useCreateConceptRelationship(orgId: string, conceptId: string) {
  return useMutation(
    (data: Parameters<typeof KnowledgeGraphService.createRelationshipApiV1KnowledgeConceptsConceptIdRelationshipsPost>[0]['requestBody']) =>
      KnowledgeGraphService.createRelationshipApiV1KnowledgeConceptsConceptIdRelationshipsPost({ conceptId, orgId, requestBody: data })
  );
}

export function useMergeConcepts(orgId: string, conceptId: string) {
  return useMutation(
    ({ targetId, reason }: { targetId: string; reason: string }) =>
      KnowledgeGraphService.proposeMergeApiV1KnowledgeConceptsConceptIdMergeTargetIdPost({ conceptId, targetId, orgId, reason })
  );
}

// ============================================================================
// Search Hooks
// ============================================================================

export function useSearch(orgId: string, query: string, options: {
  scope?: string;
  kinds?: string[];
  categories?: string[];
  tags?: string[];
  limit?: number;
  offset?: number;
  useSemantic?: boolean;
  minScore?: number;
  filters?: Record<string, any>;
} = {}) {
  return useQuery(
    `search:${orgId}:${query}:${JSON.stringify(options)}`,
    () => SearchService.hybridSearchApiV1SearchPost({
      requestBody: {
        q: query,
        org_id: orgId,
        project_id: undefined,
        kinds: options.kinds as any,
        categories: options.categories,
        scope: options.scope as any,
        include_semantic: options.useSemantic,
        include_keyword: true,
        limit: options.limit,
        offset: options.offset,
        min_score: options.minScore,
      }
    }),
    { enabled: isAuthenticated() && !!orgId && !!query }
  );
}

export function useSearchSuggestions(orgId: string, prefix: string, limit = 10) {
  return useQuery(
    `searchSuggestions:${orgId}:${prefix}:${limit}`,
    () => SearchService.searchSuggestionsApiV1SearchSuggestionsGet({ orgId, prefix, lang: 'en' as any, limit }),
    { enabled: isAuthenticated() && !!orgId && !!prefix }
  );
}

export function useValidateCitations(orgId: string, versionId: string) {
  return useQuery(
    `validateCitations:${orgId}:${versionId}`,
    () => SearchService.validateCitationsApiV1SearchCitationsValidateVersionIdPost({ versionId, orgId }),
    { enabled: isAuthenticated() && !!orgId && !!versionId }
  );
}

export function useValidateOrgCitations(orgId: string, projectId?: string, limit = 100) {
  return useQuery(
    `validateOrgCitations:${orgId}:${projectId ?? 'all'}:${limit}`,
    () => SearchService.validateOrgCitationsApiV1SearchCitationsValidateOrgPost({ orgId, status: 'published' }),
    { enabled: isAuthenticated() && !!orgId }
  );
}

export function useSearchSources(orgId: string) {
  return useQuery(
    `searchSources:${orgId}`,
    () => SearchService.listSourcesApiV1SearchSourcesGet({ orgId }),
    { enabled: isAuthenticated() && !!orgId }
  );
}

// ============================================================================
// Assessment Hooks
// ============================================================================

// Assessment Templates (Org-scoped)
export function useAssessmentTemplates(orgId: string, kind?: string, isActive?: boolean) {
  return useQuery(
    `assessmentTemplates:${orgId}:${kind ?? 'all'}:${isActive ?? 'all'}`,
    () => AssessmentsService.listAssessmentTemplatesApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesGet({ projectId: orgId, kind: kind as AssessmentKind | null, isActive }),
    { enabled: isAuthenticated() && !!orgId }
  );
}

export function useAssessmentTemplate(orgId: string, templateId: string) {
  return useQuery(
    `assessmentTemplate:${orgId}:${templateId}`,
    () => AssessmentsService.getAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesTemplateIdGet({ templateId, projectId: orgId }),
    { enabled: isAuthenticated() && !!orgId && !!templateId }
  );
}

export function useCreateAssessmentTemplate(orgId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.createAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesPost>[0]['requestBody']) =>
      AssessmentsService.createAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesPost({ projectId: orgId, requestBody: data })
  );
}

export function useUpdateAssessmentTemplate(orgId: string, templateId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.updateAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesTemplateIdPatch>[0]['requestBody']) =>
      AssessmentsService.updateAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesTemplateIdPatch({ templateId, projectId: orgId, requestBody: data })
  );
}

export function useDeleteAssessmentTemplate(orgId: string, templateId: string) {
  return useMutation(
    () => AssessmentsService.deleteAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesTemplateIdDelete({ templateId, projectId: orgId })
  );
}

// Assessments (Project-scoped)
export function useAssessments(projectId: string, page = 1, pageSize = 20, status?: string, kind?: string) {
  return useQuery(
    `assessments:${projectId}:${page}:${pageSize}:${status ?? 'all'}:${kind ?? 'all'}`,
    () => AssessmentsService.listAssessmentsApiV1ProjectsProjectIdAssessmentsAssessmentsGet({ projectId, page, pageSize, status: status as AssessmentStatus | null | undefined, kind: kind as AssessmentKind | null | undefined }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useAssessment(projectId: string, assessmentId: string) {
  return useQuery(
    `assessment:${projectId}:${assessmentId}`,
    () => AssessmentsService.getAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdGet({ assessmentId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!assessmentId }
  );
}

export function useCreateAssessment(projectId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.createAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsPost>[0]['requestBody']) =>
      AssessmentsService.createAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsPost({ projectId, requestBody: data })
  );
}

export function useUpdateAssessment(projectId: string, assessmentId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.updateAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdPatch>[0]['requestBody']) =>
      AssessmentsService.updateAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdPatch({ assessmentId, projectId, requestBody: data })
  );
}

export function useDeleteAssessment(projectId: string, assessmentId: string) {
  return useMutation(
    () => AssessmentsService.deleteAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdDelete({ assessmentId, projectId })
  );
}

export function useApproveAssessmentScope(projectId: string, assessmentId: string) {
  return useMutation(
    () => AssessmentsService.approveAssessmentScopeApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdApproveScopePost({ assessmentId, projectId })
  );
}

export function useApproveAssessmentPlan(projectId: string, assessmentId: string) {
  return useMutation(
    () => AssessmentsService.approveAssessmentPlanApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdApprovePlanPost({ assessmentId, projectId })
  );
}

// Findings (Project-scoped)
export function useFindings(projectId: string, page = 1, pageSize = 20, assessmentId?: string, status?: string, severity?: string) {
  return useQuery(
    `findings:${projectId}:${assessmentId ?? 'all'}:${page}:${pageSize}:${status ?? 'all'}:${severity ?? 'all'}`,
    () => AssessmentsService.listFindingsApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsGet({ projectId, assessmentId, page, pageSize, status: status as FindingStatus | null | undefined, severity: severity as FindingSeverity | null | undefined }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useFinding(projectId: string, findingId: string) {
  return useQuery(
    `finding:${projectId}:${findingId}`,
    () => AssessmentsService.getFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdGet({ findingId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!findingId }
  );
}

export function useCreateFinding(projectId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.createFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsPost>[0]['requestBody']) =>
      AssessmentsService.createFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsPost({ projectId, requestBody: data })
  );
}

export function useUpdateFinding(projectId: string, findingId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.updateFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdPatch>[0]['requestBody']) =>
      AssessmentsService.updateFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdPatch({ findingId, projectId, requestBody: data })
  );
}

export function useDeleteFinding(projectId: string, findingId: string) {
  return useMutation(
    () => AssessmentsService.deleteFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdDelete({ findingId, projectId })
  );
}

export function useVerifyFinding(projectId: string, findingId: string) {
  return useMutation(
    (verificationNote?: string) => AssessmentsService.verifyFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdVerifyPost({ findingId, projectId, verificationNote })
  );
}

export function useTriageFinding(projectId: string, findingId: string) {
  return useMutation(
    ({ triageNote, newStatus }: { triageNote?: string; newStatus: FindingStatus }) => AssessmentsService.triageFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdTriagePost({ findingId, projectId, triageNote, newStatus })
  );
}

// Evidence (Project-scoped)
export function useEvidence(projectId: string, evidenceId: string) {
  return useQuery(
    `evidence:${projectId}:${evidenceId}`,
    () => AssessmentsService.getEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidenceEvidenceIdGet({ evidenceId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!evidenceId }
  );
}

export function useCreateEvidence(projectId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.createEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidencePost>[0]['requestBody']) =>
      AssessmentsService.createEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidencePost({ projectId, requestBody: data })
  );
}

export function useUpdateEvidence(projectId: string, evidenceId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.updateEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidenceEvidenceIdPatch>[0]['requestBody']) =>
      AssessmentsService.updateEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidenceEvidenceIdPatch({ evidenceId, projectId, requestBody: data })
  );
}

export function useDeleteEvidence(projectId: string, evidenceId: string) {
  return useMutation(
    () => AssessmentsService.deleteEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidenceEvidenceIdDelete({ evidenceId, projectId })
  );
}

// Reports (Project-scoped)
export function useReports(projectId: string, page = 1, pageSize = 20, assessmentId?: string, status?: string) {
  return useQuery(
    `reports:${projectId}:${assessmentId ?? 'all'}:${page}:${pageSize}:${status ?? 'all'}`,
    () => AssessmentsService.listReportsApiV1ProjectsProjectIdAssessmentsAssessmentsReportsGet({ projectId, assessmentId, page, pageSize, status: status as ReportStatus | null | undefined }),
    { enabled: isAuthenticated() && !!projectId }
  );
}

export function useReport(projectId: string, reportId: string) {
  return useQuery(
    `report:${projectId}:${reportId}`,
    () => AssessmentsService.getReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdGet({ reportId, projectId }),
    { enabled: isAuthenticated() && !!projectId && !!reportId }
  );
}

export function useCreateReport(projectId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.createReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsPost>[0]['requestBody']) =>
      AssessmentsService.createReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsPost({ projectId, requestBody: data })
  );
}

export function useUpdateReport(projectId: string, reportId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.updateReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdPatch>[0]['requestBody']) =>
      AssessmentsService.updateReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdPatch({ reportId, projectId, requestBody: data })
  );
}

export function useDeleteReport(projectId: string, reportId: string) {
  return useMutation(
    () => AssessmentsService.deleteReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdDelete({ reportId, projectId })
  );
}

export function useSubmitReportForReview(projectId: string, reportId: string) {
  return useMutation(
    () => AssessmentsService.submitReportForReviewApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdSubmitReviewPost({ reportId, projectId })
  );
}

export function useApproveReport(projectId: string, reportId: string) {
  return useMutation(
    () => AssessmentsService.approveReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdApprovePost({ reportId, projectId })
  );
}

export function useReleaseReport(projectId: string, reportId: string) {
  return useMutation(
    () => AssessmentsService.releaseReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdReleasePost({ reportId, projectId })
  );
}

// Analyzer Plugins (Org-scoped)
export function useAnalyzerPlugins(orgId: string, kind?: string, isActive?: boolean) {
  return useQuery(
    `analyzerPlugins:${orgId}:${kind ?? 'all'}:${isActive ?? 'all'}`,
    () => AssessmentsService.listAnalyzerPluginsApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersGet({ projectId: orgId, kind: kind as AssessmentKind | null, isActive }),
    { enabled: isAuthenticated() && !!orgId }
  );
}

export function useAnalyzerPlugin(orgId: string, pluginId: string) {
  return useQuery(
    `analyzerPlugin:${orgId}:${pluginId}`,
    () => AssessmentsService.getAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPluginIdGet({ pluginId, projectId: orgId }),
    { enabled: isAuthenticated() && !!orgId && !!pluginId }
  );
}

export function useCreateAnalyzerPlugin(orgId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.createAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPost>[0]['requestBody']) =>
      AssessmentsService.createAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPost({ projectId: orgId, requestBody: data })
  );
}

export function useUpdateAnalyzerPlugin(orgId: string, pluginId: string) {
  return useMutation(
    (data: Parameters<typeof AssessmentsService.updateAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPluginIdPatch>[0]['requestBody']) =>
      AssessmentsService.updateAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPluginIdPatch({ pluginId, projectId: orgId, requestBody: data })
  );
}

export function useDeleteAnalyzerPlugin(orgId: string, pluginId: string) {
  return useMutation(
    () => AssessmentsService.deleteAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPluginIdDelete({ pluginId, projectId: orgId })
  );
}

// ============================================================================
// Utility Hooks
// ============================================================================

/**
 * Hook to invalidate queries (useful after mutations)
 */
export function useInvalidate() {
  // In a real app, you'd use a query client like TanStack Query
  // This is a placeholder for future integration
  return useCallback(() => {
    // Force re-render of components using useQuery
    window.dispatchEvent(new CustomEvent('regis:invalidate'));
  }, []);
}

/**
 * Hook for optimistic updates
 */
export function useOptimisticUpdate<T>(
  currentData: T | null,
  updateFn: (data: T) => T
) {
  const [optimisticData, setOptimisticData] = useState<T | null>(currentData);

  useEffect(() => {
    setOptimisticData(currentData);
  }, [currentData]);

  const applyOptimistic = useCallback(() => {
    if (optimisticData) {
      setOptimisticData(updateFn(optimisticData));
    }
  }, [optimisticData, updateFn]);

  const rollback = useCallback(() => {
    setOptimisticData(currentData);
  }, [currentData]);

  return { optimisticData, applyOptimistic, rollback };
}