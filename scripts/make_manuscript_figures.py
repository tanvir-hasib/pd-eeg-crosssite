"""
Figures 1-3 of the manuscript "Spectral slowing, not aperiodic change, is the
reproducible resting-EEG signature of Parkinson's disease across three cohorts".

Reads only files the two notebooks already wrote; nothing is recomputed from EEG.

    OUT_ROOT/pd_crosssite/generalisation.csv                       -> Figure 3
    OUT_ROOT/pd_crosssite_followup/paper/table2_meta.csv           -> Figure 1
    OUT_ROOT/pd_crosssite_followup/features_followup.csv           -> Figure 2
    OUT_ROOT/pd_crosssite_followup/paper/table_levodopa_pooled.csv -> Figure 2b
    RAW_ROOT: San Diego *_scans.tsv, New Mexico participants.tsv   -> session order (Figure 2b)

Writes fig1_forest.pdf, fig2_cognition_levodopa.pdf and fig3_generalisation.pdf
(vector, fonts embedded, 180 mm wide = npj double column) into
OUT_ROOT/pd_crosssite_followup/paper/, the folder the LaTeX file expects.

Usage:  python make_manuscript_figures.py            (uses OUT_ROOT and RAW_ROOT below)
        python make_manuscript_figures.py "<results folder>" "<raw data folder>"
Needs:  numpy, pandas, scipy, statsmodels, matplotlib
"""
import re
import sys
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from matplotlib.lines import Line2D
from scipy import stats

# ----------------------------------------------------------------------------- paths
# OUT_ROOT: where the notebook outputs live (the folders pd_crosssite\ and pd_crosssite_followup\)
# RAW_ROOT: where the raw BIDS datasets live (only used for session order in Figure 2b)
# command-line paths are used only when run as a script; inside Jupyter, sys.argv holds kernel arguments
_args = [a for a in sys.argv[1:] if not a.startswith("-") and not a.endswith(".json")]
OUT_ROOT = Path(_args[0]) if len(_args) > 0 else Path(r"D:\path\to\results")
RAW_ROOT = Path(_args[1]) if len(_args) > 1 else Path(r"D:\path\to\raw_datasets")

XSITE = OUT_ROOT / "pd_crosssite"
FOLLOW = OUT_ROOT / "pd_crosssite_followup"
PAPER = FOLLOW / "paper"
PATHS = {"sandiego": RAW_ROOT / "Parkinson's_Dataset_UO_San_Diego",
         "newmexico": RAW_ROOT / "Auditory Oddball - ON OFF"}
SAVE_PNG_PREVIEW = False          # True also writes a 300-dpi PNG next to each PDF, for a quick look

# ----------------------------------------------------------------------------- style
MM = 1 / 25.4
FULL_W = 180 * MM                 # npj double-column width
BASE, SMALL = 8, 7                # two font sizes: labels/titles 8 pt, ticks/legends/notes 7 pt
mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": BASE, "axes.labelsize": BASE, "axes.titlesize": BASE,
    "xtick.labelsize": SMALL, "ytick.labelsize": SMALL, "legend.fontsize": SMALL,
    "axes.titleweight": "normal", "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "xtick.direction": "out", "ytick.direction": "out",
    "lines.linewidth": 0.9, "legend.frameon": False,
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "savefig.dpi": 300,
})

# One colour and one marker per cohort, used in every figure (Okabe-Ito, colour-blind safe)
SITES = {"sandiego": "San Diego", "newmexico": "New Mexico", "iowa": "Iowa"}
SITE_COL = {"sandiego": "#0072B2", "newmexico": "#E69F00", "iowa": "#009E73"}
SITE_MRK = {"sandiego": "o", "newmexico": "s", "iowa": "^"}
GREY, DARK = "#8C8C8C", "#222222"


def panel_letter(ax, letter, dx=-0.10, dy=1.04):
    ax.text(dx, dy, letter, transform=ax.transAxes, fontsize=BASE + 1, fontweight="bold", va="bottom", ha="right")


def save(fig, name):
    PAPER.mkdir(parents=True, exist_ok=True)
    fig.savefig(PAPER / f"{name}.pdf")
    if SAVE_PNG_PREVIEW:
        fig.savefig(PAPER / f"{name}.png", dpi=300)
    plt.close(fig)
    print("saved", PAPER / f"{name}.pdf")


def signed(txt):
    """Typographic minus signs in printed numbers."""
    return txt.replace("-", "\u2212")


def fmt_ci(x):
    """Two decimals, or three when two would round to zero (e.g. -0.004)."""
    return f"{x:+.2f}" if abs(x) >= 0.005 else f"{x:+.3f}"


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


# ============================================================================= Figure 1
LABEL = {"rel_theta_post": "Posterior relative theta",
         "alpha_cog_freq": "Alpha centre frequency",
         "alpha_peak_freq": "Alpha peak frequency",
         "fooof_alpha_cf": "Alpha frequency (FOOOF)",
         "fooof_theta_pw": "Frontal theta peak (FOOOF)",
         "ap_off_front": "Frontal aperiodic offset",
         "ap_exp_front": "Frontal aperiodic exponent",
         "fooof_exp_front": "Frontal exponent (FOOOF)"}
GROUPS = [("Periodic: theta and alpha", ["rel_theta_post", "alpha_cog_freq", "alpha_peak_freq",
                                         "fooof_alpha_cf", "fooof_theta_pw"]),
          ("Aperiodic", ["ap_off_front", "ap_exp_front", "fooof_exp_front"])]


def figure1():
    T = pd.read_csv(PAPER / "table2_meta.csv").set_index("feature")
    # build the row list top to bottom, with a header row before each group
    rows = []
    for title, feats in GROUPS:
        feats = [f for f in feats if f in T.index]
        if feats:
            rows.append(("header", title))
            rows += [("feat", f) for f in feats]
    n = len(rows)
    fig = plt.figure(figsize=(FULL_W * 0.96, 0.20 * n + 0.75))
    ax = fig.add_axes([0.30, 0.16, 0.44, 0.80])

    offs = {"sandiego": 0.18, "newmexico": 0.0, "iowa": -0.18}
    for i, (kind, item) in enumerate(rows):
        y = n - 1 - i
        if kind == "header":
            ax.text(-0.02, y, item, transform=ax.get_yaxis_transform(), ha="right", va="center",
                    fontsize=BASE, fontweight="bold")
            continue
        r = T.loc[item]
        sig = r.q_fdr < 0.05
        for s in SITES:
            gcol = f"g_{s}"
            if gcol in r and np.isfinite(r[gcol]):
                ax.plot(r[gcol], y + offs[s], SITE_MRK[s], ms=3.2, mfc=SITE_COL[s], mec="white",
                        mew=0.3, alpha=0.9, zorder=2)
        ax.plot([r.lo, r.hi], [y, y], color=DARK, lw=1.1, zorder=3, solid_capstyle="butt")
        ax.plot(r.g, y, "D", ms=4.6, mfc=DARK if sig else "white", mec=DARK, mew=0.9, zorder=4)
        ax.text(-0.02, y, LABEL.get(item, item), transform=ax.get_yaxis_transform(), ha="right",
                va="center", fontsize=SMALL)
        # right-hand text columns: pooled estimate, I2, q
        ax.text(1.03, y, signed(f"{r.g:+.2f} [{r.lo:+.2f}, {r.hi:+.2f}]"), transform=ax.get_yaxis_transform(),
                va="center", fontsize=SMALL)
        ax.text(1.55, y, f"{r.I2:.0f}", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=SMALL)
        ax.text(1.76, y, fmt_p(r.q_fdr), transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=SMALL)

    for x, txt, ha in ((1.03, "g [95% CI]", "left"), (1.55, "I² (%)", "right"), (1.76, "q", "right")):
        ax.text(x, n - 0.35, txt, transform=ax.get_yaxis_transform(), va="bottom", ha=ha, fontsize=SMALL,
                fontweight="bold")
    # light band behind the aperiodic group
    ap_rows = [n - 1 - i for i, (k, it) in enumerate(rows) if (k == "feat" and it in GROUPS[1][1]) or it == GROUPS[1][0]]
    if ap_rows:
        ax.axhspan(min(ap_rows) - 0.45, max(ap_rows) + 0.45, color="#F2F2F2", zorder=0, lw=0)

    vals = np.r_[T.lo, T.hi, T.filter(like="g_").values.ravel()]
    vals = vals[np.isfinite(vals)]
    lim = np.ceil(max(1.0, np.abs(vals).max() + 0.1) * 4) / 4
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-1.15, n - 0.3)
    ax.axvline(0, color=GREY, lw=0.6, zorder=1)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Hedges' g, PD on medication vs controls (age-adjusted)")
    # direction cue, placed under the last row so it never touches the data
    ax.text(-lim + 0.05, -0.85, "← lower in PD", ha="left", va="center", fontsize=SMALL, color="#6B6B6B")
    ax.text(lim - 0.05, -0.85, "higher in PD →", ha="right", va="center", fontsize=SMALL, color="#6B6B6B")

    handles = [Line2D([], [], ls="", marker=SITE_MRK[s], mfc=SITE_COL[s], mec="white", mew=0.3, ms=4,
                      label=SITES[s]) for s in SITES]
    handles += [Line2D([], [], ls="-", color=DARK, marker="D", mfc=DARK, mec=DARK, ms=4.5,
                       label="Pooled, q < 0.05"),
                Line2D([], [], ls="-", color=DARK, marker="D", mfc="white", mec=DARK, ms=4.5,
                       label="Pooled, q ≥ 0.05")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.20), ncol=5,
              handletextpad=0.3, columnspacing=1.2)
    save(fig, "fig1_forest")


# ============================================================================= session order
def _tsv(p):
    return pd.read_csv(p, sep="\t", dtype=str) if Path(p).exists() else pd.DataFrame()


def session_order():
    """Which session (on/off) each patient recorded first; same rules as the follow-up notebook."""
    rows = []
    for f in sorted(PATHS["sandiego"].glob("sub-*/ses-*/sub-*_ses-*_scans.tsv")):
        t = _tsv(f)
        if len(t) and "acq_time" in t:
            rows.append(dict(subject=f.parts[-3], session=f.parts[-2].replace("ses-", ""),
                             t=pd.to_datetime(t["acq_time"].iloc[0], errors="coerce")))
    out = []
    if rows:
        w = pd.DataFrame(rows).pivot_table(index="subject", columns="session", values="t", aggfunc="first")
        if {"on", "off"} <= set(w.columns):
            w = w[["on", "off"]].dropna()          # patients only (controls have a single "hc" session)
            out.append(pd.DataFrame(dict(dataset="sandiego", subject=w.index,
                                         first=np.where(w["on"] < w["off"], "on", "off"))))
    parts = _tsv(PATHS["newmexico"] / "participants.tsv")
    if len(parts):
        parts = parts.set_index(parts.columns[0])
        r2 = []
        for sub in parts.index:
            meds = {}
            for c in parts.columns:
                m = re.search(r"(?:sess|ses|session)[_\- ]?0?(\d)", c.lower())
                if "med" in c.lower() and m:
                    meds[int(m.group(1))] = str(parts.loc[sub, c]).strip().lower()
            if meds.get(1) in ("on", "off") and meds.get(2) in ("on", "off"):
                r2.append(dict(dataset="newmexico", subject=sub, first=meds[1]))
        if r2:
            out.append(pd.DataFrame(r2))
    order = pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["dataset", "subject", "first"])
    print("session order found:", order.groupby("dataset").size().to_dict() if len(order) else "none "
          "(lines in Figure 2b will be grey; check RAW_ROOT)")
    return order


# ============================================================================= Figure 2
def figure2():
    ok = pd.read_csv(FOLLOW / "features_followup.csv")
    # alpha absent (strict): peak search hit the 7/13 Hz edge AND FOOOF found no 7-13 Hz peak
    raw = ok["alpha_peak_freq"]
    edge = (raw <= 7.01) | (raw >= 12.99)
    ok["alpha_absent"] = (edge & ~np.isfinite(ok["fooof_alpha_cf"])).astype(int)

    fig, (axA, axB) = plt.subplots(1, 2, figsize=(FULL_W * 0.94, 62 * MM), gridspec_kw=dict(width_ratios=[1, 1.6], wspace=0.35))

    # ---- a: MoCA in Iowa PD by alpha-peak status
    io = ok[(ok.dataset == "iowa") & (ok.group == "PD")].dropna(subset=["moca"])
    groups = [("Present", io[io.alpha_absent == 0].moca.values), ("Absent", io[io.alpha_absent == 1].moca.values)]
    rng = np.random.default_rng(7)
    for x, (name, v) in enumerate(groups):
        if len(v) == 0:
            axA.text(x, np.nanmean(io.moca), "n.d.", ha="center", fontsize=SMALL)
            continue
        axA.boxplot(v, positions=[x], widths=0.5, showfliers=False, patch_artist=True,
                    boxprops=dict(facecolor="none", edgecolor=GREY, lw=0.7),
                    whiskerprops=dict(color=GREY, lw=0.7), capprops=dict(color=GREY, lw=0.7),
                    medianprops=dict(color=DARK, lw=1.4))
        axA.scatter(x + rng.uniform(-0.15, 0.15, len(v)), v, s=7, color=SITE_COL["iowa"],
                    edgecolor="none", alpha=0.55 if x == 0 else 0.9, zorder=3)
    axA.set_xticks([0, 1])
    axA.set_xticklabels([f"{n}\n(n = {len(v)})" for n, v in groups])
    axA.set_xlim(-0.6, 1.6)
    axA.set_ylabel("MoCA score")
    axA.set_xlabel("Posterior alpha peak")
    axA.axhline(26, color=GREY, lw=0.5, ls=":", zorder=0)
    axA.text(1.6, 26.2, "MoCA 26", ha="right", va="bottom", fontsize=SMALL, color="#6B6B6B")
    # adjusted odds ratio, same model as the analysis notebook
    d = io[["alpha_absent", "moca", "age", "updrs"]].dropna()
    if d.alpha_absent.nunique() == 2:
        X = sm.add_constant(d[["moca", "age", "updrs"]].apply(lambda v: (v - v.mean()) / v.std()))
        try:
            fit = sm.Logit(d.alpha_absent, X).fit(disp=0)
            ci = np.exp(fit.conf_int().loc["moca"])
            axA.set_title(f"OR per SD MoCA {np.exp(fit.params['moca']):.2f} [{ci[0]:.2f}, {ci[1]:.2f}], "
                          f"p = {fit.pvalues['moca']:.3f}", fontsize=SMALL, loc="left", pad=4)
        except Exception as ex:          # perfect separation etc. on small data
            print("Figure 2a: logistic model not fitted:", ex)
    axA.margins(y=0.05)
    panel_letter(axA, "a", dx=-0.22)

    # ---- b: alpha frequency (FOOOF) off vs on, coloured by session order
    feat = "fooof_alpha_cf"
    order = session_order()
    first_col = {"off": "#0072B2", "on": "#CC79A7"}
    first_ls = {"off": "-", "on": "--"}
    xt, xl = [], []
    for i, site in enumerate(("sandiego", "newmexico")):
        w = ok[(ok.dataset == site) & (ok.group == "PD")].pivot_table(index="subject", columns="session", values=feat)
        if not {"off", "on"} <= set(w.columns):
            continue
        w = w.dropna()
        o = order[order.dataset == site].set_index("subject")["first"].reindex(w.index)
        x0 = 3 * i
        for s, r in w.iterrows():
            f = o.get(s)
            axB.plot([x0, x0 + 1], [r["off"], r["on"]], color=first_col.get(f, GREY), ls=first_ls.get(f, ":"),
                     lw=0.6, alpha=0.6, marker="o", ms=2.2, mew=0, zorder=2)
        axB.plot([x0, x0 + 1], [w["off"].mean(), w["on"].mean()], color=DARK, lw=1.8, marker="o", ms=4, zorder=4)
        axB.text(x0 + 0.5, 1.0, f"{SITES[site]} (n = {len(w)})", transform=axB.get_xaxis_transform(),
                 ha="center", va="bottom", fontsize=BASE, color=DARK)
        xt += [x0, x0 + 1]
        xl += ["Off", "On"]
    axB.set_xticks(xt)
    axB.set_xticklabels(xl)
    axB.set_xlim(-0.5, 4.5)
    axB.set_ylabel("Alpha frequency, FOOOF (Hz)")
    axB.margins(y=0.06)
    lev = PAPER / "table_levodopa_pooled.csv"
    if lev.exists():
        L = pd.read_csv(lev)
        pl = L[(L.feature == feat) & L.site.str.startswith("POOLED")]
        if len(pl):
            r = pl.iloc[0]
            axB.text(0.5, -0.20, signed(f"Pooled on – off, adjusted for session order: {r.on_minus_off:+.2f} Hz "
                            f"[{fmt_ci(r.ci_lo)}, {fmt_ci(r.ci_hi)}], p = {r.p:.3f}"), transform=axB.transAxes,
                     ha="center", va="top", fontsize=SMALL)
    handles = [Line2D([], [], color=first_col["off"], ls="-", lw=0.9, label="Off session first"),
               Line2D([], [], color=first_col["on"], ls="--", lw=0.9, label="On session first"),
               Line2D([], [], color=DARK, lw=1.8, marker="o", ms=4, label="Cohort mean")]
    axB.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1.0), handlelength=2.2)
    panel_letter(axB, "b", dx=-0.14)
    save(fig, "fig2_cognition_levodopa")


# ============================================================================= Figure 3
def figure3():
    G = pd.read_csv(XSITE / "generalisation.csv")
    G = G[G.harmonisation == "none"]          # site-z results are a sensitivity analysis (text only)
    fsets = [("interpretable", "Interpretable spectral features"), ("black-box PSD", "Full log-power spectrum")]
    fig, axs = plt.subplots(1, 2, figsize=(FULL_W, 58 * MM), sharey=True, gridspec_kw=dict(wspace=0.08))
    order = ["iowa", "newmexico", "sandiego"]
    for ax, (key, title), letter in zip(axs, fsets, "ab"):
        g = G[G.features == key].set_index("test_site")
        for x, s in enumerate(order):
            if s not in g.index:
                ax.text(x, 0.55, "n.d.", ha="center", fontsize=SMALL)
                continue
            r = g.loc[s]
            lo, hi = (float(v) for v in re.findall(r"[-\d.]+", str(r.loso_ci))[:2]) if isinstance(r.loso_ci, str) else (np.nan, np.nan)
            ax.plot([x - 0.12, x + 0.12], [r.auc_within_cv, r.auc_loso], color=GREY, lw=0.6, zorder=1)
            ax.plot(x - 0.12, r.auc_within_cv, "o", ms=5, mfc="white", mec=DARK, mew=0.9, zorder=3)
            ax.errorbar(x + 0.12, r.auc_loso, yerr=[[r.auc_loso - lo], [hi - r.auc_loso]], fmt=SITE_MRK[s],
                        ms=5, mfc=SITE_COL[s], mec=DARK, mew=0.5, ecolor=SITE_COL[s], elinewidth=0.9, capsize=0, zorder=3)
        ax.axhline(0.5, color=GREY, lw=0.6, ls="--", zorder=0)
        ax.set_xticks(range(len(order)))
        labs = []
        for s in order:
            n = f"\n({int(g.loc[s].n_pd)}/{int(g.loc[s].n - g.loc[s].n_pd)})" if s in g.index else ""
            labs.append(SITES[s] + n)
        ax.set_xticklabels(labs)
        ax.set_xlim(-0.5, len(order) - 0.5)
        ax.set_title(title, pad=4)
        panel_letter(ax, letter, dx=-0.04 if letter == "b" else -0.12)
    axs[0].set_ylabel("AUC, PD vs controls")
    axs[0].set_ylim(0.3, 1.0)
    axs[1].tick_params(labelleft=False)
    axs[0].set_xlabel("Test cohort (PD/controls)")
    axs[1].set_xlabel("Test cohort (PD/controls)")
    handles = [Line2D([], [], ls="", marker="o", mfc="white", mec=DARK, ms=5, label="Within cohort (5×5 CV)"),
               Line2D([], [], ls="-", marker="o", mfc=GREY, mec=DARK, color=GREY, ms=5,
                      label="Held-out cohort (95% bootstrap CI)"),
               Line2D([], [], ls="--", color=GREY, lw=0.6, label="Chance")]
    axs[1].legend(handles=handles, loc="lower right")
    save(fig, "fig3_generalisation")


# ============================================================================= Supplementary Fig. S1
def figureS1():
    """Frontal aperiodic exponent by fitting range (from pd_reviewer_checks.ipynb)."""
    src = FOLLOW / "reviewer_checks" / "aperiodic_fit_range.csv"
    if not src.exists():
        print("Fig. S1 skipped: run pd_reviewer_checks.ipynb first (needs", src, ")"); return
    A = pd.read_csv(src).set_index("feature")
    rows = [("ap_exp_front", "3–40 Hz\n(main)"), ("expx_front", "3–40 Hz,\n4–13 Hz removed"),
            ("exp20_front", "20–40 Hz"), ("fooof_exp_front", "FOOOF\n3–40 Hz"), ("fexp20_front", "FOOOF\n20–40 Hz")]
    rows = [(k, l) for k, l in rows if k in A.index]
    fig, ax = plt.subplots(figsize=(FULL_W * 0.62, 62 * MM))
    offs = {"sandiego": -0.22, "newmexico": -0.15, "iowa": -0.08}
    for x, (k, _) in enumerate(rows):
        r = A.loc[k]
        ax.plot([x + 0.12, x + 0.12], [r.mHK_lo, r.mHK_hi], color=GREY, lw=1.0, solid_capstyle="butt", zorder=2)
        ax.plot([x, x], [r.lo, r.hi], color=DARK, lw=1.3, solid_capstyle="butt", zorder=3)
        ax.plot(x, r.g, "D", ms=4.6, mfc=DARK if r.p < 0.05 else "white", mec=DARK, mew=0.9, zorder=4)
        for s_ in SITES:
            v = r.get(f"g_{s_}", np.nan)
            if np.isfinite(v):
                ax.plot(x + offs[s_], v, SITE_MRK[s_], ms=3.2, mfc=SITE_COL[s_], mec="white", mew=0.3, zorder=3)
    ax.axhline(0, color=GREY, lw=0.6, zorder=1)
    ax.set_xticks(range(len(rows))); ax.set_xticklabels([l for _, l in rows])
    ax.set_xlim(-0.5, len(rows) - 0.5)
    ax.set_ylabel("Hedges' g, PD on medication vs controls")
    ax.margins(y=0.08)
    handles = [Line2D([], [], ls="", marker=SITE_MRK[s_], mfc=SITE_COL[s_], mec="white", mew=0.3, ms=4, label=SITES[s_]) for s_ in SITES]
    handles += [Line2D([], [], color=DARK, lw=1.3, marker="D", mfc=DARK, ms=4.5, label="Pooled, DL 95% CI"),
                Line2D([], [], color=GREY, lw=1.0, label="Modified HK 95% CI")]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1.0), handletextpad=0.4)
    save(fig, "figS_aperiodic_fit_range")


def check_paths():
    need = {"generalisation.csv (Fig 3)": XSITE / "generalisation.csv",
            "features_followup.csv (Fig 2)": FOLLOW / "features_followup.csv",
            "table2_meta.csv (Fig 1)": PAPER / "table2_meta.csv",
            "table_levodopa_pooled.csv (Fig 2b)": PAPER / "table_levodopa_pooled.csv",
            "San Diego raw data (Fig 2b order)": PATHS["sandiego"],
            "New Mexico raw data (Fig 2b order)": PATHS["newmexico"]}
    for k, p in need.items():
        print(f"{'OK     ' if p.exists() else 'MISSING'}  {k:36s} {p}")
    missing = [k for k, p in list(need.items())[:3] if not p.exists()]
    if missing:
        sys.exit("Stopping: required input(s) missing: " + ", ".join(missing))


if __name__ == "__main__":
    check_paths()
    figure1()
    figure2()
    figure3()
    figureS1()
