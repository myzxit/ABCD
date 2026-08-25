"""페이지 공통 베이스 - 비동기 실행/진행률/오류 처리."""
from __future__ import annotations

from typing import Any, Callable

from PySide6.QtWidgets import (
    QLabel,
    QMessageBox,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from ...auth import AuthError, auth_service
from ...core.worker import Worker, run_async


class BasePage(QWidget):
    """작업 실행 헬퍼를 제공하는 페이지 기본 클래스."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker: Worker | None = None
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.hide()
        self.status = QLabel("")
        self.status.setObjectName("Hint")

    # ------------------------------------------------------------------
    def run_task(
        self,
        fn: Callable[..., Any],
        *args: Any,
        on_result: Callable[[Any], None],
        feature: str = "",
        check_quota: bool = True,
        busy_widgets: list[QWidget] | None = None,
        **kwargs: Any,
    ) -> None:
        """백그라운드 작업 실행 (한도 확인 + 진행률 표시 포함)."""
        if self._worker is not None:
            QMessageBox.information(self, "안내", "이전 작업이 진행 중입니다.")
            return
        if check_quota:
            try:
                auth_service.check_quota()
            except AuthError as exc:
                QMessageBox.warning(self, "이용 한도", str(exc))
                return

        widgets = busy_widgets or []
        for w in widgets:
            w.setEnabled(False)
        self.progress.setValue(0)
        self.progress.show()
        self.status.setText("작업 중...")

        def _done() -> None:
            self._worker = None
            self.progress.hide()
            for w in widgets:
                w.setEnabled(True)

        def _result(value: Any) -> None:
            if feature:
                auth_service.log_usage(feature, str(args[:1]))
            on_result(value)

        self._worker = run_async(
            fn,
            *args,
            on_result=_result,
            on_error=self.show_error,
            on_progress=self.on_progress,
            on_done=_done,
            **kwargs,
        )

    def cancel_task(self) -> None:
        if self._worker:
            self._worker.cancel()
            self.status.setText("취소되었습니다.")

    def on_progress(self, value: int, message: str) -> None:
        self.progress.setValue(value)
        if message:
            self.status.setText(message)

    def show_error(self, message: str) -> None:
        self.status.setText("")
        QMessageBox.warning(self, "오류", message)

    def info(self, message: str) -> None:
        self.status.setText(message)


def page_layout(widget: QWidget) -> QVBoxLayout:
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(18, 16, 18, 14)
    layout.setSpacing(10)
    return layout
