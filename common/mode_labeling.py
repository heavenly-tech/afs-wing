"""Assign bending/torsion ordinals from KE dominance; coupled_N otherwise."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, Sequence, TypeVar

LiteralKind = Literal["bending", "torsion"]

import numpy as np

T = TypeVar("T", bound="LabeledMode")

KE_DOMINANT_FRACTION = 0.70


class LabeledMode(Protocol):
    frequency_hz: float
    dominant_type: str
    mode_label: str
    w_interior_nodes: int
    theta_interior_nodes: int
    character: str
    ke_bending_fraction: float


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


@dataclass(frozen=True)
class PairedModeSlot:
    slot: str
    status: Literal["identified", "not_identifiable"]
    mode_label: str | None
    reason: str | None
    coupled_display: str | None = None


def count_interior_sign_changes(arr: np.ndarray, tol: float = 1e-6) -> int:
    tail = arr[1:]
    scale = float(np.max(np.abs(tail)))
    if scale == 0.0:
        return 0
    significant = tail[np.abs(tail) > tol * scale]
    if len(significant) < 2:
        return 0
    signs = np.sign(significant)
    return int(np.sum(signs[:-1] * signs[1:] < 0.0))


def is_ke_bending_dominant(m: LabeledMode) -> bool:
    return float(m.ke_bending_fraction) >= KE_DOMINANT_FRACTION


def is_ke_torsion_dominant(m: LabeledMode) -> bool:
    return float(m.ke_bending_fraction) <= (1.0 - KE_DOMINANT_FRACTION)


def _ordinal_label(kind: str, i: int) -> str:
    return f"{_ORDINALS.get(i, f'{i}th')} {kind}"


def _slot_ordinal(slot: str) -> int:
    return int(slot.split()[0].rstrip("thrdndst"))


def coupled_character_label(ke_bending_fraction: float) -> str:
    """KE band label for slots without a 70%-dominant mode (from computed partition)."""
    pct = int(round(100.0 * float(ke_bending_fraction)))
    dom = "bending" if ke_bending_fraction >= 0.5 else "torsion"
    return f"coupled, {pct}% {dom}"


def dominant_kind_candidates(
    modes: Sequence[LabeledMode],
    kind: LiteralKind,
) -> list[LabeledMode]:
    want_bending = kind == "bending"
    return [
        m
        for m in sorted(modes, key=lambda x: x.frequency_hz)
        if (float(m.ke_bending_fraction) >= 0.5) == want_bending
    ]


def _relabel_strict_ke(modes: Sequence[T]) -> dict[int, str]:
    by_freq = sorted(modes, key=lambda m: m.frequency_hz)
    label_by_id: dict[int, str] = {}
    bend_i = 1
    tor_i = 1
    coupled_i = 1
    for m in by_freq:
        if is_ke_bending_dominant(m):
            label_by_id[id(m)] = _ordinal_label("bending", bend_i)
            bend_i += 1
        elif is_ke_torsion_dominant(m):
            label_by_id[id(m)] = _ordinal_label("torsion", tor_i)
            tor_i += 1
        else:
            label_by_id[id(m)] = f"coupled_{coupled_i}"
            coupled_i += 1
    return label_by_id


def relabel_modes_by_shape(modes: Sequence[T]) -> tuple[T, ...]:
    if not modes:
        return ()

    by_freq = sorted(modes, key=lambda m: m.frequency_hz)
    label_by_id = _relabel_strict_ke(modes)
    for i, m in enumerate(by_freq, start=1):
        label_by_id.setdefault(id(m), f"mode_{i}")

    out: list[T] = []
    for m in modes:
        new_label = label_by_id[id(m)]
        if new_label == m.mode_label:
            out.append(m)
            continue
        if hasattr(m, "__replace__"):  # pragma: no cover
            out.append(m.__replace__(mode_label=new_label))
        else:
            import dataclasses

            out.append(dataclasses.replace(m, mode_label=new_label))
    return tuple(out)


def _comparison_slot_order(
    *,
    bending_count: int,
    torsion_count: int,
) -> tuple[str, ...]:
    return tuple(
        _ordinal_label(kind, n)
        for n in range(1, max(bending_count, torsion_count) + 1)
        for kind in ("torsion", "bending")
        if (kind == "torsion" and n <= torsion_count) or (kind == "bending" and n <= bending_count)
    )


def select_paired_mode_slots(
    modes: Sequence[LabeledMode],
    *,
    bending_count: int = 2,
    torsion_count: int = 2,
) -> tuple[PairedModeSlot, ...]:
    relabeled = relabel_modes_by_shape(modes)
    order_slots = _comparison_slot_order(bending_count=bending_count, torsion_count=torsion_count)

    bend_n = 0
    tor_n = 0
    identified: dict[str, PairedModeSlot] = {}
    for m in sorted(relabeled, key=lambda x: x.frequency_hz):
        if is_ke_bending_dominant(m):
            bend_n += 1
            if bend_n <= bending_count:
                slot = _ordinal_label("bending", bend_n)
                identified[slot] = PairedModeSlot(slot, "identified", m.mode_label, None)
        elif is_ke_torsion_dominant(m):
            tor_n += 1
            if tor_n <= torsion_count:
                slot = _ordinal_label("torsion", tor_n)
                identified[slot] = PairedModeSlot(slot, "identified", m.mode_label, None)

    final: list[PairedModeSlot] = []
    for slot in order_slots:
        if slot in identified:
            final.append(identified[slot])
        else:
            kind: Literal["bending", "torsion"] = "torsion" if "torsion" in slot else "bending"
            ordinal = _slot_ordinal(slot)
            cands = dominant_kind_candidates(relabeled, kind)
            coupled_disp = None
            if len(cands) >= ordinal:
                coupled_disp = coupled_character_label(cands[ordinal - 1].ke_bending_fraction)
            final.append(
                PairedModeSlot(
                    slot,
                    "not_identifiable",
                    None,
                    f"No mode with KE-{kind} fraction ≥ {KE_DOMINANT_FRACTION:.0%} "
                    f"for {slot} (strong coupling in this spectrum)",
                    coupled_disp,
                )
            )
    return tuple(final)


def select_paired_mode_labels(
    modes: Sequence[LabeledMode],
    *,
    bending_count: int = 2,
    torsion_count: int = 2,
) -> list[str]:
    return [
        s.mode_label
        for s in select_paired_mode_slots(modes, bending_count=bending_count, torsion_count=torsion_count)
        if s.status == "identified" and s.mode_label
    ]


MAC_PAIR_MIN = 0.8


def modal_assurance_coefficient(u: np.ndarray, v: np.ndarray) -> float:
    u = np.asarray(u, dtype=float).ravel()
    v = np.asarray(v, dtype=float).ravel()
    nu = float(np.dot(u, u))
    nv = float(np.dot(v, v))
    if nu == 0.0 or nv == 0.0:
        return 0.0
    return float((np.dot(u, v) ** 2) / (nu * nv))


def _normalize(vec: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(vec))
    return vec / n if n > 0.0 else vec


def fe_shape_vector(mode: object, *, kind: str) -> np.ndarray:
    if kind == "bending":
        return _normalize(np.asarray(mode.w, dtype=float))
    return _normalize(np.asarray(mode.theta, dtype=float))


def rr_shape_vector(
    eigenvector: np.ndarray,
    y_grid: np.ndarray,
    span_b: float,
    *,
    kind: str,
) -> np.ndarray:
    v = np.asarray(eigenvector, dtype=float).ravel()
    xi = np.asarray(y_grid, dtype=float) / float(span_b)
    if kind == "bending":
        w = (xi**2) * v[0] + (xi**3) * v[1]
        return _normalize(w)
    theta = xi * v[2] + (xi**2) * v[3]
    return _normalize(theta)


def fe_w_theta_vector(mode: object) -> np.ndarray:
    return _normalize(np.concatenate([fe_shape_vector(mode, kind="bending"), fe_shape_vector(mode, kind="torsion")]))


def rr_w_theta_vector(
    eigenvector: np.ndarray,
    y_grid: np.ndarray,
    span_b: float,
) -> np.ndarray:
    return _normalize(
        np.concatenate(
            [
                rr_shape_vector(eigenvector, y_grid, span_b, kind="bending"),
                rr_shape_vector(eigenvector, y_grid, span_b, kind="torsion"),
            ]
        )
    )


def best_mac_rr_mode(
    fe_mode: object,
    rr_modes: Sequence[object],
    *,
    y_grid: np.ndarray,
    span_b: float,
    label: str | None = None,
) -> tuple[object | None, float]:
    lbl = label or str(getattr(fe_mode, "mode_label", ""))
    kind = "torsion" if "torsion" in lbl else "bending"
    u = fe_shape_vector(fe_mode, kind=kind)
    best: object | None = None
    best_mac = -1.0
    for rm in rr_modes:
        mac = modal_assurance_coefficient(u, rr_shape_vector(rm.eigenvector, y_grid, span_b, kind=kind))
        if mac > best_mac:
            best_mac = mac
            best = rm
    return best, best_mac


def mode_by_label(modes: Sequence[LabeledMode], label: str) -> LabeledMode:
    for m in modes:
        if m.mode_label == label:
            return m
    raise KeyError(f"Mode label {label!r} not found in {[m.mode_label for m in modes]}")