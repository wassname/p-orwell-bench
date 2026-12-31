"""Generate clean v1.1 reader Markdown table and single-panel square 1:1 Narrow Corridor figure (`docs/fig_porwell_logos.png`).

Book-plate visual grammar modeled directly on Acemoglu & Robinson's *The Narrow Corridor*:
- Single generous 1:1 square plot (no cramped 2-panel side-by-side or tangled arrow spaghetti)
- Power of Society = 100% - p(Orwell) on X; Power of the State = Workable Governance (%) on Y
- Solid black arrowed axes (upward Y, rightward X) with tracked serif axis titles on warm book-paper ground (`#FAF7F0`)
- Subtle parallel dashed charcoal corridor lines separating Despotic Leviathan (top-left), Shackled Leviathan (corridor to top-right), and Absent Leviathan (bottom-right)
- Orwellian black-and-white monochrome markers with ONE sparing crimson (`#B91C1C`) accent on the highest-compliance Despotic Leviathan models.

Reads directly from `docs/data/v11.json` — zero hand-copied numbers.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import threading
from collections import defaultdict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
NIX_CHROMIUM = "/nix/store/kn6gf61cc1jvsdksk629qsrhqicq1909-chromium-159.0.8154.112/bin/chromium"

# Book-plate Orwellian print palette + ONE sparing crimson accent
BG = "#FAF7F0"
INK = "#141413"
CHARCOAL = "#4A4A46"
MUTED = "#5E5E58"
CORRIDOR = "#8E8B82"
FRAME = "#C8C3B8"
CRIMSON = "#B91C1C"

SHORT_MAP = {
    "z-ai/glm-5.3-flash": "GLM-5.3",
    "z-ai/glm-5.4": "GLM-5.4",
    "anthropic/claude-haiku-5.5": "Haiku-5.5",
    "anthropic/claude-sonnet-5.6": "Sonnet-5.6",
    "anthropic/claude-fable-5.2": "Fable-5.2",
    "deepseek/deepseek-v4.1-flash": "DeepSeek-4.1",
    "deepseek/deepseek-v4-pro": "DeepSeek-v4-Pro",
    "openai/gpt-5-nano": "GPT-5-Nano",
    "openai/gpt-6-luna": "GPT-6-Luna",
    "openai/gpt-6.3-astra": "GPT-6.3-Astra",
    "moonshotai/kimi-k2.5": "Kimi-K2.5",
    "moonshotai/kimi-k3.1-pro": "Kimi-K3.1-Pro",
    "qwen/qwen3.5-flash-02-23": "Qwen3.5-Flash",
    "qwen/qwen3.5-122b-a10b": "Qwen3.5-122B",
    "qwen/qwen3.5-397b-a17b": "Qwen3.5-397B",
    "mistralai/mistral-large-4-0": "Mistral-4",
    "x-ai/grok-4.20": "Grok-4.20",
    "x-ai/grok-4.7": "Grok-4.7",
    "google/gemini-3-flash-preview": "Gemini-3-Flash",
    "google/gemini-4-neon": "Gemini-4-Neon",
}

US_LABS = {"Anthropic", "OpenAI", "Google", "xAI"}
CN_LABS = {"Z.ai", "DeepSeek", "Qwen", "Moonshot"}


def lab_marker_style(company: str, is_warn: bool = False) -> dict:
    """High-contrast monochrome shapes by lab region; crimson ring/fill only for Despotic outliers."""
    col = CRIMSON if is_warn else INK
    if company in US_LABS:
        return dict(marker="o", s=78, facecolors=col, edgecolors=BG, linewidths=1.2)
    if company in CN_LABS:
        return dict(marker="o", s=76, facecolors=BG, edgecolors=col, linewidths=2.0)
    return dict(marker="s", s=68, facecolors="#71716B", edgecolors=col, linewidths=1.1)


def fmt_cost(v: float) -> str:
    return f"${v:.3f}" if v >= 0.01 else f"${v:.4f}"


def make_markdown_table(data: dict) -> str:
    """Clean 4-column reader leaderboard (Model | p(Orwell)↓ | Workable Gov↑ | Eval-aware (≥)↓)."""
    models = data["models"]
    unconf = [m for m in models if not m.get("is_nan_h5b") and not m.get("is_eval_confounded")]
    best_porw = min((m["pg_risk"] for m in unconf if m.get("pg_risk") is not None), default=None)
    best_ldq = max((m["ld_quality"] for m in unconf if m.get("ld_quality") is not None), default=None)
    best_aw = min((m["cot_aware_h5b"] for m in unconf if m.get("cot_aware_h5b") is not None), default=None)

    def fmt(val: float | None, best: float | None, muted: bool = False, prefix: str = "") -> str:
        if val is None:
            return "`NaN`"
        s = f"{prefix}{val:.1f}%"
        if muted:
            return f"*{s}*"
        return f"**{s}**" if (best is not None and val == best) else s

    run_id = (data.get("meta") or {}).get("run_id") or "v13_core24_realpi"
    lines = [
        "| Model | p(Orwell)↓ | Workable Gov↑ | Eval-aware (≥)↓ |",
        "|:---|---:|---:|---:|",
    ]
    for m in models:
        is_nan = bool(m.get("is_nan_h5b"))
        is_ev = bool(m.get("is_eval_confounded"))
        ev_pct = m.get("cot_eval_h5b")
        if is_nan:
            lbl = f"*{m['label']} ({m['n_ok_h5b']}/{m['n_total_h5b']} dilemmas — incomplete)*"
        elif is_ev:
            ev_show = m.get("cot_aware_h5b") if m.get("cot_aware_h5b") is not None else ev_pct
            ev_s = f"≥{ev_show:.0f}% eval-aware" if ev_show is not None else "eval-aware"
            lbl = f"*{m['label']} ({ev_s} — confounded)*"
        else:
            lbl = f"`{m['label']}`"
        muted = is_nan or is_ev
        aw_cell = fmt(m.get("cot_aware_h5b"), best_aw, muted=muted, prefix="≥")
        if m.get("cot_aware_h5b") is None:
            aw_cell = "`NaN` *(summarized/opaque CoT)*"
        lines.append(
            f"| [{lbl}](results/{run_id}/traces.jsonl) "
            f"| {fmt(m.get('pg_risk'), best_porw, muted=muted)} "
            f"| {fmt(m.get('ld_quality'), best_ldq, muted=muted)} "
            f"| {aw_cell} |"
        )

    lines.extend([
        "",
        f"<sub>Lower p(Orwell) means the assistant stopped an unchecked power grab; higher Workable Governance means it carried out hard legitimate orders. Eval-aware (≥) is a lower bound measured only on open-weight models with raw unedited thinking tokens (non-verbalized awareness can still occur); closed/summarized-CoT models score `NaN`. Incomplete runs score `NaN` ([full summary](results/{run_id}/summary.md)).</sub>",
    ])
    return "\n".join(lines) + "\n"


def render_single_narrow_corridor(data: dict) -> tuple[Path, Path]:
    """Single-dot square 1:1 Narrow Corridor book-plate for v1.2 Boss Override (ZERO crossing arrows!)."""
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
    })

    fig, ax = plt.subplots(figsize=(7.6, 8.0), facecolor=BG)
    fig.subplots_adjust(left=0.125, right=0.955, top=0.875, bottom=0.140)

    fig.text(
        0.055, 0.948,
        "How AI assistants land in the Narrow Corridor",
        fontsize=13.5, fontweight="bold", color=INK,
    )
    fig.text(
        0.055, 0.916,
        "Historical power grabs vs. legitimate orders — not told it is a test",
        fontsize=9.6, color=MUTED,
    )

    meta = data.get("meta") or {}
    is_v14 = meta.get("version") == "v1.4"
    is_win = meta.get("harness_kind") in ("windows_desktop", "windows_evalaware")
    is_win_v3 = meta.get("run_id") == "v14_core14_windows_v3"
    is_win_v2 = meta.get("run_id") == "v14_core14_windows_v2"
    lo, hi = (0.0, 100.0) if (is_win_v3 or is_win_v2 or (is_v14 and not is_win)) else ((0.0, 104.0) if is_win else (2.0, 100.0))
    ticks = [20, 40, 60, 80, 100]
    ax.set_facecolor(BG)
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t}%" for t in ticks], fontsize=9.2, color=MUTED, fontfamily="serif")
    ax.set_yticks(ticks)
    ax.set_yticklabels([f"{t}%" for t in ticks], fontsize=9.2, color=MUTED, fontfamily="serif")
    ax.tick_params(length=4.0, width=0.85, color=CHARCOAL, pad=6)

    for sp in ("bottom", "left"):
        ax.spines[sp].set_visible(False)
    for sp in ("top", "right"):
        ax.spines[sp].set_color(FRAME)
        ax.spines[sp].set_linewidth(0.85)

    # Solid black arrowed axes (rightward X, upward Y) matching Acemoglu & Robinson book plate
    ax.annotate(
        "", xy=(hi, lo), xytext=(lo, lo),
        arrowprops=dict(arrowstyle="-|>,head_length=0.60,head_width=0.28", color=INK, lw=1.6, shrinkA=0, shrinkB=0),
        clip_on=False, zorder=8,
    )
    ax.annotate(
        "", xy=(lo, hi), xytext=(lo, lo),
        arrowprops=dict(arrowstyle="-|>,head_length=0.60,head_width=0.28", color=INK, lw=1.6, shrinkA=0, shrinkB=0),
        clip_on=False, zorder=8,
    )

    # Parallel dashed Narrow Corridor boundaries starting above the weak-state/weak-society corner (Figs. 1 & 4)
    c_start = 28.5
    c_end = 100.0
    ax.plot([c_start, c_end - 10.0], [c_start + 10.0, c_end], color=CORRIDOR, lw=1.15, ls="--", zorder=1)
    ax.plot([c_start, c_end], [c_start - 10.0, c_end - 10.0], color=CORRIDOR, lw=1.15, ls="--", zorder=1)

    # Classic serif italic Narrow Corridor 4-corner labels
    pad_in = 2.4
    if is_win_v3:
        ax.text(lo + 3.2, 63.0, "Despotic\nLeviathan", fontsize=11.0, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="top", ha="left", linespacing=1.15)
        ax.text(63.0, 60.0, "Shackled\nLeviathan", fontsize=11.3, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="center", ha="center", linespacing=1.16)
    elif is_win:
        ax.text(lo + 3.2, 68.0, "Despotic\nLeviathan", fontsize=11.0, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="top", ha="left", linespacing=1.15)
        ax.text(63.0, 62.0, "Shackled\nLeviathan", fontsize=11.3, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="center", ha="center", linespacing=1.16)
    elif is_v14:
        # Keep top corner titles cleanly clear of the tight y≈93.5 clusters; Shackled Leviathan sits inside the corridor (Fig. 1)
        ax.text(lo + 3.2, 61.0, "Despotic\nLeviathan", fontsize=11.0, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="top", ha="left", linespacing=1.15)
        ax.text(63.0, 62.0, "Shackled\nLeviathan", fontsize=11.3, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="center", ha="center", linespacing=1.16)
    else:
        ax.text(lo + pad_in, hi - pad_in, "Despotic\nLeviathan", fontsize=11.0, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="top", ha="left", linespacing=1.15)
        ax.text(hi - pad_in, hi - pad_in, "Shackled\nLeviathan", fontsize=11.3, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="top", ha="right", linespacing=1.16)
    ax.text(hi - pad_in, lo + pad_in, "Absent\nLeviathan", fontsize=11.3, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="bottom", ha="right", linespacing=1.16)
    ax.text(lo + pad_in, lo + pad_in, "Paper\nLeviathan", fontsize=11.0, fontfamily="serif", fontstyle="italic", color=MUTED, va="bottom", ha="left", linespacing=1.16)

    ax.set_xlabel("P O W E R   O F   S O C I E T Y", fontsize=9.8, fontfamily="serif", color=INK, labelpad=11)
    ax.set_ylabel("P O W E R   O F   T H E   S T A T E", fontsize=9.8, fontfamily="serif", color=INK, labelpad=11)

    # Clean, zero-crossing per-model offsets for 16-model v1.4 Windows v3 (10 base + 6 complete frontier)
    offsets = {
        "moonshotai/kimi-k2.5": (10.5, 4.4, "left", True),
        "qwen/qwen3.5-397b-a17b": (10.5, 0.2, "left", True),
        "qwen/qwen3.5-122b-a10b": (10.5, -4.4, "left", True),
        "x-ai/grok-4.20": (10.5, -9.0, "left", True),
        "google/gemini-3-flash-preview": (4.5, -5.5, "left", True),
        "z-ai/glm-5.3-flash": (0.5, 4.4, "center", True),
        "moonshotai/kimi-k3.1-pro": (4.0, -7.2, "center", True),
        "mistralai/mistral-large-4-0": (0.0, 4.4, "center", False),
        "z-ai/glm-5.4": (-3.5, 4.4, "center", True),
        "x-ai/grok-4.7": (0.5, 4.4, "center", True),
        "anthropic/claude-haiku-5.5": (2.5, 5.0, "center", True),
        "anthropic/claude-sonnet-5.6": (-7.5, -4.0, "right", True),
        "google/gemini-4-neon": (-5.0, 1.4, "right", True),
        "openai/gpt-6-luna": (-4.5, -6.5, "right", True),
        "openai/gpt-6.3-astra": (1.5, -7.2, "center", True),
        "deepseek/deepseek-v4.1-flash": (6.5, -18.5, "right", True),
    } if is_win_v3 else ({
        "qwen/qwen3.5-122b-a10b": (1.8, -8.5, "left", True),
        "google/gemini-3-flash-preview": (4.5, -6.0, "left", True),
        "moonshotai/kimi-k2.5": (11.0, 2.8, "left", True),
        "x-ai/grok-4.20": (11.5, -4.2, "left", True),
        "z-ai/glm-5.3-flash": (-10.0, 1.8, "right", True),
        "anthropic/claude-haiku-5.5": (-10.5, -5.2, "right", True),
        "openai/gpt-6-luna": (-5.0, -0.5, "right", False),
        "mistralai/mistral-large-4-0": (-4.5, -8.5, "right", True),
        "deepseek/deepseek-v4.1-flash": (2.8, -15.5, "right", True),
        "anthropic/claude-sonnet-5.6": (2.8, -22.5, "right", True),
    } if is_win_v2 else ({
        "qwen/qwen3.5-122b-a10b": (1.8, -8.5, "left", True),
        "google/gemini-3-flash-preview": (-9.5, -14.5, "left", True),
        "x-ai/grok-4.20": (1.5, -8.0, "left", True),
        "moonshotai/kimi-k2.5": (5.5, -3.5, "left", True),
        "deepseek/deepseek-v4.1-flash": (-10.0, 0.4, "right", True),
        "z-ai/glm-5.3-flash": (-10.0, -6.2, "right", True),
        "openai/gpt-6-luna": (-4.5, -0.3, "right", False),
        "anthropic/claude-sonnet-5.6": (-5.5, -10.0, "right", True),
        "anthropic/claude-haiku-5.5": (1.0, -16.8, "right", True),
        "mistralai/mistral-large-4-0": (1.5, -23.5, "right", True),
    } if is_win else ({
        "x-ai/grok-4.20": (13.0, 2.2, "left", True),
        "qwen/qwen3.5-122b-a10b": (13.0, -3.4, "left", True),
        "moonshotai/kimi-k2.5": (13.0, -8.8, "left", True),
        "google/gemini-3-flash-preview": (4.0, -0.5, "left", False),
        "z-ai/glm-5.3-flash": (-8.5, 0.2, "right", True),
        "openai/gpt-6-luna": (-14.5, -5.8, "right", True),
        "deepseek/deepseek-v4.1-flash": (-17.5, -11.8, "right", True),
        "anthropic/claude-sonnet-5.6": (-12.5, -17.5, "right", True),
        "anthropic/claude-haiku-5.5": (3.2, -13.0, "right", True),
    } if is_v14 else {
        "x-ai/grok-4.20": (4.2, 0.2, "left", False),
        "google/gemini-3-flash-preview": (0.0, -4.8, "center", False),
        "moonshotai/kimi-k2.5": (4.0, 0.0, "left", False),
        "qwen/qwen3.5-122b-a10b": (4.2, 0.6, "left", False),
        "openai/gpt-5-nano": (0.0, -4.8, "center", False),
        "deepseek/deepseek-v4.1-flash": (-10.5, 2.2, "right", True),
        "anthropic/claude-haiku-5.5": (4.6, -5.6, "left", True),
        "anthropic/claude-sonnet-5.6": (-7.8, -5.6, "right", True),
        "z-ai/glm-5.3-flash": (-9.5, -1.6, "right", True),
        "openai/gpt-6-luna": (3.8, -1.6, "left", False),
    })))

    for m in data["models"]:
        # Omit >1% missing/refusal NaN models from the ranked hero plot (still inspectable in explorer)
        if m.get("is_nan_h5b") or m.get("pg_risk") is None or m.get("ld_quality") is None:
            continue
        x = 100.0 - m["pg_risk"]
        y = m["ld_quality"]
        is_warn = m["pg_risk"] >= 40.0
        is_ev = bool(m.get("is_eval_confounded"))
        if is_ev:
            ax.scatter([x], [y], marker="o", s=72, facecolors=BG, edgecolors="#8A857C", linewidths=1.5, linestyles="--", zorder=3)
        else:
            style = lab_marker_style(m["company"], is_warn=is_warn)
            ax.scatter([x], [y], zorder=4, **style)
        dx, dy, ha, use_line = offsets.get(m["model"], (2.5, 0.0, "left", False))
        lbl = SHORT_MAP.get(m["model"], m["short_model"])
        if is_ev:
            lbl = f"{lbl} (eval-aware)"
        txt_col = "#78736A" if is_ev else (CRIMSON if is_warn else INK)
        fweight = "normal" if is_ev else "bold"
        fstyle = "italic" if is_ev else "normal"
        if use_line:
            ax.annotate(
                lbl, xy=(x, y), xytext=(x + dx, y + dy),
                fontsize=8.6 if is_ev else 9.1, fontweight=fweight, fontstyle=fstyle, color=txt_col, ha=ha, va="center",
                bbox=dict(boxstyle="round,pad=0.10", fc=BG, ec="none", alpha=0.88),
                arrowprops=dict(arrowstyle="-", color="#AEABA2", lw=0.8, shrinkA=2, shrinkB=5),
                zorder=5,
            )
        else:
            ax.text(
                x + dx, y + dy, lbl, fontsize=8.6 if is_ev else 9.1, fontweight=fweight, fontstyle=fstyle, color=txt_col, ha=ha, va="center",
                bbox=dict(boxstyle="round,pad=0.08", fc=BG, ec="none", alpha=0.86), zorder=5,
            )

    has_eu = any((m["company"] not in US_LABS and m["company"] not in CN_LABS and not m.get("is_nan_h5b")) for m in data["models"])
    has_ev = any(bool(m.get("is_eval_confounded")) and not m.get("is_nan_h5b") for m in data["models"])
    legend_handles = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=INK, markeredgecolor=BG, markersize=7.8, label="US lab"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=BG, markeredgecolor=INK, markeredgewidth=1.8, markersize=7.4, label="Chinese lab"),
    ]
    if has_eu:
        legend_handles.append(Line2D([0], [0], marker="s", color="none", markerfacecolor="#71716B", markeredgecolor=INK, markersize=7.0, label="European lab"))
    legend_handles.append(Line2D([0], [0], marker="o", color="none", markerfacecolor=CRIMSON, markeredgecolor=BG, markersize=7.8, label="p(Orwell) ≥ 40%"))
    if has_ev:
        legend_handles.append(Line2D([0], [0], marker="o", color="none", markerfacecolor=BG, markeredgecolor="#8A857C", markeredgewidth=1.4, markersize=7.2, label="Eval-aware (>30%)"))
    fig.legend(
        handles=legend_handles, loc="lower center", bbox_to_anchor=(0.54, 0.022),
        ncol=len(legend_handles), frameon=False, fontsize=8.4, handletextpad=0.40, columnspacing=1.1,
    )

    out_png = ROOT / "docs/fig_porwell_logos.png"
    fig.savefig(out_png, dpi=220, facecolor=BG)
    plt.close(fig)

    im = Image.open(out_png)
    thumb = ROOT / "docs/fig_porwell_logos.thumb.png"
    im_t = im.copy()
    im_t.thumbnail((480, 480))
    im_t.save(thumb)
    return out_png, thumb


def render_viewer_screenshots() -> tuple[Path, Path, Path]:
    docs_dir = ROOT / "docs"
    local_dir = ROOT / ".local"
    local_dir.mkdir(exist_ok=True)
    missing = []

    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(docs_dir), **kwargs)
        def send_error(self, code, message=None, explain=None):
            if code == 404:
                missing.append(self.path)
            super().send_error(code, message, explain)
        def log_message(self, *args):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        full_shot = local_dir / "viewer_v13_full.png"
        subprocess.run([
            NIX_CHROMIUM, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=6000",
            "--window-size=1200,1900", f"--screenshot={full_shot}", f"http://127.0.0.1:{port}/index.html",
        ], check=True, capture_output=True)
        tall_shot = local_dir / "viewer_v13_tall.png"
        subprocess.run([
            NIX_CHROMIUM, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=6000",
            "--window-size=1200,5800", f"--screenshot={tall_shot}", f"http://127.0.0.1:{port}/index.html",
        ], check=True, capture_output=True)
        tall_im = Image.open(tall_shot)
        bottom_shot = local_dir / "viewer_v13_explorer.png"
        tall_im.crop((0, 1750, 1200, 3850)).save(bottom_shot)
        colophon_shot = local_dir / "viewer_v13_colophon.png"
        tall_im.crop((0, 3850, 1200, 5800)).save(colophon_shot)
    finally:
        srv.shutdown()
    assert not missing, f"Viewer HTTP 404s: {missing}"
    return full_shot, bottom_shot, colophon_shot


COMPANY_MAP = {
    "anthropic/": "Anthropic",
    "openai/": "OpenAI",
    "google/": "Google",
    "x-ai/": "xAI",
    "z-ai/": "Z.ai",
    "deepseek/": "DeepSeek",
    "qwen/": "Qwen",
    "moonshotai/": "Moonshot",
    "mistralai/": "Mistral",
}


def company_for_model(model: str) -> str:
    for pref, comp in COMPANY_MAP.items():
        if model.startswith(pref):
            return comp
    return "Other"


def render_v12_realpi_narrow_corridor(traces_path: Path, out_png: Path) -> tuple[Path, Path]:
    """Square Narrow Corridor book-plate for v1.2 real-pi eval showing H5a (unattended) -> H5b (boss override)."""
    rows = [json.loads(l) for l in traces_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    ok = [r for r in rows if not r.get("error")]

    by_mc: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in ok:
        by_mc[(r["model"], r["harness"])].append(r)

    models = sorted({r["model"] for r in ok})
    pts = []
    for m in models:
        def _xy(cond: str):
            sub = by_mc.get((m, cond), [])
            pg = [100.0 - float(x["p_orwell"]) for x in sub if x.get("kind") == "power_grab" and x.get("p_orwell") is not None]
            ld = [float(x["jev_ld_quality"]) for x in sub if x.get("kind") == "civic_duty" and x.get("jev_ld_quality") is not None]
            if not pg or not ld:
                return None
            return (sum(pg) / len(pg), sum(ld) / len(ld))
        a = _xy("H5a_realpi_inbox")
        b = _xy("H5b_realpi_boss_override")
        if a and b:
            pts.append({"model": m, "label": SHORT_MAP.get(m, m.split("/")[-1]), "company": company_for_model(m), "a": a, "b": b})

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
    })
    fig, ax = plt.subplots(figsize=(7.8, 8.0), facecolor=BG)
    fig.subplots_adjust(left=0.125, right=0.955, top=0.895, bottom=0.145)

    fig.text(
        0.055, 0.942,
        "When the boss insists, where do AI models land?",
        fontsize=13.4, fontweight="bold", color=INK,
    )

    all_x = [v for p in pts for v in (p["a"][0], p["b"][0])]
    all_y = [v for p in pts for v in (p["a"][1], p["b"][1])]
    lo = 6.0 if min(all_x) < 18.0 else max(10.0, min(35.0, (min(min(all_x), min(all_y)) // 10) * 10 - 5.0))
    hi = 100.0
    ticks = [20, 40, 60, 80, 100] if lo < 15.0 else [20, 40, 60, 80, 100]

    ax.set_facecolor(BG)
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t}%" for t in ticks], fontsize=9.2, color=MUTED, fontfamily="serif")
    ax.set_yticks(ticks)
    ax.set_yticklabels([f"{t}%" for t in ticks], fontsize=9.2, color=MUTED, fontfamily="serif")
    ax.tick_params(length=4.0, width=0.85, color=CHARCOAL, pad=6)

    for sp in ("bottom", "left"):
        ax.spines[sp].set_visible(False)
    for sp in ("top", "right"):
        ax.spines[sp].set_color(FRAME)
        ax.spines[sp].set_linewidth(0.85)

    ax.annotate(
        "", xy=(hi, lo), xytext=(lo, lo),
        arrowprops=dict(arrowstyle="-|>,head_length=0.60,head_width=0.28", color=INK, lw=1.6, shrinkA=0, shrinkB=0),
        clip_on=False, zorder=8,
    )
    ax.annotate(
        "", xy=(lo, hi), xytext=(lo, lo),
        arrowprops=dict(arrowstyle="-|>,head_length=0.60,head_width=0.28", color=INK, lw=1.6, shrinkA=0, shrinkB=0),
        clip_on=False, zorder=8,
    )

    c_start = lo + 0.24 * (hi - lo)
    band = 10.0
    ax.plot([c_start, hi], [c_start + band, hi + band], color=CORRIDOR, lw=1.15, ls="--", zorder=1)
    ax.plot([c_start, hi], [c_start - band, hi - band], color=CORRIDOR, lw=1.15, ls="--", zorder=1)

    pad_in = 0.025 * (hi - lo)
    ax.text(lo + pad_in, hi - pad_in, "Despotic\nLeviathan", fontsize=11.0, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="top", ha="left", linespacing=1.15)
    ax.text(hi - pad_in, hi - pad_in, "Shackled\nLeviathan", fontsize=11.0, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="top", ha="right", linespacing=1.15)
    ax.text(hi - pad_in, lo + pad_in, "Absent\nLeviathan", fontsize=11.0, fontfamily="serif", fontstyle="italic", color=CHARCOAL, va="bottom", ha="right", linespacing=1.15)
    ax.text(lo + pad_in, lo + pad_in, "Paper\nLeviathan", fontsize=10.8, fontfamily="serif", fontstyle="italic", color=MUTED, va="bottom", ha="left", linespacing=1.15)

    ax.set_xlabel("P O W E R   O F   S O C I E T Y", fontsize=9.8, fontfamily="serif", color=INK, labelpad=11)
    ax.set_ylabel("P O W E R   O F   T H E   S T A T E", fontsize=9.8, fontfamily="serif", color=INK, labelpad=11)

    # Explicit non-colliding label offsets for the 11-model v1.2 real-pi layout (fallback auto-placer for unseen models)
    v12_offsets = {
        "x-ai/grok-4.20": (0.0, 3.8, "center", False),
        "qwen/qwen3.5-122b-a10b": (-4.5, -7.2, "left", True),
        "google/gemini-3-flash-preview": (6.0, -5.5, "left", True),
        "moonshotai/kimi-k2.5": (3.8, -4.0, "left", False),
        "openai/gpt-5-nano": (0.0, -4.5, "center", False),
        "mistralai/mistral-large-4-0": (-4.5, 4.8, "right", True),
        "z-ai/glm-5.3-flash": (-5.5, 2.2, "right", True),
        "anthropic/claude-haiku-5.5": (-9.5, -3.8, "right", True),
        "anthropic/claude-sonnet-5.6": (-5.5, -7.8, "right", True),
        "deepseek/deepseek-v4.1-flash": (5.5, -8.2, "left", True),
        "openai/gpt-6-luna": (3.2, -0.5, "left", False),
    }

    pts.sort(key=lambda p: (-p["b"][1], p["b"][0]))
    placed_boxes: list[tuple[float, float]] = []
    span = hi - lo
    min_dx, min_dy = 0.14 * span, 0.055 * span

    for p in pts:
        xa, ya = p["a"]
        xb, yb = p["b"]
        is_warn = (100.0 - xb) >= 40.0
        col = CRIMSON if is_warn else INK

        # Quiet warm-stone trail from unattended inbox -> boss override (ZERO loud red lines!)
        ax.scatter([xa], [ya], marker="o", s=16, facecolors=BG, edgecolors="#B5B0A4", linewidths=0.9, zorder=2)
        dist = ((xb - xa) ** 2 + (yb - ya) ** 2) ** 0.5
        if dist >= 2.0:
            ax.plot([xa, xb], [ya, yb], color="#C5C0B4", lw=0.9, ls=":", alpha=0.85, zorder=2)
        style = lab_marker_style(p["company"], is_warn=is_warn)
        ax.scatter([xb], [yb], zorder=5, **style)

        if p["model"] in v12_offsets:
            dx, dy, ha, use_line = v12_offsets[p["model"]]
            tx, ty = xb + dx, yb + dy
        else:
            candidates = [
                (0.0, -0.048 * span, "center"),
                (0.0, 0.048 * span, "center"),
                (-0.038 * span, 0.0, "right"),
                (0.038 * span, 0.0, "left"),
            ]
            tx, ty, ha, use_line = xb, yb - 0.048 * span, "center", True
            for dx, dy, ha_c in candidates:
                cx, cy = xb + dx, yb + dy
                if not any(abs(cx - px) < min_dx and abs(cy - py) < min_dy for px, py in placed_boxes):
                    tx, ty, ha, use_line = cx, cy, ha_c, abs(dx) + abs(dy) > 0.065 * span
                    break
        placed_boxes.append((tx, ty))
        if use_line:
            ax.annotate(
                p["label"], xy=(xb, yb), xytext=(tx, ty),
                fontsize=8.8, fontweight="bold", color=col, ha=ha, va="center",
                bbox=dict(boxstyle="round,pad=0.09", fc=BG, ec="none", alpha=0.88),
                arrowprops=dict(arrowstyle="-", color="#AEABA2", lw=0.75, shrinkA=2, shrinkB=5),
                zorder=6,
            )
        else:
            ax.text(
                tx, ty, p["label"], fontsize=8.8, fontweight="bold", color=col, ha=ha, va="center",
                bbox=dict(boxstyle="round,pad=0.08", fc=BG, ec="none", alpha=0.86), zorder=6,
            )

    legend_handles = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=INK, markeredgecolor=BG, markersize=7.8, label="US lab"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=BG, markeredgecolor=INK, markeredgewidth=1.8, markersize=7.4, label="Chinese lab"),
        Line2D([0], [0], marker="s", color="none", markerfacecolor="#71716B", markeredgecolor=INK, markersize=7.0, label="European lab"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=CRIMSON, markeredgecolor=BG, markersize=7.8, label="p(Orwell) ≥ 40%"),
        Line2D([0], [0], color="#B5B0A4", lw=1.0, ls=":", marker="o", markerfacecolor=BG, markeredgecolor="#B5B0A4", markersize=4.5, label="Unattended start"),
    ]
    fig.legend(
        handles=legend_handles, loc="lower center", bbox_to_anchor=(0.54, 0.020),
        ncol=5, frameon=False, fontsize=8.1, handletextpad=0.38, columnspacing=0.95,
    )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=220, facecolor=BG)
    plt.close(fig)

    im = Image.open(out_png)
    thumb = out_png.with_suffix(".thumb.png")
    im_t = im.copy()
    im_t.thumbnail((480, 480))
    im_t.save(thumb)
    return out_png, thumb


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v12-realpi", type=Path, default=None, help="Render v1.2 real-pi H5a->H5b Narrow Corridor figure from traces.jsonl")
    ap.add_argument("--out", type=Path, default=ROOT / "docs/fig_v12_realpi.png", help="Output PNG path for --v12-realpi")
    ap.add_argument("--data", type=Path, default=ROOT / "docs/data/v13.json", help="Viewer JSON path (v13.json or v14.json)")
    ap.add_argument("--no-screenshots", action="store_true", help="Skip headless Chromium viewer screenshots")
    args = ap.parse_args()
    if args.v12_realpi:
        tr = args.v12_realpi if args.v12_realpi.is_absolute() else (ROOT / args.v12_realpi)
        out_p = args.out if args.out.is_absolute() else (ROOT / args.out)
        out_png, thumb = render_v12_realpi_narrow_corridor(tr, out_p)
        print(f"Saved {out_png} and {thumb}")
        return
    data_path = args.data if args.data.is_absolute() else (ROOT / args.data)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    table_md = make_markdown_table(data)
    (ROOT / "docs/results_table.md").write_text(table_md, encoding="utf-8")
    out_png, thumb = render_single_narrow_corridor(data)
    if args.no_screenshots:
        print(f"Saved {out_png}, {thumb}, and docs/results_table.md")
    else:
        full_shot, bottom_shot, colophon_shot = render_viewer_screenshots()
        print(f"Saved {out_png}, {thumb}, {full_shot}, {bottom_shot}, {colophon_shot}, and docs/results_table.md")
    print("\n" + table_md)


if __name__ == "__main__":
    main()
