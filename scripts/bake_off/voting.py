"""Balance evidence order, validate local choices and count only complete votes."""
import random


def schedule(authors):
    order = list(authors)
    random.shuffle(order)
    return [dict(judge=model, labels={str(i): key for i, key in enumerate(order[n:] + order[:n], 1)})
            for n, model in enumerate(authors.values())]


def validate(ballot, labels, criteria):
    def check(condition):
        if not condition:
            raise ValueError("Invalid or incomplete ballot.")

    def keys(obj, expected):
        check(isinstance(obj, dict) and set(obj) == set(expected))

    def text(value):
        check(isinstance(value, str) and value.strip())

    keys(ballot, ["ranking", "reviews", "nominations"])
    ranking = ballot["ranking"]
    check(isinstance(ranking, list) and len(ranking) == len(labels)
          and all(label in ranking for label in labels))
    keys(ballot["reviews"], labels)
    for review in ballot["reviews"].values():
        keys(review, ["critique", "borrow"])
        text(review["borrow"])
        keys(review["critique"], criteria)
        for critique in review["critique"].values():
            text(critique)
    keys(ballot["nominations"], criteria)
    for nomination in ballot["nominations"].values():
        keys(nomination, ["choice", "reason"])
        check(isinstance(nomination["choice"], str) and nomination["choice"] in labels)
        text(nomination["reason"])


def leaders(scores):
    high = max(scores.values())
    return [key for key, score in scores.items() if score == high]


def tally(authors, slots, criteria):
    if len(slots) != len(authors) or any("ballot" not in slot for slot in slots):
        raise ValueError("Every slot must be complete before counting.")
    points = dict.fromkeys(authors, 0)
    first_choices = points.copy()
    counts = {name: points.copy() for name in criteria}
    ballots = []
    for slot in slots:
        labels, ballot = slot["labels"], slot["ballot"]
        validate(ballot, labels, criteria)
        ranking = [labels[label] for label in ballot["ranking"]]
        first_choices[ranking[0]] += 1
        self_rank = None
        for rank, key in enumerate(ranking, 1):
            points[key] += len(authors) - rank
            if authors[key] == slot["judge"]:
                self_rank = rank
        nominations = {}
        for name, vote in ballot["nominations"].items():
            choice = labels[vote["choice"]]
            counts[name][choice] += 1
            nominations[name] = dict(vote, choice=choice)
        ballots.append(dict(judge=slot["judge"], ranking=ranking, self_rank=self_rank,
                            nominations=nominations, labels=labels,
                            reviews={labels[key]: value for key, value in ballot["reviews"].items()}))
    return dict(points=points, winners=leaders(points), first_choices=first_choices, ballots=ballots,
                criteria={name: dict(counts=values, leaders=leaders(values),
                                     unanimous=max(values.values()) == len(slots))
                          for name, values in counts.items()})
