import tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication
from database import Database
from main import VotingWindow, list_values
from scoring import ordinary_results

app = QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "test.db"
    db = Database(path)
    window = VotingWindow(db)
    window.show()
    window.show_editor()
    window.election_name.setText("Test election")
    for candidate in ["Bob", "Alice", "Charlie"]:
        window.candidate_input.setText(candidate)
        window.add_candidate()
    window.save_election(True)
    app.processEvents()
    assert window.catalogue.count() == 3
    assert list_values(window.catalogue) == ["Alice", "Bob", "Charlie"]
    window.filter_candidates("ali")
    assert not window.catalogue.item(0).isHidden()
    assert window.catalogue.item(1).isHidden()
    window.favorites.addItems(["Alice", "Bob"])
    window.least_favorites.addItems(["Charlie"])
    assert window.save_ballot()
    ballots = db.ballots(window.election_id)
    assert ballots[0]["favorites"] == ["Alice", "Bob"]
    assert ballots[0]["least_favorites"] == ["Charlie"]
    assert window.saved.count() == 1
    assert window.ordinary.count() == 3
    window.edit_ballot(ballots[0]["id"])
    window.favorites.clear()
    window.favorites.addItem("Bob")
    assert window.save_ballot()
    eid = window.election_id
    assert ordinary_results(window.candidates, db.ballots(eid))[0][:2] == ("Bob", 1)
    window.close()
    db = Database(path)
    assert db.ballots(eid)[0]["favorites"] == ["Bob"]
    db.delete_election(eid)
    assert db.ballots(eid) == []
    db.close()
print("PASS: window, election creation, sorting, search, ballot save/edit, results, persistence, cascade delete")
