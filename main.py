import sys
from PySide6.QtCore import Qt, QMimeData, Signal, QPoint, QRect, QSize
from PySide6.QtGui import QDrag, QPixmap, QPainter, QColor, QPen, QIcon, QPainterPath
from PySide6.QtWidgets import (
    QApplication, QWidget, QStackedWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QAbstractItemView, QMessageBox, QProgressBar, QScrollArea
)

from database import Database
from scoring import custom_results, ordinary_results

MIME = "application/x-election-candidate"


def action_icon(kind):
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(2, 2)
    color = QColor("#793bb1" if kind == "edit" else "#c62828")
    pen = QPen(color, 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    if kind == "edit":
        path = QPainterPath()
        path.moveTo(4, 20)
        path.lineTo(5, 14)
        path.lineTo(16, 3)
        path.lineTo(21, 8)
        path.lineTo(10, 19)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(13, 6, 18, 11)
    else:
        painter.drawLine(6, 6, 18, 18)
        painter.drawLine(18, 6, 6, 18)

    painter.end()
    return QIcon(pixmap)


def button(text, callback, kind=None):
    b = QPushButton(text)
    if kind:
        b.setObjectName(kind)
    if kind in ("edit", "delete"):
        label = "Modify" if kind == "edit" else "Delete"
        if text == "Remove selected":
            label = "Remove selected candidate"
        b.setText("")
        b.setIcon(action_icon(kind))
        b.setIconSize(QSize(20, 20))
        b.setFixedSize(34, 34)
        b.setToolTip(label)
        b.setAccessibleName(label)
    b.clicked.connect(callback)
    return b


def column(title):
    w = QWidget()
    layout = QVBoxLayout(w)
    layout.setContentsMargins(8, 8, 8, 8)
    heading = QLabel(title)
    heading.setObjectName("sectionTitle")
    heading.setWordWrap(True)
    layout.addWidget(heading)
    return w, layout


def list_values(widget):
    return [widget.item(i).text() for i in range(widget.count())]


def row_item(target, label, actions):
    item = QListWidgetItem()
    target.addItem(item)
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(3, 3, 3, 3)
    for symbol, callback, kind in actions.get("left", []):
        layout.addWidget(button(symbol, callback, kind))
    text = QLabel(label)
    text.setWordWrap(True)
    layout.addWidget(text, 1)
    for symbol, callback, kind in actions.get("right", []):
        layout.addWidget(button(symbol, callback, kind))
    item.setSizeHint(row.sizeHint())
    target.setItemWidget(item, row)


class CandidateDragList(QListWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setDropIndicatorShown(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.drop_index = None
        self.peers = []

    def startDrag(self, supported_actions):
        item = self.currentItem()
        if not item:
            return

        data = QMimeData()
        data.setData(MIME, item.text().encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(data)

        width = max(120, self.fontMetrics().horizontalAdvance(item.text()) + 44)
        height = 34
        pixmap = QPixmap(width, height)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#245c91"), 1.5))
        painter.setBrush(QColor("#e2eefb"))
        painter.drawRoundedRect(QRect(1, 1, width - 2, height - 2), 7, 7)
        painter.setFont(self.font())
        painter.setPen(QColor("#233345"))
        painter.drawText(QRect(12, 0, width - 24, height),
                         Qt.AlignmentFlag.AlignVCenter, item.text())
        painter.end()
        drag.setPixmap(pixmap)
        drag.setHotSpot(QPoint(15, height // 2))

        drag.exec(Qt.DropAction.MoveAction)
        self.clear_indicator()

    def valid_source(self, event):
        return (event.mimeData().hasFormat(MIME)
                and isinstance(event.source(), CandidateDragList)
                and (event.source() is self or event.source() in self.peers))

    def dragEnterEvent(self, event):
        if self.valid_source(event):
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
        else:
            event.ignore()

    def insertion_index(self, pos):
        item = self.itemAt(pos)
        if item is None:
            return self.count()
        index = self.row(item)
        if pos.y() > self.visualItemRect(item).center().y():
            index += 1
        return index

    def dragMoveEvent(self, event):
        if not self.valid_source(event):
            self.clear_indicator()
            event.ignore()
            return
        pos = event.position().toPoint()
        if pos.y() < 24:
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - 1)
        elif pos.y() > self.viewport().height() - 24:
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() + 1)
        self.drop_index = self.insertion_index(pos)
        self.viewport().update()
        event.setDropAction(Qt.DropAction.MoveAction)
        event.accept()

    def clear_indicator(self):
        self.drop_index = None
        self.viewport().update()

    def dragLeaveEvent(self, event):
        self.clear_indicator()
        super().dragLeaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.drop_index is None:
            return
        if not self.count():
            y = 8
        elif self.drop_index >= self.count():
            y = self.visualItemRect(self.item(self.count() - 1)).bottom() + 1
        else:
            y = self.visualItemRect(self.item(self.drop_index)).top()
        painter = QPainter(self.viewport())
        painter.setPen(QPen(QColor("#245c91"), 2))
        painter.drawLine(4, y, self.viewport().width() - 4, y)
        painter.end()

    def dropEvent(self, event):
        if not self.valid_source(event):
            event.ignore()
            self.clear_indicator()
            return
        name = bytes(event.mimeData().data(MIME)).decode("utf-8")
        index = self.insertion_index(event.position().toPoint())
        moved = self.move_candidate(event.source(), name, index)
        self.clear_indicator()
        if moved:
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
        else:
            event.ignore()

    def move_candidate(self, source, name, index):
        if source is not self and source not in self.peers:
            return False
        names = list_values(source)
        if name not in names:
            return False
        old = names.index(name)
        if source is not self and name in list_values(self):
            return False
        if isinstance(self, Catalogue) and source is self:
            return False
        item = source.takeItem(old)
        if source is self and old < index:
            index -= 1
        self.insertItem(max(0, min(index, self.count())), item)
        self.setCurrentItem(item)
        self.changed.emit()
        return True


class Catalogue(CandidateDragList):
    """Unassigned candidates, filtered by name and sorted alphabetically."""


class Ranking(CandidateDragList):

    def remove_selected(self):
        if self.currentRow() >= 0:
            self.takeItem(self.currentRow())
            self.changed.emit()


class VotingWindow(QWidget):
    def __init__(self, database):
        super().__init__()
        self.db = database
        self.setWindowTitle("Voting Simulator")
        self.resize(1500, 780)
        self.setMinimumSize(980, 600)
        self.stack = QStackedWidget()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.addWidget(self.stack)
        self.editor_id = None
        self.election_id = None
        self.ballot_id = None
        self.draft_original = ([], [])
        self.show_home()

    def page(self, title):
        while self.stack.count():
            old = self.stack.widget(0)
            self.stack.removeWidget(old)
            old.deleteLater()
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)
        self.stack.addWidget(page)
        return layout

    def show_home(self):
        self.election_id = None
        layout = self.page("Voting Simulator")
        layout.addStretch()
        layout.addWidget(button("Open candidate list", self.show_elections))
        layout.addWidget(button("New candidate list", lambda: self.show_editor(), "primary"))
        layout.addStretch()

    def show_elections(self):
        self.election_id = None
        layout = self.page("Saved candidate lists")
        listing = QListWidget()
        layout.addWidget(listing, 1)
        for election in self.db.elections():
            eid = election["id"]
            row_item(listing, election["name"], {
                "left": [("✕", lambda checked=False, i=eid: self.delete_election(i), "delete")],
                "right": [
                    ("Modify", lambda checked=False, i=eid: self.show_editor(i), "edit"),
                    ("Select", lambda checked=False, i=eid: self.show_voting(i), "primary")
                ]
            })
        layout.addWidget(button("Back", self.show_home))

    def delete_election(self, eid):
        if self.confirm("Delete this candidate list and all its saved ballots?"):
            self.db.delete_election(eid)
            self.show_elections()

    def show_editor(self, eid=None):
        self.editor_id = eid
        election = self.db.election(eid) if eid is not None else {"name": "", "candidates": []}
        self.editor_candidates = list(election["candidates"])
        layout = self.page("Modify candidate list" if eid is not None else "New candidate list")
        layout.addWidget(QLabel("List name"))
        self.election_name = QLineEdit(election["name"])
        layout.addWidget(self.election_name)
        layout.addWidget(QLabel("Candidate name"))
        entry = QHBoxLayout()
        self.candidate_input = QLineEdit()
        self.candidate_input.setPlaceholderText("Enter a name")
        self.candidate_input.returnPressed.connect(self.add_candidate)
        entry.addWidget(self.candidate_input, 1)
        entry.addWidget(button("Add", self.add_candidate, "primary"))
        layout.addLayout(entry)
        self.editor_list = QListWidget()
        layout.addWidget(self.editor_list, 1)
        self.refresh_editor()
        bottom = QHBoxLayout()
        bottom.addWidget(button("Cancel", self.show_elections if eid is not None else self.show_home))
        bottom.addStretch()
        bottom.addWidget(button("Save and return", lambda: self.save_election(False)))
        bottom.addWidget(button("Save and use", lambda: self.save_election(True), "primary"))
        layout.addLayout(bottom)

    def refresh_editor(self):
        self.editor_list.clear()
        for name in sorted(self.editor_candidates, key=str.casefold):
            row_item(self.editor_list, name, {
                "right": [("✕", lambda checked=False, n=name: self.remove_candidate(n), "delete")]
            })

    def add_candidate(self):
        name = self.candidate_input.text().strip()
        if not name:
            return
        if name.casefold() in {c.casefold() for c in self.editor_candidates}:
            self.warn("That candidate already exists.")
            return
        self.editor_candidates.append(name)
        self.candidate_input.clear()
        self.refresh_editor()

    def remove_candidate(self, name):
        self.editor_candidates.remove(name)
        self.refresh_editor()

    def save_election(self, use):
        try:
            eid = self.db.save_election(self.election_name.text(),
                                        self.editor_candidates, self.editor_id)
        except ValueError as exc:
            self.warn(str(exc))
            return
        if use:
            self.show_voting(eid)
        else:
            self.show_home()

    def show_voting(self, eid):
        self.election_id = eid
        election = self.db.election(eid)
        self.candidates = election["candidates"]
        layout = self.page(election["name"])
        self.ballot_status = QLabel()
        layout.addWidget(self.ballot_status)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        area = QWidget()
        area.setMinimumWidth(1320)
        panes = QHBoxLayout(area)
        panes.setSpacing(6)
        scroll.setWidget(area)
        layout.addWidget(scroll, 1)

        pane, col = column("All candidates")
        panes.addWidget(pane, 1)
        search = QLineEdit()
        search.setPlaceholderText("Search candidates...")
        self.catalogue = Catalogue()
        self.search = search
        self.catalogue.addItems(self.candidates)
        search.textChanged.connect(self.filter_candidates)
        col.addWidget(search)
        col.addWidget(self.catalogue, 1)
        hint = QLabel("Drag a candidate into either ranking.")
        hint.setWordWrap(True)
        col.addWidget(hint)

        pane, col = column("Most liked ↓")
        panes.addWidget(pane, 1)
        self.favorites = Ranking()
        col.addWidget(self.favorites, 1)
        col.addWidget(button("Remove selected", self.favorites.remove_selected, "delete"))

        pane, col = column("Least liked ↓")
        panes.addWidget(pane, 1)
        self.least_favorites = Ranking()
        col.addWidget(self.least_favorites, 1)
        col.addWidget(button("Remove selected", self.least_favorites.remove_selected, "delete"))

        candidate_widgets = [self.catalogue, self.favorites, self.least_favorites]
        for widget in candidate_widgets:
            widget.peers = [other for other in candidate_widgets if other is not widget]
            widget.changed.connect(self.refresh_catalogue)

        pane, col = column("Saved ballots")
        panes.addWidget(pane, 1)
        self.saved = QListWidget()
        col.addWidget(self.saved, 1)
        col.addWidget(button("New ballot / clear", self.start_new_ballot))

        pane, col = column("Your voting system")
        panes.addWidget(pane, 1)
        self.custom = QListWidget()
        col.addWidget(self.custom, 1)
        self.custom_note = QLabel()
        self.custom_note.setWordWrap(True)
        col.addWidget(self.custom_note)

        pane, col = column("Ordinary voting")
        panes.addWidget(pane, 1)
        self.ordinary = QListWidget()
        col.addWidget(self.ordinary, 1)
        self.winner_label = QLabel()
        self.winner_label.setWordWrap(True)
        col.addWidget(self.winner_label)

        bottom = QHBoxLayout()
        self.save_ballot_btn = button("Save ballot", self.save_ballot, "primary")
        bottom.addWidget(self.save_ballot_btn)
        bottom.addStretch()
        bottom.addWidget(button("Save and Return", lambda: self.leave_voting(False)))
        bottom.addWidget(button("Save and Exit", lambda: self.leave_voting(True), "primary"))
        layout.addLayout(bottom)
        self.reset_ballot()
        self.refresh_ballots()
        self.refresh_results()

    def refresh_catalogue(self):
        assigned = set(list_values(self.favorites)) | set(list_values(self.least_favorites))
        self.catalogue.clear()
        self.catalogue.addItems([c for c in self.candidates if c not in assigned])
        self.filter_candidates(self.search.text())

    def filter_candidates(self, query):
        for i in range(self.catalogue.count()):
            item = self.catalogue.item(i)
            item.setHidden(query.casefold() not in item.text().casefold())

    def draft(self):
        return list_values(self.favorites), list_values(self.least_favorites)

    def has_unsaved_draft(self):
        return self.draft() != self.draft_original

    def reset_ballot(self):
        self.ballot_id = None
        self.favorites.clear()
        self.least_favorites.clear()
        self.draft_original = ([], [])
        self.refresh_catalogue()
        self.ballot_status.setText("Creating a new ballot")
        self.save_ballot_btn.setText("Save ballot")

    def start_new_ballot(self):
        if not self.has_unsaved_draft() or self.confirm("Discard your unsaved ballot changes?"):
            self.reset_ballot()

    def save_ballot(self):
        try:
            self.db.save_ballot(self.election_id, *self.draft(), self.ballot_id)
        except ValueError as exc:
            self.warn(str(exc))
            return False
        self.reset_ballot()
        self.refresh_ballots()
        self.refresh_results()
        return True

    def refresh_ballots(self):
        self.saved.clear()
        for number, ballot in enumerate(self.db.ballots(self.election_id), 1):
            bid = ballot["id"]
            top = ballot["favorites"][0] if ballot["favorites"] else "—"
            bottom = ballot["least_favorites"][0] if ballot["least_favorites"] else "—"
            row_item(self.saved, f"Ballot {number}\nTop: {top}\nBottom: {bottom}", {
                "right": [
                    ("✎", lambda checked=False, i=bid: self.edit_ballot(i), "edit"),
                    ("✕", lambda checked=False, i=bid: self.delete_ballot(i), "delete")
                ]
            })

    def edit_ballot(self, bid):
        if self.has_unsaved_draft() and not self.confirm("Discard the current unsaved changes?"):
            return
        ballot = next(b for b in self.db.ballots(self.election_id) if b["id"] == bid)
        self.ballot_id = bid
        self.favorites.clear()
        self.least_favorites.clear()
        self.favorites.addItems(ballot["favorites"])
        self.least_favorites.addItems(ballot["least_favorites"])
        self.refresh_catalogue()
        self.draft_original = self.draft()
        self.ballot_status.setText(f"Editing saved ballot #{bid}")
        self.save_ballot_btn.setText("Update ballot")

    def delete_ballot(self, bid):
        if self.confirm("Delete this saved ballot?"):
            self.db.delete_ballot(self.election_id, bid)
            if self.ballot_id == bid:
                self.reset_ballot()
            self.refresh_ballots()
            self.refresh_results()

    def result_row(self, target, label, percentage):
        item = QListWidgetItem()
        target.addItem(item)
        row = QWidget()
        box = QVBoxLayout(row)
        box.setContentsMargins(5, 5, 5, 5)
        lab = QLabel(label)
        lab.setWordWrap(True)
        box.addWidget(lab)
        bar = QProgressBar()
        bar.setRange(0, 1000)
        bar.setValue(round(percentage * 10))
        bar.setFormat(f"{percentage:.1f}%")
        box.addWidget(bar)
        item.setSizeHint(row.sizeHint())
        target.setItemWidget(item, row)

    def refresh_results(self):
        ballots = self.db.ballots(self.election_id)
        self.ordinary.clear()
        ordinary = ordinary_results(self.candidates, ballots)
        for name, count, percentage in ordinary:
            self.result_row(self.ordinary, f"{name} · {count} vote(s)", percentage)
        if not any(count for _, count, _ in ordinary):
            self.winner_label.setText("No first-choice votes yet.")
        else:
            winners = [name for name, count, _ in ordinary if count == ordinary[0][1]]
            self.winner_label.setText(("Winner: " if len(winners) == 1 else "Tie: ") + ", ".join(winners))

        self.custom.clear()
        try:
            result = custom_results(self.candidates, ballots)
            if result is None:
                self.custom.addItems(self.candidates)
                self.custom_note.setText("Scoring not implemented. Edit custom_results() in scoring.py.")
                return
            result = list(result)
            if len(result) != len(self.candidates) or {n for n, p in result} != set(self.candidates):
                raise ValueError("Return every candidate exactly once.")
            for name, percent in result:
                if not 0 <= percent <= 100:
                    raise ValueError("Percentages must be between 0 and 100.")
                self.result_row(self.custom, name, percent)
            self.custom_note.setText("Your calculated ranking")
        except Exception as exc:
            self.custom.clear()
            self.custom_note.setText(f"Scoring error: {exc}")

    def leave_voting(self, exit_app):
        if self.has_unsaved_draft() and not self.save_ballot():
            return
        if exit_app:
            self.close()
        else:
            self.show_home()

    def warn(self, message):
        QMessageBox.warning(self, "Voting Simulator", message)

    def confirm(self, message):
        return QMessageBox.question(self, "Voting Simulator", message) == QMessageBox.StandardButton.Yes

    def closeEvent(self, event):
        if self.election_id is not None and self.has_unsaved_draft():
            if not self.confirm("Exit without saving your current ballot changes?"):
                event.ignore()
                return
        self.db.close()
        event.accept()


STYLE = """
QWidget { font-size: 13px; color: #233345; background: #f5f7fa; }
QLabel#pageTitle { font-size: 28px; font-weight: 700; padding: 6px 0 12px; }
QLabel#sectionTitle { font-size: 15px; font-weight: 650; }
QPushButton { background: white; border: 1px solid #d5dce5; border-radius: 6px; padding: 8px 12px; }
QPushButton:hover { background: #e8eef5; }
QPushButton#primary { color: white; background: #245c91; border: 1px solid #245c91; }
QPushButton#primary:hover { background: #174875; }
QPushButton#delete { padding: 4px; }
QPushButton#delete:hover { background: #fee7e7; }
QPushButton#edit { padding: 4px; }
QPushButton#edit:hover { background: #f0e5fa; }
QLineEdit, QListWidget { background: white; border: 1px solid #d5dce5; border-radius: 6px; padding: 5px; }
QListWidget::item { padding: 4px; }
QListWidget::item:selected { background: #d7e8f9; color: #233345; }
QProgressBar { border: 0; border-radius: 5px; background: #e0e6ea; text-align: center; min-height: 19px; }
QProgressBar::chunk { background: #49b878; border-radius: 5px; }
"""


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = VotingWindow(Database())
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()