def calculate_scores(candidates, ballots):
    nbr_cand = len(candidates)

    scores = dict.fromkeys(candidates, 0.0)

    for ballot in ballots:
        most = ballot["favorites"]
        least = ballot["least_favorites"]

        unclassed = [
            candidate for candidate in candidates
            if candidate not in most
            and candidate not in least
        ]

        # Most liked candidates
        for rank, candidate in enumerate(most):
            scores[candidate] += 1 + nbr_cand - rank

        # Least liked candidates
        for rank, candidate in enumerate(least):
            scores[candidate] -= 2 ** (-rank)

        # Unclassified candidates
        if unclassed:
            points = (nbr_cand - len(most)) / len(unclassed)

            for candidate in unclassed:
                scores[candidate] += points

    return scores



def custom_results(candidates, ballots):
    scores = calculate_scores(candidates, ballots)

    n = len(candidates)
    v = len(ballots)

    ranking = sorted(
        scores.items(),
        key=lambda item: item[1],
        reverse=True
    )

    if v == 0:
        return [(name, 0) for name, score in ranking]

    return [
        (name, 100 * (score + v) / (v * (n + 2)))
        for name, score in ranking
    ]


def ordinary_results(candidates, ballots):
    """Ordinary first-choice baseline: only the top favorite counts."""
    counts = dict.fromkeys(candidates, 0)
    for ballot in ballots:
        if ballot["favorites"]:
            counts[ballot["favorites"][0]] += 1
    total = sum(counts.values())
    return sorted(((name, count, 100 * count / total if total else 0)
                   for name, count in counts.items()),
                  key=lambda row: (-row[1], row[0].casefold()))
