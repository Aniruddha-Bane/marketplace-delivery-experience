"""Shared chart style: brand-aligned, colour-blind-checked palette and clean axes.

Palette validated with the dataviz validator (light mode, white surface):
teal #0D9488 + orange #EA580C pass lightness, chroma, CVD separation and 3:1 contrast.
(Brand teal #0F766E reads too grey in charts; it is kept for text/website use.)
"""
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

TEAL = "#0D9488"
ORANGE = "#EA580C"
GREY = "#94A3B8"          # context / de-emphasised series
INK = "#17212B"           # text
INK_2 = "#64748B"         # secondary text, axes

# Sequential ramp (one hue, light -> dark) for heatmaps
TEAL_RAMP = LinearSegmentedColormap.from_list("teal_ramp", ["#F0FDFA", "#5EEAD4", "#0D9488", "#134E4A"])


def apply():
    plt.rcParams.update({
        "figure.figsize": (10, 5),
        "figure.dpi": 110,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
        "font.family": "sans-serif",
        "font.size": 10,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlepad": 26,          # leaves room for the subtitle line
        "axes.axisbelow": True,       # gridlines behind bars
        "axes.labelcolor": INK_2,
        "axes.edgecolor": "#CBD5E1",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": "#E2E8F0",
        "grid.linewidth": 0.8,
        "xtick.color": INK_2,
        "ytick.color": INK_2,
        "text.color": INK,
        "legend.frameon": False,
        "lines.linewidth": 2,
    })


def gbp(x, _pos=None):
    """Axis formatter: 1_250_000 -> £1.25M, 45_000 -> £45k."""
    if abs(x) >= 1e6:
        return f"£{x/1e6:.2f}M"
    if abs(x) >= 1e3:
        return f"£{x/1e3:.0f}k"
    return f"£{x:.0f}"


def subtitle(ax, text):
    """Grey one-line takeaway under the title."""
    ax.text(0, 1.02, text, transform=ax.transAxes, color=INK_2, fontsize=10, va="bottom")
