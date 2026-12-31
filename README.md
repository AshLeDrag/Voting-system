# Voting Simulator


- Create or open a named candidate list (an election).
- Drag names from the search catalogue to either ranking. Drag within a ranking to reorder. A candidate cannot appear in both rankings, nor twice within one ranking.
- Save ballot creates a new ballot and clears both rankings. Edit (purple pen) loads an existing ballot; Update ballot replaces it. Delete (red cross) removes it.
- An elections.json is created next to the source files automatically. Every explicitly saved change is committed immediately. Save and Return / Save and Exit also save a changed draft before leaving.
- Deleting a candidate list deletes its ballots as well, after confirmation. A candidate referenced in an existing ballot cannot be removed until those ballots are edited or deleted.
- The two input lists are independent and may be partial. A ballot with only the least-liked list does not count in the ordinary first-choice comparison.

Json schema: 
``` Json
{
  "Election 1" : {
    "Candidates": ["Candidate 1", "Candidate 2", "Candidate 3", "Candidate 4"],
    "Votes" : {
      "Vote 1": {
        "Most": ["Candidate 1", "Candidate 2"],
        "Least": ["Candidate 4", "Candidate 3"]
      },
      "Vote 2": {
        "Most": ["Candidate 3", "Candidate 1"],
        "Least": ["Candidate 2"]
      },
      "Vote 3": {
        "Most": ["Candidate 4"],
        "Least": ["Candidate 1", "Candidate 3"]
      }
    }
  },
  "Election 2" : {
    "Candidates": ["Candidate 1", "Candidate 2", "Candidate 3", "Candidate 4"],
    "Votes" : {
      "Vote 1": {
        "Most": ["Candidate 1", "Candidate 2"],
        "Least": ["Candidate 4", "Candidate 3"]
      },
      "Vote 2": {
        "Most": ["Candidate 3", "Candidate 1"],
        "Least": ["Candidate 2"]
      },
      "Vote 3": {
        "Most": ["Candidate 4"],
        "Least": ["Candidate 1", "Candidate 3"]
      }
    }
  }
}
```