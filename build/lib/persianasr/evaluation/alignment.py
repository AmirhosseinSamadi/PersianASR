"""Bounded word-level traceback with the same tie policy as the count-only metrics."""

from dataclasses import asdict, dataclass
from typing import Literal, Sequence


@dataclass(frozen=True)
class Edit:
    operation: Literal["substitution", "deletion", "insertion"]
    reference_index: int
    prediction_index: int
    reference: str | None
    prediction: str | None

    def as_dict(self) -> dict:
        return asdict(self)


def align_errors(
    reference: Sequence[str], prediction: Sequence[str], max_cells: int = 2_000_000
) -> tuple[Edit, ...]:
    """Indices are zero-based; absent-side indices mark the insertion/deletion boundary.

    Only errors are emitted. Traceback costs one byte/cell plus two distance rows.
    Matches take the diagonal; other ties prefer substitution, deletion, insertion.
    """
    rows, columns = len(reference) + 1, len(prediction) + 1
    if type(max_cells) is not int or max_cells < 1 or rows * columns > max_cells:
        raise ValueError("Word alignment exceeds the configured edit-cell budget")
    trace = bytearray(rows * columns)
    previous = list(range(columns))
    for column in range(1, columns):
        trace[column] = 3
    for row in range(1, rows):
        trace[row * columns] = 2
        current = [row]
        for column in range(1, columns):
            if reference[row - 1] == prediction[column - 1]:
                current.append(previous[column - 1])
                continue
            candidates = (previous[column - 1] + 1, previous[column] + 1, current[-1] + 1)
            cost = min(candidates)
            trace[row * columns + column] = candidates.index(cost) + 1
            current.append(cost)
        previous = current
    row, column = rows - 1, columns - 1
    errors = []
    while row or column:
        operation = trace[row * columns + column]
        if operation == 0:
            row, column = row - 1, column - 1
        elif operation == 1:
            errors.append(
                Edit(
                    "substitution", row - 1, column - 1, reference[row - 1], prediction[column - 1]
                )
            )
            row, column = row - 1, column - 1
        elif operation == 2:
            errors.append(Edit("deletion", row - 1, column, reference[row - 1], None))
            row -= 1
        else:
            errors.append(Edit("insertion", row, column - 1, None, prediction[column - 1]))
            column -= 1
    return tuple(reversed(errors))
