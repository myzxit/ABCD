"""쇼핑렌즈 탭 - 상품검색 / 키워드분석 / 순위추적 / 트렌드."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt

from ...auth import auth_service
from ...db import get_conn, tx
from ...services import shopping
from ..widgets.common import Card, ResultTable, SummaryBar, primary_button, title_label
from .base import BasePage, page_layout

SORT_OPTIONS = {
    "정확도순": "sim",
    "날짜순": "date",
    "가격 낮은순": "asc",
    "가격 높은순": "dsc",
}


class ShoppingPage(BasePage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = page_layout(self)
        layout.addWidget(
            title_label(
                "🛒 쇼핑렌즈",
                "네이버 쇼핑 상품 검색·키워드 경쟁 분석·순위 추적·트렌드를 한 곳에서.",
            )
        )

        tabs = QTabWidget()
        tabs.addTab(self._build_search_tab(), "상품 검색")
        tabs.addTab(self._build_keyword_tab(), "키워드 분석")
        tabs.addTab(self._build_rank_tab(), "순위 추적")
        tabs.addTab(self._build_trend_tab(), "트렌드")
        layout.addWidget(tabs, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.progress, 1)
        layout.addLayout(bottom)

    # ==================================================================
    # 1) 상품 검색
    # ==================================================================
    def _build_search_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.s_keyword = QLineEdit()
        self.s_keyword.setPlaceholderText("검색할 키워드를 입력하세요 (예: 무선 이어폰)")
        self.s_keyword.returnPressed.connect(self.do_search)

        self.s_pages = QSpinBox()
        self.s_pages.setRange(1, 10)
        self.s_pages.setValue(1)
        self.s_pages.setSuffix(" 페이지 (100개 단위)")

        self.s_sort = QComboBox()
        self.s_sort.addItems(SORT_OPTIONS.keys())

        self.s_naverpay = QCheckBox("네이버페이 상품만")
        self.s_exclude_used = QCheckBox("중고 제외")
        self.s_exclude_rental = QCheckBox("렌탈 제외")
        self.s_exclude_cbshop = QCheckBox("해외직구 제외")

        self.s_btn = primary_button("검색")
        self.s_btn.clicked.connect(self.do_search)
        export_btn = QPushButton("엑셀 저장")
        export_btn.clicked.connect(lambda: self.s_table.export("쇼핑렌즈_상품검색"))
        analyze_btn = QPushButton("상품명 키워드 추출")
        analyze_btn.clicked.connect(self.extract_title_keywords)

        for col in (0, 2, 4):
            grid.setColumnStretch(col, 0)
        grid.setColumnStretch(1, 3)
        grid.setColumnStretch(3, 2)
        grid.addWidget(QLabel("키워드"), 0, 0)
        grid.addWidget(self.s_keyword, 0, 1, 1, 3)
        grid.addWidget(self.s_btn, 0, 4)
        grid.addWidget(QLabel("수집량"), 1, 0)
        grid.addWidget(self.s_pages, 1, 1)
        grid.addWidget(QLabel("정렬"), 1, 2)
        grid.addWidget(self.s_sort, 1, 3)
        filters = QHBoxLayout()
        for w in (self.s_naverpay, self.s_exclude_used, self.s_exclude_rental, self.s_exclude_cbshop):
            filters.addWidget(w)
        filters.addStretch()
        filters.addWidget(analyze_btn)
        filters.addWidget(export_btn)
        grid.addLayout(filters, 2, 0, 1, 5)
        layout.addWidget(card)

        self.s_summary = SummaryBar()
        layout.addWidget(self.s_summary)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.s_table = ResultTable()
        splitter.addWidget(self.s_table)

        self.s_keywords_box = QPlainTextEdit()
        self.s_keywords_box.setReadOnly(True)
        self.s_keywords_box.setPlaceholderText(
            "[상품명 키워드 추출] 을 누르면 상위 노출 상품명에서 자주 쓰인 키워드를 보여줍니다."
        )
        self.s_keywords_box.setMaximumHeight(120)
        splitter.addWidget(self.s_keywords_box)
        splitter.setSizes([500, 120])
        layout.addWidget(splitter, 1)
        return page

    def do_search(self) -> None:
        excludes = []
        if self.s_exclude_used.isChecked():
            excludes.append("used")
        if self.s_exclude_rental.isChecked():
            excludes.append("rental")
        if self.s_exclude_cbshop.isChecked():
            excludes.append("cbshop")

        self.run_task(
            shopping.search_products,
            self.s_keyword.text(),
            pages=self.s_pages.value(),
            sort=SORT_OPTIONS[self.s_sort.currentText()],
            filter_type="naverpay" if self.s_naverpay.isChecked() else "",
            exclude=":".join(excludes),
            on_result=self._on_search_result,
            feature="쇼핑_상품검색",
            busy_widgets=[self.s_btn],
        )

    def _on_search_result(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            self.info("검색 결과가 없습니다.")
            self.s_table.set_rows([])
            self.s_summary.set_items({})
            return
        headers = [
            "순위", "페이지", "상품명", "가격", "쇼핑몰", "브랜드", "제조사",
            "상품타입", "카테고리", "제목길이", "키워드수", "상품ID", "링크",
        ]
        self.s_table.set_rows(rows, headers)
        summary = shopping.summarize(rows)
        self.s_summary.set_items(
            {
                "수집 상품": summary["수집상품수"],
                "전체 상품수": summary["전체상품수"],
                "최저가": f"{summary['최저가']:,}원",
                "평균가": f"{summary['평균가']:,}원",
                "중앙값": f"{summary['중앙값']:,}원",
                "평균 제목길이": summary["평균제목길이"],
            }
        )
        top_malls = ", ".join(f"{m}({c})" for m, c in summary["상위몰"])
        self.info(f"{len(rows)}개 수집 완료 · 상위 쇼핑몰: {top_malls}")

    def extract_title_keywords(self) -> None:
        rows = self.s_table.rows()
        if not rows:
            QMessageBox.information(self, "안내", "먼저 상품을 검색하세요.")
            return
        freq = shopping.title_keyword_frequency(rows)
        text = "  |  ".join(f"{kw} ({cnt})" for kw, cnt in freq)
        self.s_keywords_box.setPlainText(text)

    # ==================================================================
    # 2) 키워드 분석
    # ==================================================================
    def _build_keyword_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 12, 14, 12)
        box.addWidget(
            QLabel("분석할 키워드 (줄바꿈 또는 쉼표로 여러 개 입력, 최대 100개)")
        )
        self.k_input = QPlainTextEdit()
        self.k_input.setPlaceholderText("무선이어폰\n블루투스이어폰\n골전도이어폰")
        self.k_input.setMaximumHeight(90)
        box.addWidget(self.k_input)

        row = QHBoxLayout()
        self.k_related = QCheckBox("연관 키워드 함께 조회")
        self.k_related.setChecked(True)
        self.k_btn = primary_button("분석 시작")
        self.k_btn.clicked.connect(self.do_keyword_analysis)
        k_export = QPushButton("엑셀 저장")
        k_export.clicked.connect(lambda: self.k_table.export("쇼핑렌즈_키워드분석"))
        k_fav = QPushButton("선택 키워드 즐겨찾기")
        k_fav.clicked.connect(self.add_favorite_keyword)
        row.addWidget(self.k_related)
        row.addStretch()
        row.addWidget(k_fav)
        row.addWidget(k_export)
        row.addWidget(self.k_btn)
        box.addLayout(row)
        layout.addWidget(card)

        legend = QLabel(
            "경쟁강도 = 상품수 ÷ 총검색량 · S(0.5미만) A(1미만) B(3미만) C(10미만) D(10이상)"
        )
        legend.setObjectName("Hint")
        layout.addWidget(legend)

        self.k_table = ResultTable()
        layout.addWidget(self.k_table, 1)
        return page

    def do_keyword_analysis(self) -> None:
        raw = self.k_input.toPlainText().replace(",", "\n")
        keywords = [k.strip() for k in raw.splitlines() if k.strip()][:100]
        if not keywords:
            QMessageBox.information(self, "안내", "키워드를 입력하세요.")
            return
        self.run_task(
            shopping.analyze_keywords,
            keywords,
            include_related=self.k_related.isChecked(),
            on_result=self._on_keyword_result,
            feature="쇼핑_키워드분석",
            busy_widgets=[self.k_btn],
        )

    def _on_keyword_result(self, rows: list[dict[str, Any]]) -> None:
        self.k_table.set_rows(rows)
        best = [r for r in rows if r["경쟁등급"].startswith(("S", "A"))]
        self.info(f"{len(rows)}개 분석 완료 · 진입 유망 키워드 {len(best)}개")

    def add_favorite_keyword(self) -> None:
        row = self.k_table.current_row_data()
        if not row:
            QMessageBox.information(self, "안내", "표에서 키워드를 선택하세요.")
            return
        with tx() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO favorites (user_id, kind, value, memo, at) VALUES (?,?,?,?,?)",
                (
                    auth_service.current_user.id,
                    "shopping_keyword",
                    row["키워드"],
                    f"검색량 {row['총검색량']}, 경쟁 {row['경쟁등급']}",
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
        self.info(f"'{row['키워드']}' 즐겨찾기에 추가했습니다.")

    # ==================================================================
    # 3) 순위 추적
    # ==================================================================
    def _build_rank_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.r_keyword = QLineEdit()
        self.r_keyword.setPlaceholderText("추적할 키워드")
        self.r_product = QLineEdit()
        self.r_product.setPlaceholderText("상품ID (가장 정확)")
        self.r_mall = QLineEdit()
        self.r_mall.setPlaceholderText("쇼핑몰명 (선택)")
        self.r_title = QLineEdit()
        self.r_title.setPlaceholderText("상품명 포함 문구 (선택)")
        self.r_pages = QSpinBox()
        self.r_pages.setRange(1, 10)
        self.r_pages.setValue(5)
        self.r_pages.setSuffix(" 페이지까지 탐색")

        check_btn = primary_button("지금 순위 확인")
        check_btn.clicked.connect(self.do_rank_check)
        add_btn = QPushButton("추적 목록에 추가")
        add_btn.clicked.connect(self.add_rank_target)
        refresh_btn = QPushButton("전체 갱신")
        refresh_btn.clicked.connect(self.refresh_all_targets)
        del_btn = QPushButton("선택 삭제")
        del_btn.clicked.connect(self.delete_rank_target)
        self.r_btn = check_btn

        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(3, 2)
        grid.addWidget(QLabel("키워드"), 0, 0)
        grid.addWidget(self.r_keyword, 0, 1)
        grid.addWidget(QLabel("상품ID"), 0, 2)
        grid.addWidget(self.r_product, 0, 3)
        grid.addWidget(QLabel("쇼핑몰"), 1, 0)
        grid.addWidget(self.r_mall, 1, 1)
        grid.addWidget(QLabel("상품명 포함"), 1, 2)
        grid.addWidget(self.r_title, 1, 3)
        grid.addWidget(self.r_pages, 2, 1)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        for b in (del_btn, refresh_btn, add_btn, check_btn):
            btn_row.addWidget(b)
        grid.addLayout(btn_row, 2, 2, 1, 2)
        layout.addWidget(card)

        group = QGroupBox("추적 목록")
        gl = QVBoxLayout(group)
        self.r_table = ResultTable()
        gl.addWidget(self.r_table)
        layout.addWidget(group, 1)

        hist_group = QGroupBox("순위 변동 기록 (목록에서 행 선택)")
        hl = QVBoxLayout(hist_group)
        self.r_history = ResultTable()
        self.r_history.setMaximumHeight(180)
        hl.addWidget(self.r_history)
        layout.addWidget(hist_group)

        self.r_table.itemSelectionChanged.connect(self.load_rank_history)
        return page

    def do_rank_check(self) -> None:
        if not self.r_keyword.text().strip():
            QMessageBox.information(self, "안내", "키워드를 입력하세요.")
            return
        self.run_task(
            shopping.find_rank,
            self.r_keyword.text(),
            product_id=self.r_product.text().strip(),
            mall_name=self.r_mall.text().strip(),
            title_contains=self.r_title.text().strip(),
            max_pages=self.r_pages.value(),
            on_result=self._on_rank_result,
            feature="쇼핑_순위확인",
            busy_widgets=[self.r_btn],
        )

    def _on_rank_result(self, row: dict[str, Any] | None) -> None:
        if not row:
            QMessageBox.information(
                self, "결과", f"{self.r_pages.value() * 100}위 내에서 상품을 찾지 못했습니다."
            )
            self.info("순위 없음")
            return
        QMessageBox.information(
            self,
            "순위 확인",
            f"현재 순위: {row['순위']}위 (약 {row['페이지']}페이지)\n"
            f"상품명: {row['상품명']}\n쇼핑몰: {row['쇼핑몰']}\n가격: {row['가격']:,}원",
        )
        self.info(f"{row['순위']}위 확인 ({shopping.now_stamp()})")

    def add_rank_target(self) -> None:
        keyword = self.r_keyword.text().strip()
        if not keyword:
            QMessageBox.information(self, "안내", "키워드를 입력하세요.")
            return
        user = auth_service.current_user
        count = get_conn().execute(
            "SELECT COUNT(*) AS c FROM rank_targets WHERE user_id=?", (user.id,)
        ).fetchone()["c"]
        limit = auth_service.max_rank_targets()
        if count >= limit:
            QMessageBox.warning(
                self, "플랜 제한", f"현재 플랜에서는 최대 {limit}개까지 추적할 수 있습니다."
            )
            return
        with tx() as conn:
            conn.execute(
                """INSERT OR IGNORE INTO rank_targets
                   (user_id, keyword, mall_name, product_id, title, created_at)
                   VALUES (?,?,?,?,?,?)""",
                (
                    user.id,
                    keyword,
                    self.r_mall.text().strip(),
                    self.r_product.text().strip(),
                    self.r_title.text().strip(),
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
        self.load_rank_targets()
        self.info("추적 목록에 추가했습니다.")

    def load_rank_targets(self) -> None:
        user = auth_service.current_user
        if not user:
            return
        rows = get_conn().execute(
            """SELECT t.id, t.keyword, t.mall_name, t.product_id, t.title,
                      (SELECT rank FROM rank_history h WHERE h.target_id=t.id ORDER BY h.id DESC LIMIT 1) AS last_rank,
                      (SELECT at FROM rank_history h WHERE h.target_id=t.id ORDER BY h.id DESC LIMIT 1) AS last_at
               FROM rank_targets t WHERE t.user_id=? ORDER BY t.id DESC""",
            (user.id,),
        ).fetchall()
        self.r_table.set_rows(
            [
                {
                    "ID": r["id"],
                    "키워드": r["keyword"],
                    "쇼핑몰": r["mall_name"],
                    "상품ID": r["product_id"],
                    "상품명포함": r["title"],
                    "최근순위": r["last_rank"] if r["last_rank"] else "-",
                    "확인시각": (r["last_at"] or "")[:19].replace("T", " "),
                }
                for r in rows
            ]
        )

    def delete_rank_target(self) -> None:
        row = self.r_table.current_row_data()
        if not row:
            return
        if QMessageBox.question(self, "확인", f"'{row['키워드']}' 추적을 삭제할까요?") != QMessageBox.StandardButton.Yes:
            return
        with tx() as conn:
            conn.execute("DELETE FROM rank_targets WHERE id=?", (row["ID"],))
        self.load_rank_targets()
        self.r_history.set_rows([])

    def refresh_all_targets(self) -> None:
        user = auth_service.current_user
        targets = get_conn().execute(
            "SELECT * FROM rank_targets WHERE user_id=?", (user.id,)
        ).fetchall()
        if not targets:
            QMessageBox.information(self, "안내", "추적 중인 항목이 없습니다.")
            return
        data = [dict(t) for t in targets]
        pages = self.r_pages.value()

        def job(items, progress=None, is_cancelled=None):
            results = []
            for idx, t in enumerate(items):
                if is_cancelled and is_cancelled():
                    break
                found = shopping.find_rank(
                    t["keyword"],
                    product_id=t["product_id"],
                    mall_name=t["mall_name"],
                    title_contains=t["title"],
                    max_pages=pages,
                )
                results.append((t["id"], found))
                if progress:
                    progress(int((idx + 1) / len(items) * 100), f"{t['keyword']} 확인")
            return results

        self.run_task(job, data, on_result=self._save_rank_results, feature="쇼핑_순위갱신")

    def _save_rank_results(self, results: list[tuple[int, dict[str, Any] | None]]) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with tx() as conn:
            for target_id, found in results:
                conn.execute(
                    "INSERT INTO rank_history (target_id, rank, page, price, at) VALUES (?,?,?,?,?)",
                    (
                        target_id,
                        found["순위"] if found else None,
                        found["페이지"] if found else None,
                        found["가격"] if found else None,
                        now,
                    ),
                )
        self.load_rank_targets()
        found_count = sum(1 for _, f in results if f)
        self.info(f"{len(results)}개 갱신 완료 (노출 {found_count}개)")

    def load_rank_history(self) -> None:
        row = self.r_table.current_row_data()
        if not row:
            return
        rows = get_conn().execute(
            "SELECT * FROM rank_history WHERE target_id=? ORDER BY id DESC LIMIT 100",
            (row["ID"],),
        ).fetchall()
        self.r_history.set_rows(
            [
                {
                    "확인시각": r["at"][:19].replace("T", " "),
                    "순위": r["rank"] if r["rank"] else "미노출",
                    "페이지": r["page"] or "-",
                    "가격": r["price"] or 0,
                }
                for r in rows
            ]
        )

    # ==================================================================
    # 4) 트렌드
    # ==================================================================
    def _build_trend_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.t_keywords = QLineEdit()
        self.t_keywords.setPlaceholderText("비교할 키워드를 쉼표로 구분 (최대 5개)")
        self.t_months = QSpinBox()
        self.t_months.setRange(1, 36)
        self.t_months.setValue(12)
        self.t_months.setSuffix(" 개월")
        self.t_unit = QComboBox()
        self.t_unit.addItems(["month", "week", "date"])
        self.t_device = QComboBox()
        self.t_device.addItems(["전체", "pc", "mo"])
        self.t_gender = QComboBox()
        self.t_gender.addItems(["전체", "m", "f"])

        self.t_btn = primary_button("트렌드 조회")
        self.t_btn.clicked.connect(self.do_trend)
        t_export = QPushButton("엑셀 저장")
        t_export.clicked.connect(lambda: self.t_table.export("쇼핑렌즈_트렌드"))

        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(3, 2)
        grid.addWidget(QLabel("키워드"), 0, 0)
        grid.addWidget(self.t_keywords, 0, 1, 1, 4)
        grid.addWidget(QLabel("기간"), 1, 0)
        grid.addWidget(self.t_months, 1, 1)
        grid.addWidget(QLabel("단위"), 1, 2)
        grid.addWidget(self.t_unit, 1, 3)
        grid.addWidget(QLabel("기기"), 2, 0)
        grid.addWidget(self.t_device, 2, 1)
        grid.addWidget(QLabel("성별"), 2, 2)
        grid.addWidget(self.t_gender, 2, 3)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(t_export)
        row.addWidget(self.t_btn)
        grid.addLayout(row, 3, 0, 1, 5)
        layout.addWidget(card)

        self.t_table = ResultTable()
        layout.addWidget(self.t_table, 1)
        return page

    def do_trend(self) -> None:
        keywords = [k.strip() for k in self.t_keywords.text().split(",") if k.strip()]
        if not keywords:
            QMessageBox.information(self, "안내", "키워드를 입력하세요.")
            return
        device = self.t_device.currentText()
        gender = self.t_gender.currentText()
        self.run_task(
            shopping.search_trend,
            keywords,
            months=self.t_months.value(),
            time_unit=self.t_unit.currentText(),
            device="" if device == "전체" else device,
            gender="" if gender == "전체" else gender,
            on_result=self._on_trend_result,
            feature="쇼핑_트렌드",
            busy_widgets=[self.t_btn],
        )

    def _on_trend_result(self, data: dict[str, Any]) -> None:
        rows = shopping.parse_trend_result(data)
        self.t_table.set_rows(rows)
        self.info(f"{len(rows)}개 데이터 포인트 조회 완료")

    # ==================================================================
    def on_login(self) -> None:
        """로그인 직후 사용자별 데이터 로드."""
        self.load_rank_targets()
