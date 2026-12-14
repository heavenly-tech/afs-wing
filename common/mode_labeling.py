"""Assign bending/torsion ordinals from shape participation (not frequency slot)."""

from __future__ import annotations

from typing import Protocol, Sequence, TypeVar

T = TypeVar("T", bound="LabeledMode")


class LabeledMode(Protocol):
    frequency_hz: float
    dominant_type: str
    mode_label: str
    w_interior_nodes: int
    theta_interior_nodes: int
    character: str


_ORDINALS = {
    1: "1st",
    2: "2nd",
    3: "3rd",
    4: "4th",
    5: "5th",
    6: "6th",
    7: "7th",
    8: "8th",
    9: "9th",
    10: "10th",
}


def relabel_modes_by_shape(modes: Sequence[T]) -> tuple[T, ...]:
    """Reassign mode_label using type + interior node count, then frequency."""
    bending = [m for m in modes if m.dominant_type == "bending"]
    torsion = [m for m in modes if m.dominant_type == "torsion"]
    bending.sort(key=lambda m: (m.w_interior_nodes, m.frequency_hz))
    torsion.sort(key=lambda m: (m.theta_interior_nodes, m.frequency_hz))

    label_by_id = {}
    for i, m in enumerate(bending, start=1):
        ord_str = _ORDINALS.get(i, f"{i}th")
        label_by_id[id(m)] = f"{ord_str} bending"
    for i, m in enumerate(torsion, start=1):
        ord_str = _ORDINALS.get(i, f"{i}th")
        label_by_id[id(m)] = f"{ord_str} torsion"

    out: list[T] = []
    for m in modes:
        new_label = label_by_id.get(id(m), m.mode_label)
        if new_label == m.mode_label:
            out.append(m)
            continue
        if hasattr(m, "__replace__"):  # pragma: no cover - dataclass replace
            out.append(m.__replace__(mode_label=new_label))
        else:
            # frozen dataclass
            import dataclasses

            out.append(dataclasses.replace(m, mode_label=new_label))
    return tuple(out)


def select_paired_mode_labels(
    modes: Sequence[LabeledMode],
    *,
    bending_count: int = 2,
    torsion_count: int = 2,
) -> list[str]:
    """Pick 1st/2nd bending and torsion labels present in *modes*."""
    relabeled = relabel_modes_by_shape(modes)
    torsion = sorted(
        [m for m in relabeled if m.dominant_type == "torsion"],
        key=lambda m: m.frequency_hz,
    )[:torsion_count]
    bending = sorted(
        [m for m in relabeled if m.dominant_type == "bending"],
        key=lambda m: m.frequency_hz,
    )[:bending_count]
    present = {m.mode_label for m in relabeled}
    order: list[str] = []
    for n in range(max(len(torsion), len(bending))):
        if n < len(torsion):
            lbl = torsion[n].mode_label
            if lbl in present:
                order.append(lbl)
        if n < len(bending):
            lbl = bending[n].mode_label
            if lbl in present:
                order.append(lbl)
    return order


def mode_by_label(modes: Sequence[LabeledMode], label: str) -> LabeledMode:
    for m in modes:
        if m.mode_label == label:
            return m
    raise KeyError(f"Mode label {label!r} not found in {[m.mode_label for m in modes]}")