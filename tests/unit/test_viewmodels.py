"""ViewModels : testables sans QApplication (QObject + Signal seulement)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from vidfetch.core.entities import DownloadJob, DownloadStatus, VideoMetadata
from vidfetch.queue.download_queue import DownloadQueue
from vidfetch.ui.viewmodels.queue_viewmodel import QueueViewModel
from vidfetch.ui.viewmodels.search_viewmodel import SearchViewModel
from vidfetch.ui.viewmodels.url_input_viewmodel import UrlInputViewModel


def test_queue_vm_forwards_commands_and_emits(sample_job: DownloadJob) -> None:
    queue = DownloadQueue()
    vm = QueueViewModel(queue, MagicMock())
    updated: list[object] = []
    vm.job_updated.connect(updated.append)

    queue.enqueue(sample_job)
    assert sample_job in vm.get_all_jobs()
    assert updated, "l'ajout doit émettre job_updated"

    vm.on_pause(sample_job.job_id)
    assert sample_job.status is DownloadStatus.PAUSED
    vm.on_resume(sample_job.job_id)
    assert sample_job.status is DownloadStatus.PENDING
    vm.on_cancel(sample_job.job_id)
    assert sample_job.status is DownloadStatus.CANCELLED


def test_queue_vm_unknown_job_does_not_raise() -> None:
    vm = QueueViewModel(DownloadQueue(), MagicMock())
    vm.on_pause("inconnu")
    vm.on_cancel("inconnu")


def test_url_input_vm_validates_and_counts() -> None:
    vm = UrlInputViewModel(MagicMock(), DownloadQueue(), MagicMock())
    counts: list[tuple[int, ...]] = []
    lines: list[tuple[int, str, str]] = []
    vm.counter_changed.connect(lambda *a: counts.append(a))
    vm.line_validated.connect(lambda i, t, d: lines.append((i, t, d)))

    vm.on_text_changed("https://www.youtube.com/watch?v=dQw4w9WgXcQ\nnot a url")

    assert len(lines) == 2
    assert counts[-1][0] == 1  # une URL valide
    assert [t for _, t, _ in lines] == ["SINGLE_VIDEO", "SEARCH_QUERY"]


@pytest.mark.asyncio
async def test_search_vm_emits_results(sample_metadata: VideoMetadata) -> None:
    service = MagicMock()
    service.search = AsyncMock(return_value=[sample_metadata])
    vm = SearchViewModel(service, DownloadQueue(), MagicMock())
    got: list[list[VideoMetadata]] = []
    vm.results_changed.connect(got.append)

    await vm._do_search("rick", "fr", "all")  # noqa: SLF001

    assert got
    assert got[-1][0].title == sample_metadata.title


def test_search_vm_empty_query_clears_results() -> None:
    vm = SearchViewModel(MagicMock(), DownloadQueue(), MagicMock())
    got: list[list[VideoMetadata]] = []
    vm.results_changed.connect(got.append)
    vm.on_search("   ", "", "all")
    assert got == [[]]
