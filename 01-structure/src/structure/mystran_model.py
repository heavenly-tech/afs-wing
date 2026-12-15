"""MYSTRAN SOL 103 bulk-data deck writer, runner, and F06 parser.

Generates a Nastran/MYSTRAN SOL 103 normal-modes deck using pyNastran's BDF
writer that matches the 1-D beam idealisation:
- GRID points along the global Y axis (span y in [0, b]).
- CBAR elements with PBAR properties chosen so E*I1 = EI and G*J = GJ per
  section (zero shear flexibility -> Euler-Bernoulli bending + St-Venant torsion).
- Lumped CONM2 point masses per element half with chordwise offset X1 = c/2 - xf
  and torsional inertia about CG I22 = (1/12) * m_half * c^2, so MYSTRAN's
  parallel-axis transformation reproduces m, S, and I_theta identically.
- Actuator CONM2 at y = 0.75 m with offset X1 = xA - xf_m.
- SPC1 constraining 123456 at the root and 126 (T1, T2, R3) at all other nodes
  so active DOFs are strictly T3 (w), R1 (dw/dy), and R2 (-theta).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
from typing import Sequence

import numpy as np
from pyNastran.bdf.bdf import BDF
from pyNastran.bdf.case_control_deck import CaseControlDeck

from common import wing_runtime
from common.mode_labeling import count_interior_sign_changes, relabel_modes_by_shape
from common.thesis_data import WingSection
from .beam_fe import assemble_beam_fe, validate_beam_mesh_nodes, _resolve_fe_kwargs


@dataclass(frozen=True)
class MystranMode:
    """Single parsed MYSTRAN SOL 103 eigenmode."""

    mode_index: int
    frequency_hz: float
    omega_rad_s: float
    eigenvalue: float
    w: np.ndarray
    dw_dy: np.ndarray
    theta: np.ndarray
    se_bending_fraction: float
    ke_bending_fraction: float
    dominant_type: str
    character: str
    mode_label: str


@dataclass(frozen=True)
class MystranResult:
    """Result from attempting to run MYSTRAN SOL 103."""

    available: bool
    status: str                  # "ok", "not_run", or "failed"
    reason: str
    deck_path: str
    f06_path: str | None
    n_elements: int
    y_nodes: np.ndarray
    modes: tuple[MystranMode, ...]
    root_max_disp: float | None

    @property
    def frequencies_hz(self) -> np.ndarray:
        return np.array([m.frequency_hz for m in self.modes], dtype=float)

    def mode_by_label(self, label: str) -> MystranMode:
        for mode in self.modes:
            if mode.mode_label == label:
                return mode
        raise KeyError(f"Mode label {label!r} not found in {[m.mode_label for m in self.modes]}")


def _section_index_for_midpoint(y_mid: float, sections: Sequence[WingSection]) -> int:
    for idx, sec in enumerate(sections):
        if sec.y_start - 1e-12 <= y_mid <= sec.y_end + 1e-12:
            return idx
    raise ValueError(f"Element midpoint y={y_mid} does not lie in any section")


def write_mystran_deck(
    deck_path: str | Path,
    n_elements: int = 96,
    n_modes: int = 10,
    sections: Sequence[WingSection] | None = None,
    span_b: float | None = None,
    chord_c: float | None = None,
    actuator_mass: float | None = None,
    actuator_x: float | None = None,
    actuator_y: float | None = None,
) -> tuple[Path, np.ndarray]:
    """Write a MYSTRAN SOL 103 BDF deck using pyNastran and return (path, y_nodes)."""
    if wing_runtime.boundary_type() != "clamped":
        raise NotImplementedError(
            "MYSTRAN deck generation supports clamped roots only; root_springs are not yet implemented"
        )
    sections, span_b, chord_c, actuator_mass, actuator_x, actuator_y = _resolve_fe_kwargs(
        sections=sections,
        span_b=span_b,
        chord_c=chord_c,
        actuator_mass=actuator_mass,
        actuator_x=actuator_x,
        actuator_y=actuator_y,
    )

    deck_path = Path(deck_path)
    deck_path.parent.mkdir(parents=True, exist_ok=True)

    y_nodes = validate_beam_mesh_nodes(
        n_elements,
        sections=sections,
        span_b=span_b,
    )
    node_a_idx = int(np.argmin(np.abs(y_nodes - actuator_y)))
    if actuator_mass > 0.0 and abs(y_nodes[node_a_idx] - actuator_y) > 1e-12:
        raise ValueError(f"Actuator y={actuator_y} is not a GRID node on this mesh")

    model = BDF(debug=False)
    model.sol = 103
    model.executive_control_lines = ["SOL 103", "CEND"]
    model.case_control_deck = CaseControlDeck(
        [
            "TITLE = CANTILEVER WING MODAL ANALYSIS (STAGE 01)",
            "ECHO = NONE",
            "SPC = 1",
            "METHOD = 10",
            "DISP = ALL",
        ]
    )

    model.add_param("POST", [-1])
    model.add_eigrl(10, nd=n_modes)

    # GRID points along global Y axis (spanwise)
    for i, y in enumerate(y_nodes, start=1):
        model.add_grid(i, [0.0, float(y), 0.0])

    # MAT1 and PBAR per section: choose reference E_ref = G_ref = 1e7 so
    # I1 = EI / E_ref and J = GJ / G_ref, with zero shear factor (Euler-Bernoulli).
    e_ref = 1.0e7
    g_ref = 1.0e7
    for s_idx, sec in enumerate(sections, start=1):
        model.add_mat1(s_idx, e_ref, g_ref, None, rho=0.0)
        model.add_pbar(
            pid=s_idx,
            mid=s_idx,
            A=1.0,
            i1=sec.ei / e_ref,
            i2=1.0,
            j=sec.gj / g_ref,
        )

    # CBAR elements with orientation vector +Z -> plane 1 is global Y-Z (T3 bending)
    for e in range(n_elements):
        ym = 0.5 * float(y_nodes[e] + y_nodes[e + 1])
        pid = _section_index_for_midpoint(ym, sections) + 1
        model.add_cbar(e + 1, pid, [e + 1, e + 2], [0.0, 0.0, 1.0], None)

    # Lumped CONM2 cards per element half
    eid = 1000
    for e in range(n_elements):
        L = float(y_nodes[e + 1] - y_nodes[e])
        ym = 0.5 * float(y_nodes[e] + y_nodes[e + 1])
        sec = sections[_section_index_for_midpoint(ym, sections)]
        m_half = 0.5 * sec.rho_a * chord_c * L
        x_off = 0.5 * chord_c - sec.xf  # positive aft (+X)
        i22_cg = (1.0 / 12.0) * m_half * (chord_c**2)
        for nid in (e + 1, e + 2):
            eid += 1
            model.add_conm2(
                eid,
                nid,
                m_half,
                cid=0,
                X=[x_off, 0.0, 0.0],
                I=[0.0, 0.0, i22_cg, 0.0, 0.0, 0.0],
            )

    # Actuator lumped CONM2 at middle section (y = 0.75 m)
    if actuator_mass > 0.0:
        sec_a = sections[_section_index_for_midpoint(actuator_y, sections)]
        d_a = actuator_x - sec_a.xf
        eid += 1
        model.add_conm2(
            eid,
            node_a_idx + 1,
            actuator_mass,
            cid=0,
            X=[d_a, 0.0, 0.0],
            I=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        )

    for pm in wing_runtime.point_masses_or_default():
        nid = int(np.argmin(np.abs(y_nodes - pm.y_m)))
        if abs(y_nodes[nid] - pm.y_m) > 1e-12:
            raise ValueError(f"Point mass {pm.label!r} y={pm.y_m} is not a GRID node on this mesh")
        sec_p = sections[_section_index_for_midpoint(pm.y_m, sections)]
        d_p = pm.x_m - sec_p.xf
        eid += 1
        model.add_conm2(
            eid,
            nid + 1,
            pm.mass_kg,
            cid=0,
            X=[d_p, 0.0, 0.0],
            I=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        )

    # Root clamped in all 6 DOFs; remaining nodes constrained to 1-D bending-torsion
    # plane (constrain T1=1, T2=2, R3=6 -> free DOFs are T3=w, R1=dw/dy, R2=-theta).
    model.add_spc1(1, "123456", [1])
    model.add_spc1(1, "126", list(range(2, len(y_nodes) + 1)))

    model.write_bdf(str(deck_path), size=16, enddata=True)
    return deck_path, y_nodes


def parse_mystran_f06(f06_path: str | Path, n_nodes: int) -> tuple[list[dict], dict[int, np.ndarray]]:
    """Parse real eigenvalues and global eigenvectors from a MYSTRAN .F06 file."""
    text = Path(f06_path).read_text(encoding="utf-8", errors="replace")

    if "*ERROR" in text or "FATAL" in text:
        err_lines = [ln.strip() for ln in text.splitlines() if "*ERROR" in ln or "FATAL" in ln]
        raise RuntimeError(f"MYSTRAN reported errors in {f06_path}: {err_lines[:5]}")

    # Parse R E A L   E I G E N V A L U E S table
    eig_match = re.search(
        r"R E A L\s+E I G E N V A L U E S(.*?)(?=\n\s*>>|\Z)",
        text,
        flags=re.DOTALL,
    )
    if not eig_match:
        raise RuntimeError(f"Could not find REAL EIGENVALUES table in {f06_path}")

    eigenvalues: list[dict] = []
    row_re = re.compile(
        r"^\s*(\d+)\s+(\d+)\s+"
        r"([+-]?\d+\.\d+E[+-]?\d+)\s+"
        r"([+-]?\d+\.\d+E[+-]?\d+)\s+"
        r"([+-]?\d+\.\d+E[+-]?\d+)\s+"
        r"([+-]?\d+\.\d+E[+-]?\d+)\s+"
        r"([+-]?\d+\.\d+E[+-]?\d+)"
    )
    for line in eig_match.group(1).splitlines():
        m = row_re.match(line)
        if m:
            eigenvalues.append(
                {
                    "mode_index": int(m.group(1)),
                    "eigenvalue": float(m.group(3)),
                    "omega_rad_s": float(m.group(4)),
                    "frequency_hz": float(m.group(5)),
                }
            )

    if not eigenvalues:
        raise RuntimeError(f"No eigenvalue rows parsed from {f06_path}")

    # Parse E I G E N V E C T O R blocks
    eigenvectors: dict[int, np.ndarray] = {}
    vec_blocks = re.finditer(
        r"OUTPUT FOR EIGENVECTOR\s+(\d+).*?E I G E N V E C T O R(.*?)(?=\s+MAX\*|\Z)",
        text,
        flags=re.DOTALL,
    )
    num_pat = r"[+-]?(?:\d+\.\d+(?:E[+-]?\d+)?|0\.0)"
    grid_re = re.compile(
        rf"^\s*(\d+)\s+\d+\s+({num_pat})\s+({num_pat})\s+({num_pat})\s+"
        rf"({num_pat})\s+({num_pat})\s+({num_pat})"
    )
    for blk in vec_blocks:
        mode_num = int(blk.group(1))
        arr = np.zeros((n_nodes, 6), dtype=float)
        parsed_rows = 0
        for line in blk.group(2).splitlines():
            gm = grid_re.match(line)
            if gm:
                gid = int(gm.group(1))
                if 1 <= gid <= n_nodes:
                    arr[gid - 1, :] = [float(gm.group(j)) for j in range(2, 8)]
                    parsed_rows += 1
        if parsed_rows == n_nodes:
            eigenvectors[mode_num] = arr

    return eigenvalues, eigenvectors


def run_mystran_modal(
    work_dir: str | Path,
    n_elements: int = 96,
    n_modes: int = 10,
    sections: Sequence[WingSection] | None = None,
    span_b: float | None = None,
    chord_c: float | None = None,
    actuator_mass: float | None = None,
    actuator_x: float | None = None,
    actuator_y: float | None = None,
    mystran_bin: str | None = None,
    timeout_s: int = 60,
) -> MystranResult:
    """Write MYSTRAN deck, run MYSTRAN if available, and parse/classify modes."""
    work_dir = Path(work_dir)
    deck_path, y_nodes = write_mystran_deck(
        deck_path=work_dir / "wing_sol103.dat",
        n_elements=n_elements,
        n_modes=n_modes,
        sections=sections,
        span_b=span_b,
        chord_c=chord_c,
        actuator_mass=actuator_mass,
        actuator_x=actuator_x,
        actuator_y=actuator_y,
    )

    binary = mystran_bin or shutil.which("mystran")
    if not binary:
        return MystranResult(
            available=False,
            status="not_run",
            reason="mystran binary not found on PATH",
            deck_path=str(deck_path),
            f06_path=None,
            n_elements=n_elements,
            y_nodes=y_nodes,
            modes=(),
            root_max_disp=None,
        )

    try:
        proc = subprocess.run(
            [binary, deck_path.name],
            cwd=str(work_dir),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return MystranResult(
            available=True,
            status="failed",
            reason=f"MYSTRAN invocation failed: {exc}",
            deck_path=str(deck_path),
            f06_path=None,
            n_elements=n_elements,
            y_nodes=y_nodes,
            modes=(),
            root_max_disp=None,
        )

    f06_path = work_dir / f"{deck_path.stem}.F06"
    if proc.returncode != 0 or not f06_path.exists():
        return MystranResult(
            available=True,
            status="failed",
            reason=f"MYSTRAN exited with code {proc.returncode}; F06 present={f06_path.exists()}",
            deck_path=str(deck_path),
            f06_path=str(f06_path) if f06_path.exists() else None,
            n_elements=n_elements,
            y_nodes=y_nodes,
            modes=(),
            root_max_disp=None,
        )

    try:
        eigs, vecs = parse_mystran_f06(f06_path, n_nodes=len(y_nodes))
    except RuntimeError as exc:
        return MystranResult(
            available=True,
            status="failed",
            reason=str(exc),
            deck_path=str(deck_path),
            f06_path=str(f06_path),
            n_elements=n_elements,
            y_nodes=y_nodes,
            modes=(),
            root_max_disp=None,
        )

    # Assemble matching lumped beam matrices solely to compute exact bending/torsion
    # energy fractions from the MYSTRAN eigenvectors.
    assembled = assemble_beam_fe(
        n_elements=n_elements,
        sections=sections,
        span_b=span_b,
        chord_c=chord_c,
        actuator_mass=actuator_mass,
        actuator_x=actuator_x,
        actuator_y=actuator_y,
        mass_formulation="lumped",
    )
    K_b, K_t = assembled["K_b"], assembled["K_t"]
    M_b, M_t = assembled["M_b"], assembled["M_t"]

    ordinals = {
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
    counts = {"bending": 0, "torsion": 0}
    modes: list[MystranMode] = []
    root_max = 0.0

    for row in eigs:
        idx = row["mode_index"]
        raw = vecs.get(idx)
        if raw is None:
            raise RuntimeError(f"Missing eigenvector for MYSTRAN mode {idx}")

        root_max = max(root_max, float(np.max(np.abs(raw[0, :]))))

        # Coordinate mapping: T3 -> w, R1 -> dw/dy, -R2 -> theta
        w = raw[:, 2].copy()
        dw_dy = raw[:, 3].copy()
        theta = -raw[:, 4].copy()

        v_beam = np.empty(3 * len(y_nodes), dtype=float)
        v_beam[0::3] = w
        v_beam[1::3] = dw_dy
        v_beam[2::3] = theta

        u_b = float(v_beam @ K_b @ v_beam)
        u_t = float(v_beam @ K_t @ v_beam)
        se_frac = u_b / (u_b + u_t)

        t_bb = float(v_beam @ M_b @ v_beam)
        t_tt = float(v_beam @ M_t @ v_beam)
        ke_frac = t_bb / (t_bb + t_tt)

        dom_field = w if se_frac >= 0.5 else theta
        if dom_field[-1] < 0.0 or (dom_field[-1] == 0.0 and dom_field[np.argmax(np.abs(dom_field))] < 0.0):
            w, dw_dy, theta = -w, -dw_dy, -theta

        dominant = "bending" if ke_frac >= 0.5 else "torsion"
        if ke_frac >= 0.70:
            character = "bending"
        elif ke_frac <= 0.30:
            character = "torsion"
        else:
            character = "coupled"

        counts[dominant] += 1
        ord_str = ordinals.get(counts[dominant], f"{counts[dominant]}th")
        label = f"{ord_str} {dominant}"

        modes.append(
            MystranMode(
                mode_index=idx,
                frequency_hz=row["frequency_hz"],
                omega_rad_s=row["omega_rad_s"],
                eigenvalue=row["eigenvalue"],
                w=w,
                dw_dy=dw_dy,
                theta=theta,
                se_bending_fraction=se_frac,
                ke_bending_fraction=ke_frac,
                dominant_type=dominant,
                character=character,
                mode_label=label,
            )
        )

    modes = relabel_modes_by_shape(tuple(modes))

    return MystranResult(
        available=True,
        status="ok",
        reason="",
        deck_path=str(deck_path),
        f06_path=str(f06_path),
        n_elements=n_elements,
        y_nodes=y_nodes,
        modes=tuple(modes),
        root_max_disp=root_max,
    )
