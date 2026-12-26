"""Balance evidence order and translate private labels to stable results."""
import random


def schedule(authors):
    order = list(authors)
    random.shuffle(order)
    return [dict(judge=model, labels={str(i): key for i, key in enumerate(order[n:] + order[:n], 1)})
            for n, model in enumerate(authors.values())]


def validate(ballot, labels):
    if not isinstance(ballot, dict) or set(ballot) != {"ranking", "reviews"}:
        raise ValueError("Missing ballot fields.")
    ranking, reviews = ballot["ranking"], ballot["reviews"]
    if (not isinstance(ranking, list) or len(ranking) != len(labels)
            or not all(label in ranking for label in labels)):
        raise ValueError("Rank each local label exactly once.")
    if (not isinstance(reviews, dict) or set(reviews) != set(labels)
            or not all(isinstance(value, str) and value.strip() for value in reviews.values())):
        raise ValueError("Critique each local label.")


def tally(authors, slots):
    if len(slots) != len(authors) or any("ballot" not in slot for slot in slots):
        raise ValueError("Every slot must be complete before counting.")
    points = dict.fromkeys(authors, 0)
    ballots = []
    for slot in slots:
        labels, ballot = slot["labels"], slot["ballot"]
        ranking = [labels[label] for label in ballot["ranking"]]
        points[ranking[0]] += 1
        ballots.append(dict(judge=slot["judge"], ranking=ranking, labels=labels,
                            reviews={labels[label]: review for label, review in ballot["reviews"].items()}))
    high = max(points.values())
    winners = [key for key, score in points.items() if score == high]
    return dict(points=points, winners=winners, ballots=ballots)
