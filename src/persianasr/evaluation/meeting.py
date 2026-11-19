"""Semantic metrics require human judgments; structural citations are scored elsewhere."""


def human_metrics(judgments):
    if judgments.get("human_review_status") != "reviewed":
        raise ValueError("Independent human review is required before quality scores")

    def count(key):
        value = judgments[key]
        if type(value) is not int or value < 0:
            raise ValueError("Counts must be nonnegative integers")
        return value

    def ratio(numerator, denominator):
        return numerator / denominator if denominator else None

    result = {}
    for kind in ("decision", "action"):
        tp, fp, fn = (count(kind + "_" + k) for k in ("tp", "fp", "fn"))
        result[kind + "_precision"] = ratio(tp, tp + fp)
        result[kind + "_recall"] = ratio(tp, tp + fn)
    for kind in ("fact", "topic", "owner", "deadline", "citation"):
        correct, total = count(kind + "_correct"), count(kind + "_total")
        if correct > total:
            raise ValueError("Correct judgments exceed total")
        result[
            kind + "_accuracy"
            if kind not in ("topic", "citation")
            else kind + ("_coverage" if kind == "topic" else "_support_rate")
        ] = ratio(correct, total)
    unsupported, claims = count("unsupported_claims"), count("claim_total")
    if unsupported > claims:
        raise ValueError("Unsupported claims exceed total")
    result["unsupported_claim_rate"] = ratio(unsupported, claims)
    return result
