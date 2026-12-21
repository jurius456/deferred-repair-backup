"""Первинний аналіз трас доступності (.avt).

Запуск з кореня репозиторію:
    python analysis/trace_stats.py data/raw/availability-0.3/traces

Результат: таблиця в консолі та два рисунки в analysis/figures/.
Прийняті тимчасові рішення описані в docs/decisions.md:
  - вузли без сесій виключаються;
  - для Skype06 початковий відрізок до SKYPE_START с не враховується;
  - "офлайн" = проміжок між двома сесіями всередині вікна спостереження;
    початок і кінець вікна не вважаються відмовою вузла.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from simulator.avt import load_avt, with_sessions  # noqa: E402

SKYPE_START = 13929.0
HOUR = 3600.0

TRACES = {
    "Microsoft99": ("microsoft.avt", 0.0),
    "Skype06": ("skype.avt", SKYPE_START),
}


def clip(sessions, start):
    """Обрізає сесії початком вікна."""
    out = []
    for s, e in sessions:
        if e <= start:
            continue
        out.append((max(s, start), e))
    return out


def analyse(traces, start):
    end = max(e for t in traces for _, e in t.sessions)
    window = end - start
    fractions, gaps, n_sessions = [], [], []
    for t in traces:
        sess = clip(t.sessions, start)
        if not sess:
            continue
        online = sum(e - s for s, e in sess)
        fractions.append(online / window)
        n_sessions.append(len(sess))
        for (_, e1), (s2, _) in zip(sess, sess[1:]):
            gaps.append(s2 - e1)
    return window, np.array(fractions), np.array(gaps), np.array(n_sessions)


def main(folder):
    folder = Path(folder)
    out_dir = Path(__file__).resolve().parent / "figures"
    out_dir.mkdir(exist_ok=True)
    results = {}
    for name, (fname, start) in TRACES.items():
        nodes = with_sessions(load_avt(folder / fname))
        window, frac, gaps, nses = analyse(nodes, start)
        results[name] = (frac, gaps)
        print(f"\n{name}: вузлів із сесіями {len(frac)}, вікно {window / 86400:.1f} дня")
        print(f"  частка часу онлайн: середня {frac.mean():.3f}, медіана {np.median(frac):.3f}")
        print("  квантилі 10/25/75/90 %:", np.round(np.percentile(frac, [10, 25, 75, 90]), 3))
        print(f"  вузлів майже завжди онлайн (>0.95): {np.mean(frac > 0.95):.1%}")
        print(f"  вузлів онлайн менше 20% часу: {np.mean(frac < 0.20):.1%}")
        print(f"  сесій на вузол: медіана {np.median(nses):.0f}, максимум {nses.max()}")
        if len(gaps):
            g = gaps / HOUR
            print(f"  внутрішніх офлайн-проміжків: {len(g)}")
            print(f"  тривалість, год: медіана {np.median(g):.1f}, середня {g.mean():.1f}, "
                  f"p90 {np.percentile(g, 90):.1f}, p99 {np.percentile(g, 99):.1f}, макс {g.max():.1f}")
            for h in (1, 6, 24, 72):
                print(f"  частка проміжків довших за {h} год: {np.mean(g > h):.1%}")

    ink, grid = "#333333", "#dddddd"
    colors = {"Microsoft99": "#2a6f97", "Skype06": "#c1666b"}

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=False)
    for ax, (name, (frac, _)) in zip(axes, results.items()):
        ax.hist(frac, bins=20, range=(0, 1), color=colors[name], edgecolor="white", linewidth=1.5)
        ax.set_title(name, loc="left", fontsize=11, color=ink)
        ax.set_xlabel("частка часу онлайн", color=ink)
        ax.set_ylabel("кількість вузлів", color=ink)
        ax.grid(axis="y", color=grid, linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "online_fraction.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 4))
    for name, (_, gaps) in results.items():
        g = np.sort(gaps / HOUR)
        ccdf = 1 - np.arange(len(g)) / len(g)
        ax.step(g, ccdf, where="post", color=colors[name], linewidth=2, label=name)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("тривалість офлайн-проміжку, год", color=ink)
    ax.set_ylabel("частка проміжків довших за x", color=ink)
    ax.grid(color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "offline_durations.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/raw/availability-0.3/traces")
