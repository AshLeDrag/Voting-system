import json
import os
import tempfile
import sys
from copy import deepcopy
from pathlib import Path


class Database:
    def __init__(self, path=None):
        if getattr(sys, "frozen", False):
            base_path = Path(sys.executable).parent
        else:
            base_path = Path(__file__).parent

        self.path = (
            Path(path) if path is not None
            else base_path / "elections.json"
        )
        self.data = json.loads(self.path.read_text(encoding="utf-8-sig"))
        self._validate(self.data)

    @staticmethod
    def _validate(data):
        if not isinstance(data, dict):
            raise ValueError("elections.json must contain an object of elections.")
        for name, election in data.items():
            if not isinstance(election, dict):
                raise ValueError(f"{name}: invalid election object.")
            candidates = election.get("Candidates")
            votes = election.get("Votes")
            if (not isinstance(candidates, list)
                    or any(not isinstance(c, str) for c in candidates)
                    or not isinstance(votes, dict)):
                raise ValueError(f"{name}: expected Candidates list and Votes object.")
            for key, vote in votes.items():
                if not key.startswith("Vote ") or not key[5:].isdigit():
                    raise ValueError(f"{name}: invalid vote label {key}.")
                if not isinstance(vote, dict):
                    raise ValueError(f"{name}: {key} must contain Most and Least lists.")
                for ranking in ("Most", "Least"):
                    values = vote.get(ranking)
                    if not isinstance(values, list) or any(not isinstance(c, str) for c in values):
                        raise ValueError(f"{name}: {key} has an invalid {ranking} list.")

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent,
                prefix=".elections-", suffix=".tmp", delete=False
            ) as file:
                temp_path = Path(file.name)
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

    def _commit(self, data):
        self._write(data)
        self.data = data

    def elections(self):
        return [
            {"id": name, "name": name}
            for name in sorted(self.data, key=str.casefold)
        ]

    def election(self, election_id):
        election = self.data[election_id]
        return {
            "id": election_id,
            "name": election_id,
            "candidates": election["Candidates"].copy()
        }

    def save_election(self, name, candidates, election_id=None):
        name = name.strip()
        candidates = sorted((c.strip() for c in candidates), key=str.casefold)
        if not name or not candidates or any(not c for c in candidates):
            raise ValueError("Enter an election name and at least one candidate.")
        if len({c.casefold() for c in candidates}) != len(candidates):
            raise ValueError("Candidate names must be unique.")
        if any(n != election_id and n.casefold() == name.casefold() for n in self.data):
            raise ValueError("An election with this name already exists.")

        data = deepcopy(self.data)
        if election_id is None:
            data[name] = {"Candidates": candidates, "Votes": {}}
        else:
            election = data[election_id]
            used = {c for ballot in election["Votes"].values()
                    for key in ("Most", "Least") for c in ballot[key]}
            if not used.issubset(candidates):
                raise ValueError("A removed candidate appears on a saved ballot. "
                                 "Delete or edit those ballots first.")
            election["Candidates"] = candidates
            if election_id != name:
                del data[election_id]
                data[name] = election

        self._commit(data)
        return name

    def delete_election(self, election_id):
        data = deepcopy(self.data)
        del data[election_id]
        self._commit(data)

    def ballots(self, election_id):
        votes = self.data.get(election_id, {}).get("Votes", {})
        return [
            {"id": int(key[5:]), "favorites": vote["Most"].copy(),
             "least_favorites": vote["Least"].copy()}
            for key, vote in sorted(votes.items(), key=lambda pair: int(pair[0][5:]))
        ]

    def save_ballot(self, election_id, favorites, least_favorites, ballot_id=None):
        allowed = set(self.data[election_id]["Candidates"])
        for ranking in (favorites, least_favorites):
            if len(set(ranking)) != len(ranking) or not set(ranking) <= allowed:
                raise ValueError("Each ranking must contain unique, known candidates.")
        if set(favorites) & set(least_favorites):
            raise ValueError("A candidate can only appear in one ranking per ballot.")
        if not favorites and not least_favorites:
            raise ValueError("Add at least one candidate before saving the ballot.")

        data = deepcopy(self.data)
        votes = data[election_id]["Votes"]
        if ballot_id is None:
            ballot_id = max((int(key[5:]) for key in votes), default=0) + 1
        elif f"Vote {ballot_id}" not in votes:
            raise ValueError("That ballot no longer exists.")
        votes[f"Vote {ballot_id}"] = {
            "Most": list(favorites),
            "Least": list(least_favorites)
        }
        self._commit(data)
        return ballot_id

    def delete_ballot(self, election_id, ballot_id):
        data = deepcopy(self.data)
        del data[election_id]["Votes"][f"Vote {ballot_id}"]
        self._commit(data)

    def close(self):
        pass
