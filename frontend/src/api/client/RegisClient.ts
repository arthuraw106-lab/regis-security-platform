/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { BaseHttpRequest } from './core/BaseHttpRequest';
import type { OpenAPIConfig } from './core/OpenAPI';
import { AxiosHttpRequest } from './core/AxiosHttpRequest';
import { AgentsService } from './services/AgentsService';
import { ApiKeysService } from './services/ApiKeysService';
import { ApprovalRequestsService } from './services/ApprovalRequestsService';
import { AssessmentsService } from './services/AssessmentsService';
import { AssetsService } from './services/AssetsService';
import { AttemptTokensService } from './services/AttemptTokensService';
import { AuditLogsService } from './services/AuditLogsService';
import { AuditVerificationService } from './services/AuditVerificationService';
import { AuthService } from './services/AuthService';
import { ChatService } from './services/ChatService';
import { DefaultService } from './services/DefaultService';
import { DictionaryService } from './services/DictionaryService';
import { EventsService } from './services/EventsService';
import { HealthService } from './services/HealthService';
import { IdempotencyService } from './services/IdempotencyService';
import { KnowledgeGraphService } from './services/KnowledgeGraphService';
import { NotificationsService } from './services/NotificationsService';
import { OpenaiFacadeService } from './services/OpenaiFacadeService';
import { OrganizationsService } from './services/OrganizationsService';
import { ProjectsService } from './services/ProjectsService';
import { ProviderCredentialsService } from './services/ProviderCredentialsService';
import { ScopesService } from './services/ScopesService';
import { SearchService } from './services/SearchService';
import { SkillsService } from './services/SkillsService';
import { TasksService } from './services/TasksService';
import { UsageService } from './services/UsageService';
import { UsageRecordsService } from './services/UsageRecordsService';
import { UsersService } from './services/UsersService';
import { WebhooksService } from './services/WebhooksService';
type HttpRequestConstructor = new (config: OpenAPIConfig) => BaseHttpRequest;
export class RegisClient {
    public readonly agents: AgentsService;
    public readonly apiKeys: ApiKeysService;
    public readonly approvalRequests: ApprovalRequestsService;
    public readonly assessments: AssessmentsService;
    public readonly assets: AssetsService;
    public readonly attemptTokens: AttemptTokensService;
    public readonly auditLogs: AuditLogsService;
    public readonly auditVerification: AuditVerificationService;
    public readonly auth: AuthService;
    public readonly chat: ChatService;
    public readonly default: DefaultService;
    public readonly dictionary: DictionaryService;
    public readonly events: EventsService;
    public readonly health: HealthService;
    public readonly idempotency: IdempotencyService;
    public readonly knowledgeGraph: KnowledgeGraphService;
    public readonly notifications: NotificationsService;
    public readonly openaiFacade: OpenaiFacadeService;
    public readonly organizations: OrganizationsService;
    public readonly projects: ProjectsService;
    public readonly providerCredentials: ProviderCredentialsService;
    public readonly scopes: ScopesService;
    public readonly search: SearchService;
    public readonly skills: SkillsService;
    public readonly tasks: TasksService;
    public readonly usage: UsageService;
    public readonly usageRecords: UsageRecordsService;
    public readonly users: UsersService;
    public readonly webhooks: WebhooksService;
    public readonly request: BaseHttpRequest;
    constructor(config?: Partial<OpenAPIConfig>, HttpRequest: HttpRequestConstructor = AxiosHttpRequest) {
        this.request = new HttpRequest({
            BASE: config?.BASE ?? '',
            VERSION: config?.VERSION ?? '0.1.0',
            WITH_CREDENTIALS: config?.WITH_CREDENTIALS ?? false,
            CREDENTIALS: config?.CREDENTIALS ?? 'include',
            TOKEN: config?.TOKEN,
            USERNAME: config?.USERNAME,
            PASSWORD: config?.PASSWORD,
            HEADERS: config?.HEADERS,
            ENCODE_PATH: config?.ENCODE_PATH,
        });
        this.agents = new AgentsService(this.request);
        this.apiKeys = new ApiKeysService(this.request);
        this.approvalRequests = new ApprovalRequestsService(this.request);
        this.assessments = new AssessmentsService(this.request);
        this.assets = new AssetsService(this.request);
        this.attemptTokens = new AttemptTokensService(this.request);
        this.auditLogs = new AuditLogsService(this.request);
        this.auditVerification = new AuditVerificationService(this.request);
        this.auth = new AuthService(this.request);
        this.chat = new ChatService(this.request);
        this.default = new DefaultService(this.request);
        this.dictionary = new DictionaryService(this.request);
        this.events = new EventsService(this.request);
        this.health = new HealthService(this.request);
        this.idempotency = new IdempotencyService(this.request);
        this.knowledgeGraph = new KnowledgeGraphService(this.request);
        this.notifications = new NotificationsService(this.request);
        this.openaiFacade = new OpenaiFacadeService(this.request);
        this.organizations = new OrganizationsService(this.request);
        this.projects = new ProjectsService(this.request);
        this.providerCredentials = new ProviderCredentialsService(this.request);
        this.scopes = new ScopesService(this.request);
        this.search = new SearchService(this.request);
        this.skills = new SkillsService(this.request);
        this.tasks = new TasksService(this.request);
        this.usage = new UsageService(this.request);
        this.usageRecords = new UsageRecordsService(this.request);
        this.users = new UsersService(this.request);
        this.webhooks = new WebhooksService(this.request);
    }
}

