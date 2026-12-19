"""Pytest configuration and fixtures."""

import asyncio
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.pool import NullPool

from regis.main import app
from regis.api.deps import get_db
from regis.db import UsageEvent, ProjectBudget, Invoice, BillingPeriod, WebhookEvent
from regis.db.models import Base, User, Project, ProjectMember, ApiKey, KnowledgeConcept, ConceptTerm, ConceptVersion, KnowledgeScope, ConceptKind, ConceptStatus, ConceptOrigin, ConceptVersionStatus, ConceptVersionCreatedByKind, TermLang, TermKind
from regis.core.security import hash_password, create_access_token
from regis.core.ids import new_id
from regis.providers.registry import ProviderRegistry, get_registry
from regis.providers import ProviderConfig, ProviderType, ModelInfo, ModelCapability


import tempfile
import os

# Test database URL (use SQLite file for tests)
def get_test_db_url():
    """Get a unique test database URL for each test run."""
    fd, path = tempfile.mkstemp(suffix='.db', prefix='test_')
    os.close(fd)
    return f"sqlite+aiosqlite:///{path}", path


@ pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@ pytest_asyncio.fixture(scope="function")
async def db_engine():
    """Create test database engine."""
    db_url, db_path = get_test_db_url()
    engine = create_async_engine(
        db_url,
        echo=False,
        poolclass=NullPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Override global session factory to use test engine
    import regis.db.session as session_module
    session_module._engine = engine
    session_module._session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    
    yield engine
    await engine.dispose()
    # Clean up the database file
    try:
        os.unlink(db_path)
    except OSError:
        pass
    # Reset global session factory
    session_module._engine = None
    session_module._session_factory = None


@ pytest_asyncio.fixture(scope="function")
async def db_session(db_engine) -> AsyncSession:
    """Create test database session using the global session factory."""
    import regis.db.session as session_module
    factory = session_module.get_session_factory()
    async with factory() as session:
        yield session


@ pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncClient:
    """Create test client with overridden database."""
    app.dependency_overrides[get_db] = lambda: db_session
    from httpx import ASGITransport
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@ pytest_asyncio.fixture(scope="function")
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user."""
    from regis.core.security import hash_password
    user = User(
        id=new_id(),
        email="test@example.com",
        password_hash=hash_password("testpass123"),
        full_name="Test User",
        is_active=True,
        is_superuser=True,  # Superuser for test permissions
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@ pytest_asyncio.fixture(scope="function")
async def admin_user(db_session: AsyncSession) -> User:
    """Create an admin user."""
    from regis.core.security import hash_password
    user = User(
        id=new_id(),
        email="admin@test.com",
        password_hash=hash_password("testpass123"),
        full_name="Admin User",
        is_active=True,
        is_superuser=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@ pytest_asyncio.fixture(scope="function")
async def test_project(db_session: AsyncSession, test_user: User) -> Project:
    """Create a test project."""
    project = Project(
        id=new_id(),
        name="Test Project",
        slug="test-project",
        description="Test project for testing",
        owner_id=test_user.id,
    )
    db_session.add(project)
    await db_session.commit()
    await db_session.refresh(project)

    # Add user as owner member
    member = ProjectMember(
        id=new_id(),
        project_id=project.id,
        user_id=test_user.id,
        role="owner",
    )
    db_session.add(member)
    await db_session.commit()
    return project


@ pytest_asyncio.fixture(scope="function")
async def project_with_budget(db_session: AsyncSession, test_user: User) -> Project:
    """Create a test project with budget."""
    project = Project(
        id=new_id(),
        name="Project With Budget",
        slug="project-with-budget",
        description="Project with budget for testing",
        owner_id=test_user.id,
    )
    db_session.add(project)
    await db_session.commit()
    await db_session.refresh(project)

    # Add budget
    budget = ProjectBudget(
        id=new_id(),
        project_id=project.id,
        total_budget_usd=10.0,
        monthly_budget_usd=5.0,
        daily_budget_usd=1.0,
        alert_threshold_pct=80.0,
    )
    db_session.add(budget)
    await db_session.commit()

    # Add user as owner member
    member = ProjectMember(
        id=new_id(),
        project_id=project.id,
        user_id=test_user.id,
        role="owner",
    )
    db_session.add(member)
    await db_session.commit()
    return project


@ pytest_asyncio.fixture(scope="function")
async def project_without_budget(db_session: AsyncSession, test_user: User) -> Project:
    """Create a test project without budget."""
    project = Project(
        id=new_id(),
        name="Project Without Budget",
        slug="project-without-budget",
        description="Project without budget for testing",
        owner_id=test_user.id,
    )
    db_session.add(project)
    await db_session.commit()
    await db_session.refresh(project)

    # Add user as owner member
    member = ProjectMember(
        id=new_id(),
        project_id=project.id,
        user_id=test_user.id,
        role="owner",
    )
    db_session.add(member)
    await db_session.commit()
    return project


@ pytest_asyncio.fixture(scope="function")
async def api_key(db_session: AsyncSession, project_with_budget: Project, test_user: User) -> ApiKey:
    """Create an API key for project with budget."""
    from regis.core.security import hash_api_key
    from regis.core.ids import new_id as new_key_id

    key_id = new_key_id()
    raw_key = f"regis_test_{key_id}"
    hashed = hash_api_key(raw_key)

    api_key = ApiKey(
        id=key_id,
        project_id=project_with_budget.id,
        name="Test Key",
        key_hash=hashed,
        prefix=raw_key[:8],
        user_id=test_user.id,
    )
    db_session.add(api_key)
    await db_session.commit()
    await db_session.refresh(api_key)
    api_key.key = raw_key  # Attach raw key for testing
    return api_key


@ pytest_asyncio.fixture(scope="function")
async def api_key_no_budget(db_session: AsyncSession, project_without_budget: Project, test_user: User) -> ApiKey:
    """Create an API key for project without budget."""
    from regis.core.security import hash_api_key
    from regis.core.ids import new_id as new_key_id

    key_id = new_key_id()
    raw_key = f"regis_test_{key_id}"
    hashed = hash_api_key(raw_key)

    api_key = ApiKey(
        id=key_id,
        project_id=project_without_budget.id,
        name="Test Key No Budget",
        key_hash=hashed,
        prefix=raw_key[:8],
        user_id=test_user.id,
    )
    db_session.add(api_key)
    await db_session.commit()
    await db_session.refresh(api_key)
    api_key.key = raw_key
    return api_key


@ pytest.fixture(scope="function")
def admin_token(admin_user: User) -> str:
    """Create admin JWT token."""
    return create_access_token(subject=admin_user.id)


@ pytest.fixture(scope="function")
def member_token(test_user: User) -> str:
    """Create member JWT token."""
    return create_access_token(subject=test_user.id)


@ pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_provider_registry():
    """Initialize provider registry with stub provider for tests."""
    # Reset global registry
    import regis.providers.registry as registry_module
    registry_module._registry = None
    
    registry = get_registry()
    config = ProviderConfig(
        id="stub",
        name="Stub",
        type=ProviderType.CUSTOM,
        base_url="http://localhost",
        api_key="",
        models=[
            ModelInfo(
                id="stub-model",
                name="Stub Model",
                provider=ProviderType.CUSTOM,
                capabilities=[ModelCapability.CHAT],
                context_window=4096,
                max_output_tokens=2048,
                pricing={"input_per_1m": 0.0, "output_per_1m": 0.0},
            ),
            ModelInfo(
                id="nvidia/nvidia/nemotron-3-ultra-550b-a55b",
                name="Nemotron 3 Ultra",
                provider=ProviderType.CUSTOM,
                capabilities=[ModelCapability.CHAT],
                context_window=4096,
                max_output_tokens=2048,
                pricing={"input_per_1m": 1.0, "output_per_1m": 3.0},
            ),
        ],
        timeout=30,
        max_retries=3,
        weight=200,
        enabled=True,
    )
    registry.register(config)
    yield registry
    # Cleanup
    await registry.close_all()
    registry_module._registry = None


@pytest_asyncio.fixture(scope="function")
async def setup_search_data(db_session: AsyncSession):
    """Create test data for search service tests."""
    from regis.db.models import (
        KnowledgeConcept,
        ConceptVersion,
        ConceptTerm,
        KnowledgeScope,
        ConceptKind,
        ConceptStatus,
        ConceptOrigin,
        ConceptVersionStatus,
        ConceptVersionCreatedByKind,
        TermLang,
        TermKind,
    )
    from regis.core.ids import new_id

    org_id = new_id()

    # Concept 1: SQL Injection
    concept1 = KnowledgeConcept(
        id=new_id(),
        org_id=org_id,
        slug="sql-injection",
        concept_kind=ConceptKind.VULNERABILITY,
        category="injection",
        scope=KnowledgeScope.GLOBAL_CURATED,
        status=ConceptStatus.PUBLISHED,
        origin=ConceptOrigin.HUMAN,
        canonical_key="sql injection",
    )

    # Concept 2: XSS
    concept2 = KnowledgeConcept(
        id=new_id(),
        org_id=org_id,
        slug="xss",
        concept_kind=ConceptKind.VULNERABILITY,
        category="injection",
        scope=KnowledgeScope.GLOBAL_CURATED,
        status=ConceptStatus.PUBLISHED,
        origin=ConceptOrigin.HUMAN,
        canonical_key="cross site scripting",
    )

    # Concept 3: Path Traversal
    concept3 = KnowledgeConcept(
        id=new_id(),
        org_id=org_id,
        slug="path-traversal",
        concept_kind=ConceptKind.VULNERABILITY,
        category="path-traversal",
        scope=KnowledgeScope.ORG_PRIVATE,
        status=ConceptStatus.PUBLISHED,
        origin=ConceptOrigin.HUMAN,
        canonical_key="path traversal",
    )

    # Concept 4: Draft concept
    concept4 = KnowledgeConcept(
        id=new_id(),
        org_id=org_id,
        slug="draft-vuln",
        concept_kind=ConceptKind.VULNERABILITY,
        category="other",
        scope=KnowledgeScope.GLOBAL_CURATED,
        status=ConceptStatus.CANDIDATE,
        origin=ConceptOrigin.HUMAN,
        canonical_key="draft vulnerability",
    )

    db_session.add_all([concept1, concept2, concept3, concept4])
    await db_session.commit()

    # Versions
    version1 = ConceptVersion(
        id=new_id(),
        concept_id=concept1.id,
        version_no=1,
        explanation_en="SQL Injection is a code injection technique...",
        explanation_fa="تزریق SQL تکنیک تزریق کد است...",
        status=ConceptVersionStatus.APPROVED,
        created_by_kind=ConceptVersionCreatedByKind.USER,
        created_by_id=new_id(),
    )
    version2 = ConceptVersion(
        id=new_id(),
        concept_id=concept2.id,
        version_no=1,
        explanation_en="Cross-Site Scripting allows attackers to inject...",
        explanation_fa="اسکراس‌سایت اسکریپتینگ به مهاجمان اجازه می‌دهد...",
        status=ConceptVersionStatus.APPROVED,
        created_by_kind=ConceptVersionCreatedByKind.USER,
        created_by_id=new_id(),
    )
    version3 = ConceptVersion(
        id=new_id(),
        concept_id=concept3.id,
        version_no=1,
        explanation_en="Path Traversal allows accessing files...",
        explanation_fa="پیمایش مسیر به دسترسی به فایل‌ها اجازه می‌دهد...",
        status=ConceptVersionStatus.APPROVED,
        created_by_kind=ConceptVersionCreatedByKind.USER,
        created_by_id=new_id(),
    )
    version4 = ConceptVersion(
        id=new_id(),
        concept_id=concept4.id,
        version_no=1,
        explanation_en="Draft vulnerability",
        explanation_fa="آسیب‌پذیری پیش‌نویس",
        status=ConceptVersionStatus.DRAFT,
        created_by_kind=ConceptVersionCreatedByKind.USER,
        created_by_id=new_id(),
    )

    db_session.add_all([version1, version2, version3, version4])
    await db_session.commit()

    # Terms - one per language per concept to avoid partial index issues in SQLite
    terms = [
        ConceptTerm(
            concept_id=concept1.id,
            lang=TermLang.EN,
            text="SQL Injection",
            text_normalized="sql injection",
            kind=TermKind.PREFERRED,
        ),
        ConceptTerm(
            concept_id=concept1.id,
            lang=TermLang.FA,
            text="تزریق SQL",
            text_normalized="تزریق sql",
            kind=TermKind.PREFERRED,
        ),
        ConceptTerm(
            concept_id=concept2.id,
            lang=TermLang.EN,
            text="Cross-Site Scripting",
            text_normalized="cross site scripting",
            kind=TermKind.PREFERRED,
        ),
        ConceptTerm(
            concept_id=concept2.id,
            lang=TermLang.FA,
            text="اسکریپت انژکشن",
            text_normalized="اسکریپت انژکشن",
            kind=TermKind.ALTERNATIVE,
        ),
        ConceptTerm(
            concept_id=concept3.id,
            lang=TermLang.EN,
            text="Path Traversal",
            text_normalized="path traversal",
            kind=TermKind.PREFERRED,
        ),
        ConceptTerm(
            concept_id=concept4.id,
            lang=TermLang.EN,
            text="Draft Vulnerability",
            text_normalized="draft vulnerability",
            kind=TermKind.PREFERRED,
        ),
    ]

    db_session.add_all(terms)
    await db_session.commit()

    return {
        "org_id": org_id,
        "concept1": concept1,
        "concept2": concept2,
        "concept3": concept3,
        "concept4": concept4,
        "version1": version1,
        "version2": version2,
    }
