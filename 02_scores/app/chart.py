from pathlib import Path
from tempfile import NamedTemporaryFile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from .schemas import Summary


def draw(summary: Summary) -> Figure:
    if summary.average is None:
        raise ValueError("Empty class")
    ids = [item.student_id for item in summary.items]
    scores = [item.score for item in summary.items]
    rotate = len(ids) > 8 or max(map(len, ids)) > 10
    fig, ax = plt.subplots(figsize=(max(8, 0.6 * len(ids)), 7 if rotate else 5))
    try:
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#e1e7eb")
        ax.spines[["top", "right", "left"]].set_visible(False)
        bars = ax.bar(range(len(ids)), scores, width=0.55, color="#107a79")
        ax.set_xticks(range(len(ids)), ids, rotation=90 if rotate else 0, parse_math=False)
        for bar, value in zip(bars, scores):
            high = value >= 92
            ax.text(bar.get_x() + bar.get_width() / 2, value - 6 if high else value + 2,
                    f"{value:g}", ha="center", color="white" if high else "#17344c")
        ax.axhline(summary.average, color="#c14624", linestyle="--", linewidth=2,
                   label=f"Mean {summary.average:.2f}")
        ax.set(ylim=(0, 100), xlabel="Student ID", ylabel="Score out of 100")
        ax.set_title("Assessment scores", loc="left", pad=20, weight="bold", fontsize=16)
        ax.legend(loc="lower right", bbox_to_anchor=(1, 1.015), frameon=False)
        fig.tight_layout()
        return fig
    except Exception:
        plt.close(fig)
        raise


def save(summary: Summary, output: Path) -> None:
    fig = draw(summary)
    temp = None
    try:
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=output.parent, suffix=".png", delete=False) as handle:
            temp = Path(handle.name)
            fig.savefig(handle, format="png", dpi=160)
        temp.replace(output)
    finally:
        plt.close(fig)
        if temp is not None:
            temp.unlink(missing_ok=True)
