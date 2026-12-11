#################################################################
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""Deterministic well-order heuristic shared by the two CD7 workflows."""

from collections.abc import Sequence

from zen_api_utils.sample_carrier import WellPlate


def optimize_well_order(plate: WellPlate, wells: Sequence[str]) -> list[str]:
    """
    Reduce stage travel with a deterministic nearest-neighbor heuristic.

    The first configured well is kept as the starting point. From there, the
    function repeatedly chooses the unvisited well with the smallest squared
    row/column distance from the current well::

        distance_squared = (next_row - row) ** 2 + (next_col - col) ** 2

    Squared distance gives the same ordering as Euclidean distance while
    avoiding an unnecessary square-root calculation. If two wells are equally
    distant, their original positions in *wells* break the tie. The result is
    therefore stable and reproducible.

    This greedy method reduces unnecessary travel for scattered worklists, but
    it does not guarantee the globally shortest possible route. It also treats
    row and column spacing as equal; use physical stage coordinates instead if
    the plate geometry requires a more accurate distance model.

    Args:
        plate: Plate used to validate labels and convert them to zero-based
            ``(row, column)`` coordinates.
        wells: Well labels in user-configured order. Duplicate labels are
            retained and treated as separate work items.

    Returns:
        A new list containing every input well exactly once per occurrence.
        The input sequence is not modified.

    Raises:
        ValueError: If any label is invalid or outside the plate layout.

    Complexity:
        Time is :math:`O(n^2)` and additional space is :math:`O(n)`, which is
        appropriate for typical microplate worklists.
    """
    if len(wells) < 2:
        # Always return a new list so callers can safely modify the result even
        # when the input is already a list.
        return list(wells)

    # Store the original index for deterministic tie-breaking. Expanding the
    # coordinate tuple produces records shaped as:
    # (original_index, well_id, row, column).
    indexed_wells = [
        (original_index, well_id, *plate.well_to_index(well_id))
        for original_index, well_id in enumerate(wells)
    ]

    # The user controls the initial stage destination; optimization begins only
    # after that first well has been selected.
    ordered = [indexed_wells.pop(0)]

    while indexed_wells:
        _, _, current_row, current_col = ordered[-1]

        # min() compares tuple elements from left to right: distance first,
        # then original input index when distances are equal.
        next_index = min(
            range(len(indexed_wells)),
            key=lambda index: (
                (indexed_wells[index][2] - current_row) ** 2
                + (indexed_wells[index][3] - current_col) ** 2,
                indexed_wells[index][0],
            ),
        )
        ordered.append(indexed_wells.pop(next_index))

    # Strip the bookkeeping fields before returning the optimized worklist.
    return [well_id for _, well_id, _, _ in ordered]
