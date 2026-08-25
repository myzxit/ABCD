"""백그라운드 작업 실행기 (UI 프리징 방지)."""
from __future__ import annotations

import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class WorkerSignals(QObject):
    finished = Signal(object)     # 결과
    failed = Signal(str)          # 오류 메시지
    progress = Signal(int, str)   # 진행률(0~100), 메시지
    done = Signal()               # 성공/실패 무관 종료


class Worker(QRunnable):
    """함수를 백그라운드 스레드에서 실행한다.

    실행 함수가 `progress` 키워드를 받으면 진행률 콜백을 전달한다.
    """

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    @property
    def cancelled(self) -> bool:
        return self._cancelled

    def _report(self, value: int, message: str = "") -> None:
        if not self._cancelled:
            self.signals.progress.emit(int(value), message)

    @Slot()
    def run(self) -> None:
        try:
            fn_kwargs = dict(self.kwargs)
            if _accepts(self.fn, "progress"):
                fn_kwargs["progress"] = self._report
            if _accepts(self.fn, "is_cancelled"):
                fn_kwargs["is_cancelled"] = lambda: self._cancelled
            result = self.fn(*self.args, **fn_kwargs)
            if not self._cancelled:
                self.signals.finished.emit(result)
        except Exception as exc:  # noqa: BLE001 - UI로 오류 전달
            traceback.print_exc()
            if not self._cancelled:
                self.signals.failed.emit(str(exc) or exc.__class__.__name__)
        finally:
            self.signals.done.emit()


def _accepts(fn: Callable[..., Any], name: str) -> bool:
    import inspect

    try:
        return name in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def run_async(
    fn: Callable[..., Any],
    *args: Any,
    on_result: Callable[[Any], None] | None = None,
    on_error: Callable[[str], None] | None = None,
    on_progress: Callable[[int, str], None] | None = None,
    on_done: Callable[[], None] | None = None,
    **kwargs: Any,
) -> Worker:
    worker = Worker(fn, *args, **kwargs)
    if on_result:
        worker.signals.finished.connect(on_result)
    if on_error:
        worker.signals.failed.connect(on_error)
    if on_progress:
        worker.signals.progress.connect(on_progress)
    if on_done:
        worker.signals.done.connect(on_done)
    QThreadPool.globalInstance().start(worker)
    return worker
