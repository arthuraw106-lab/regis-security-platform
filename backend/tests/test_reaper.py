"""Tests for orchestration reaper."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select

from regis.db.models import PlanNode, TaskRun, TaskRunStatus, NodeStatus
from regis.orchestration.reaper import Reaper, ReaperConfig, RecoveryAction


class TestReaperConfig:
    """Test reaper configuration."""

    def test_default_config(self) -> None:
        """Test default configuration values."""
        config = ReaperConfig()
        assert config.lease_grace_period_seconds == 60
        assert config.node_stuck_timeout_seconds == 600
        assert config.run_stuck_timeout_seconds == 3600
        assert config.max_recovery_retries == 3
        assert config.recovery_backoff_base_seconds == 30
        assert config.recovery_backoff_max_seconds == 300
        assert config.poll_interval_seconds == 30
        assert config.batch_size == 100

    def test_custom_config(self) -> None:
        """Test custom configuration."""
        config = ReaperConfig(
            lease_grace_period_seconds=120,
            node_stuck_timeout_seconds=300,
            max_recovery_retries=5,
        )
        assert config.lease_grace_period_seconds == 120
        assert config.node_stuck_timeout_seconds == 300
        assert config.max_recovery_retries == 5


class TestReaper:
    """Test reaper functionality."""

    @pytest.fixture
    def reaper(self) -> Reaper:
        """Create a reaper with test config."""
        config = ReaperConfig(
            lease_grace_period_seconds=60,
            node_stuck_timeout_seconds=300,
            run_stuck_timeout_seconds=600,
            max_recovery_retries=3,
            poll_interval_seconds=1.0,
            batch_size=10,
        )
        return Reaper(config)

    @pytest.fixture
    def mock_session(self) -> MagicMock:
        """Create a mock database session."""
        session = AsyncMock()
        session.execute = AsyncMock()
        session.commit = AsyncMock()
        session.rollback = AsyncMock()
        session.close = AsyncMock()
        return session

    @pytest.mark.asyncio
    async def test_reaper_start_stop(self, reaper: Reaper) -> None:
        """Test reaper start and stop."""
        await reaper.start()
        assert reaper._running is True
        assert reaper._reaper_task is not None

        await reaper.stop()
        assert reaper._running is False

    @pytest.mark.asyncio
    async def test_find_expired_leases(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test finding runs with expired leases."""
        from regis.core.ids import new_id

        run_id1 = new_id()
        run_id2 = new_id()

        # Run 1: expired lease
        mock_run1 = MagicMock(spec=TaskRun)
        mock_run1.id = run_id1
        mock_run1.status = TaskRunStatus.RUNNING
        mock_run1.context = {"lease_expires_at": (datetime.now(UTC) - timedelta(seconds=200)).timestamp()}

        # Run 2: valid lease
        mock_run2 = MagicMock(spec=TaskRun)
        mock_run2.id = run_id2
        mock_run2.status = TaskRunStatus.RUNNING
        mock_run2.context = {"lease_expires_at": (datetime.now(UTC) + timedelta(seconds=200)).timestamp()}

        # Mock the query result - the reaper queries with .context.isnot(None)
        # So we need to return runs that have context
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_run1, mock_run2]
        mock_session.execute.return_value = mock_result

        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            expired = await reaper._find_expired_leases(mock_session, datetime.now(UTC))

            assert len(expired) == 1
            assert expired[0].id == run_id1

    @pytest.mark.asyncio
    async def test_recover_expired_lease_retry(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test recovering an expired lease with retry."""
        from regis.core.ids import new_id

        run_id = new_id()
        now = datetime.now(UTC)

        mock_run = MagicMock(spec=TaskRun)
        mock_run.id = run_id
        mock_run.status = TaskRunStatus.RUNNING
        mock_run.context = {"lease_expires_at": (now - timedelta(seconds=200)).timestamp()}

        mock_result = MagicMock()
        mock_session.execute.return_value = mock_result

        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            action = await reaper._recover_expired_lease(mock_session, mock_run, now)

            assert action is not None
            assert action.action == "retry"
            assert action.task_run_id == str(run_id)
            assert action.attempt == 1
            assert mock_session.commit.called

    @pytest.mark.asyncio
    async def test_recover_expired_lease_max_retries(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test failing run when max retries exceeded."""
        from regis.core.ids import new_id

        run_id = new_id()
        now = datetime.now(UTC)

        mock_run = MagicMock(spec=TaskRun)
        mock_run.id = run_id
        mock_run.status = TaskRunStatus.RUNNING
        mock_run.context = {"lease_expires_at": (now - timedelta(seconds=200)).timestamp()}

        # Set recovery count to max
        reaper._recovery_counts[str(run_id)] = 3  # max_recovery_retries = 3

        mock_result = MagicMock()
        mock_session.execute.return_value = mock_result

        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            action = await reaper._recover_expired_lease(mock_session, mock_run, now)

            assert action is not None
            assert action.action == "fail"
            assert action.attempt == 4
            assert mock_session.commit.called
            # Recovery count should be cleared
            assert str(run_id) not in reaper._recovery_counts

    @pytest.mark.asyncio
    async def test_find_stuck_nodes(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test finding stuck nodes."""
        from regis.core.ids import new_id

        node_id1 = new_id()
        node_id2 = new_id()

        # Stuck node (started long ago)
        mock_node1 = MagicMock(spec=PlanNode)
        mock_node1.id = node_id1
        mock_node1.status = NodeStatus.RUNNING
        mock_node1.started_at = datetime.now(UTC) - timedelta(seconds=400)
        mock_node1.task_run_id = new_id()

        # Not stuck node (recently started) - should NOT be returned by query
        # We don't include it in the mock result since the query filters it out

        # Completed node (should be excluded by query) - also not in mock result

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_node1]  # Only stuck node
        mock_session.execute.return_value = mock_result

        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            stuck = await reaper._find_stuck_nodes(mock_session, datetime.now(UTC))

            assert len(stuck) == 1
            assert stuck[0].id == node_id1

    @pytest.mark.asyncio
    async def test_recover_stuck_node(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test recovering a stuck node."""
        from regis.core.ids import new_id

        node_id = new_id()
        task_run_id = new_id()
        now = datetime.now(UTC)

        mock_node = MagicMock(spec=PlanNode)
        mock_node.id = node_id
        mock_node.status = NodeStatus.RUNNING
        mock_node.started_at = now - timedelta(seconds=400)
        mock_node.task_run_id = task_run_id

        mock_result = MagicMock()
        mock_session.execute.return_value = mock_result

        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            action = await reaper._recover_stuck_node(mock_session, mock_node, now)

            assert action is not None
            assert action.action == "fail"
            assert "stuck" in action.reason
            assert mock_session.commit.called

    @pytest.mark.asyncio
    async def test_find_stuck_runs(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test finding stuck runs."""
        from regis.core.ids import new_id

        run_id1 = new_id()
        run_id2 = new_id()

        # Stuck run (no progress for long time)
        mock_run1 = MagicMock(spec=TaskRun)
        mock_run1.id = run_id1
        mock_run1.status = TaskRunStatus.RUNNING
        mock_run1.updated_at = datetime.now(UTC) - timedelta(seconds=700)

        # Not stuck run (recently updated) - should NOT be returned by query
        # We don't include it in the mock result since the query filters it out

        # Completed run (should be excluded by query) - also not in mock result

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_run1]  # Only stuck run
        mock_session.execute.return_value = mock_result

        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            stuck = await reaper._find_stuck_runs(mock_session, datetime.now(UTC))

            assert len(stuck) == 1
            assert stuck[0].id == run_id1

    @pytest.mark.asyncio
    async def test_recover_stuck_run_retry(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test recovering a stuck run with retry."""
        from regis.core.ids import new_id

        run_id = new_id()
        now = datetime.now(UTC)

        mock_run = MagicMock(spec=TaskRun)
        mock_run.id = run_id
        mock_run.status = TaskRunStatus.RUNNING
        mock_run.updated_at = now - timedelta(seconds=700)
        mock_run.context = {}

        mock_result = MagicMock()
        mock_session.execute.return_value = mock_result

        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            action = await reaper._recover_stuck_run(mock_session, mock_run, now)

            assert action is not None
            assert action.action == "retry"
            assert action.task_run_id == str(run_id)
            assert action.attempt == 1
            assert mock_session.commit.called

    @pytest.mark.asyncio
    async def test_recover_stuck_run_max_retries(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test failing stuck run when max retries exceeded."""
        from regis.core.ids import new_id

        run_id = new_id()
        now = datetime.now(UTC)

        mock_run = MagicMock(spec=TaskRun)
        mock_run.id = run_id
        mock_run.status = TaskRunStatus.RUNNING
        mock_run.updated_at = now - timedelta(seconds=700)
        mock_run.context = {}

        reaper._recovery_counts[str(run_id)] = 3  # max_recovery_retries = 3

        mock_result = MagicMock()
        mock_session.execute.return_value = mock_result

        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            action = await reaper._recover_stuck_run(mock_session, mock_run, now)

            assert action is not None
            assert action.action == "fail"
            assert mock_session.commit.called

    @pytest.mark.asyncio
    async def test_scan_and_recover(self, reaper: Reaper, mock_session: MagicMock) -> None:
        """Test full scan and recover cycle."""
        from regis.core.ids import new_id

        now = datetime.now(UTC)

        # Mock session scope
        with patch("regis.orchestration.reaper.session_scope") as mock_scope:
            mock_scope.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_scope.return_value.__aexit__ = AsyncMock(return_value=None)

            # Mock _find_expired_leases to return empty
            reaper._find_expired_leases = AsyncMock(return_value=[])
            # Mock _find_stuck_nodes to return empty
            reaper._find_stuck_nodes = AsyncMock(return_value=[])
            # Mock _find_stuck_runs to return empty
            reaper._find_stuck_runs = AsyncMock(return_value=[])

            await reaper._scan_and_recover()

            reaper._find_expired_leases.assert_called_once()
            reaper._find_stuck_nodes.assert_called_once()
            reaper._find_stuck_runs.assert_called_once()


class TestRecoveryAction:
    """Test RecoveryAction dataclass."""

    def test_recovery_action_creation(self) -> None:
        """Test creating a recovery action."""
        action = RecoveryAction(
            task_run_id="run-123",
            action="retry",
            reason="Lease expired",
            attempt=1,
        )
        assert action.task_run_id == "run-123"
        assert action.action == "retry"
        assert action.reason == "Lease expired"
        assert action.attempt == 1