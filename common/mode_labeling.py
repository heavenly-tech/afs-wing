"""Assign bending/torsion ordinals from mode-shape nodal lines (not energy slots)."""

from __future__ import annotations

from typing import Protocol, Sequence, TypeVar

import numpy as np

T = TypeVar("T", bound="LabeledMode")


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


def shape_family(m: LabeledMode) -> str:
    """Bending vs torsion for pairing sort (nodal-line primary DOF)."""
    wn = int(m.w_interior_nodes)
    tn = int(m.theta_interior_nodes)
    if wn < tn:
        return "bending"
    if tn < wn:
        return "torsion"
    if m.character == "bending":
        return "bending"
    if m.character == "torsion":
        return "torsion"
    return "bending" if float(m.ke_bending_fraction) >= 0.5 else "torsion"


def _ordinal_label(kind: str, i: int) -> str:
    return f"{_ORDINALS.get(i, f'{i}th')} {kind}"


def _nodal_pool_kind(m: LabeledMode) -> str:
    """Assign a coupled mode to the bending or torsion pool (nodal lines tied at 0/0 use KE/SE)."""
    wn = int(m.w_interior_nodes)
    tn = int(m.theta_interior_nodes)
    if wn < tn:
        return "bending"
    if tn < wn:
        return "torsion"
    if m.character == "bending":
        return "bending"
    if m.character == "torsion":
        return "torsion"
    return "bending" if float(m.ke_bending_fraction) >= 0.5 else "torsion"


def _bending_candidate(m: LabeledMode) -> bool:
    if m.character == "torsion":
        return False
    if m.character == "bending":
        return True
    return _nodal_pool_kind(m) == "bending"


def _torsion_candidate(m: LabeledMode) -> bool:
    if m.character == "bending":
        return False
    if m.character == "torsion":
        return True
    return _nodal_pool_kind(m) == "torsion"


MAC_PAIR_MIN = 0.8


def relabel_modes_by_shape(modes: Sequence[T]) -> tuple[T, ...]:
    """Canonical labels: lowest-frequency mode per nodal-line count within w / theta pools."""
    if not modes:
        return ()

    by_freq = sorted(modes, key=lambda m: m.frequency_hz)
    label_by_id: dict[int, str] = {}

    for kind, pool_fn, attr in (
        ("bending", _bending_candidate, "w_interior_nodes"),
        ("torsion", _torsion_candidate, "theta_interior_nodes"),
    ):
        pool = [m for m in by_freq if pool_fn(m)]
        counts = sorted({int(getattr(m, attr)) for m in pool})
        to_ord = {c: i + 1 for i, c in enumerate(counts)}
        rep: dict[int, T] = {}
        for m in pool:
            ord_i = to_ord[int(getattr(m, attr))]
            if ord_i not in rep:
                rep[ord_i] = m
        for ord_i, m in rep.items():
            label_by_id[id(m)] = _ordinal_label(kind, ord_i)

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


def modal_assurance_coefficient(u: np.ndarray, v: np.ndarray) -> float:
    """MAC between two real mode-shape vectors (same length)."""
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
    """Normalized FE mode shape on one DOF family ('bending' -> w, 'torsion' -> theta)."""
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
    """Normalized RR mode shape on *y_grid* for w or theta."""
    v = np.asarray(eigenvector, dtype=float).ravel()
    xi = np.asarray(y_grid, dtype=float) / float(span_b)
    if kind == "bending":
        w = (xi**2) * v[0] + (xi**3) * v[1]
        return _normalize(w)
    theta = xi * v[2] + (xi**2) * v[3]
    return _normalize(theta)


def fe_w_theta_vector(mode: object) -> np.ndarray:
    """Stack normalized w(y) and theta(y) for MAC (beam FE mode)."""
    return _normalize(np.concatenate([fe_shape_vector(mode, kind="bending"), fe_shape_vector(mode, kind="torsion")]))


def rr_w_theta_vector(
    eigenvector: np.ndarray,
    y_grid: np.ndarray,
    span_b: float,
) -> np.ndarray:
    """Stack normalized w(y) and theta(y) on *y_grid* for RR 4-DOF shapes."""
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
    """RR mode with highest MAC to a beam-FE mode (DOF family from *label* or mode_label)."""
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


def select_paired_mode_labels(
    modes: Sequence[LabeledMode],
    *,
    bending_count: int = 2,
    torsion_count: int = 2,
) -> list[str]:
    """Pick canonical 1st/2nd bending and torsion labels present in *modes*."""
    relabeled = relabel_modes_by_shape(modes)
    needed_b = [_ordinal_label("bending", i) for i in range(1, bending_count + 1)]
    needed_t = [_ordinal_label("torsion", i) for i in range(1, torsion_count + 1)]
    present = {m.mode_label for m in relabeled}
    order: list[str] = []
    missing: list[str] = []
    for n in range(max(bending_count, torsion_count)):
        if n < torsion_count:
            lbl = needed_t[n]
            if lbl in present:
                order.append(lbl)
            else:
                missing.append(lbl)
        if n < bending_count:
            lbl = needed_b[n]
            if lbl in present:
                order.append(lbl)
            else:
                missing.append(lbl)
    if missing:
        raise ValueError(
            "Paired comparison requires shape-based labels "
            f"{needed_t + needed_b} but missing after relabel: {missing}; "
            f"present={[m.mode_label for m in relabeled]}"
        )
    return order


def mode_by_label(modes: Sequence[LabeledMode], label: str) -> LabeledMode:
    for m in modes:
        if m.mode_label == label:
            return m
    raise KeyError(f"Mode label {label!r} not found in {[m.mode_label for m in modes]}")