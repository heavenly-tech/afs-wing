"""Assign bending/torsion ordinals from KE dominance (strict) or shape (legacy thesis)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, Sequence, TypeVar

import numpy as np

from common import wing_runtime

T = TypeVar("T", bound="LabeledMode")

# Must match beam_fe.py character cut (ke_bending_fraction).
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
    """One cross-method comparison row (canonical 1st/2nd bending or torsion slot)."""

    slot: str
    status: Literal["identified", "not_identifiable"]
    mode_label: str | None
    reason: str | None


def count_interior_sign_changes(arr: np.ndarray, tol: float = 1e-6) -> int:
    """Count sign crossings of a 1-D mode shape away from the clamped root."""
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


def _legacy_bending_candidate(m: LabeledMode) -> bool:
    if m.character == "torsion":
        return False
    if m.character == "bending":
        return True
    wn = int(m.w_interior_nodes)
    tn = int(m.theta_interior_nodes)
    if wn < tn:
        return True
    if tn < wn:
        return False
    return float(m.ke_bending_fraction) >= 0.5


def _legacy_torsion_candidate(m: LabeledMode) -> bool:
    if m.character == "bending":
        return False
    if m.character == "torsion":
        return True
    wn = int(m.w_interior_nodes)
    tn = int(m.theta_interior_nodes)
    if tn < wn:
        return True
    if wn < tn:
        return False
    return float(m.ke_bending_fraction) < 0.5


def _relabel_legacy_shape(modes: Sequence[T]) -> dict[int, str]:
    """Thesis baseline: shape pools with torsion/bending ordinals monotonic in frequency."""
    by_freq = sorted(modes, key=lambda m: m.frequency_hz)
    label_by_id: dict[int, str] = {}

    tor_sorted = [m for m in by_freq if _legacy_torsion_candidate(m)]
    for i, m in enumerate(tor_sorted, start=1):
        label_by_id[id(m)] = _ordinal_label("torsion", i)

    bend_sorted = [m for m in by_freq if _legacy_bending_candidate(m)]
    for i, m in enumerate(bend_sorted, start=1):
        label_by_id[id(m)] = _ordinal_label("bending", i)

    return label_by_id


def _relabel_strict_ke(modes: Sequence[T]) -> dict[int, str]:
    """KE ≥ 70% bend or torsion only; otherwise coupled_N in ascending frequency."""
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
    if not wing_runtime.ke_dominant_mode_labeling():
        label_by_id = _relabel_legacy_shape(modes)
    else:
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


def select_paired_mode_slots(
    modes: Sequence[LabeledMode],
    *,
    bending_count: int = 2,
    torsion_count: int = 2,
) -> tuple[PairedModeSlot, ...]:
    """Resolve comparison slots; never substitute a coupled mode on non-legacy wings."""
    relabeled = relabel_modes_by_shape(modes)
    # Ascending physical frequency pairing on the thesis wing (1T, 1B, 2T, 2B).
    order_slots = tuple(
        _ordinal_label(kind, n)
        for n in range(1, max(bending_count, torsion_count) + 1)
        for kind in ("torsion", "bending")
        if (kind == "torsion" and n <= torsion_count) or (kind == "bending" and n <= bending_count)
    )
    present = {m.mode_label: m for m in relabeled}
    out: list[PairedModeSlot] = []

    if not wing_runtime.ke_dominant_mode_labeling():
        for slot in order_slots:
            if slot in present:
                out.append(PairedModeSlot(slot, "identified", slot, None))
            else:
                out.append(
                    PairedModeSlot(
                        slot,
                        "not_identifiable",
                        None,
                        f"No FE mode carries label {slot!r} after shape relabel",
                    )
                )
        return tuple(out)

    bend_n = 0
    tor_n = 0
    for m in sorted(relabeled, key=lambda x: x.frequency_hz):
        if is_ke_bending_dominant(m):
            bend_n += 1
            if bend_n <= bending_count:
                out.append(PairedModeSlot(_ordinal_label("bending", bend_n), "identified", m.mode_label, None))
        elif is_ke_torsion_dominant(m):
            tor_n += 1
            if tor_n <= torsion_count:
                out.append(PairedModeSlot(_ordinal_label("torsion", tor_n), "identified", m.mode_label, None))

    identified = {s.slot: s for s in out if s.status == "identified"}
    final: list[PairedModeSlot] = []
    for slot in order_slots:
        if slot in identified:
            final.append(identified[slot])
        else:
            kind = "torsion" if "torsion" in slot else "bending"
            final.append(
                PairedModeSlot(
                    slot,
                    "not_identifiable",
                    None,
                    f"No mode with KE-{kind} fraction ≥ {KE_DOMINANT_FRACTION:.0%} "
                    f"for {slot} (strong coupling in this spectrum)",
                )
            )
    return tuple(final)


def select_paired_mode_labels(
    modes: Sequence[LabeledMode],
    *,
    bending_count: int = 2,
    torsion_count: int = 2,
) -> list[str]:
    """Labels for modes used in pairing (legacy thesis only; raises if any slot missing)."""
    slots = select_paired_mode_slots(
        modes, bending_count=bending_count, torsion_count=torsion_count
    )
    missing = [s for s in slots if s.status != "identified"]
    if missing and not wing_runtime.ke_dominant_mode_labeling():
        raise ValueError(
            "Paired comparison requires shape-based labels "
            f"{[s.slot for s in slots]} but missing: {missing}"
        )
    return [s.mode_label for s in slots if s.status == "identified" and s.mode_label]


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