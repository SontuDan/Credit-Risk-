"""Figurile Capitolului I: procesul de creditare si arhitectura conceptuala."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = sys.argv[1]
plt.rcParams["font.family"] = "Times New Roman"


def box(ax, x, y, w, h, text, fc="#ffffff", ec="#1f1f1f", fs=10.5, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x1, y1, x2, y2, style="-|>", ls="-"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, lw=1.1, color="#1f1f1f", linestyle=ls))


# Figura 1.1 - procesul de creditare
fig, ax = plt.subplots(figsize=(8.2, 4.6), dpi=200)
ax.set_xlim(0, 10); ax.set_ylim(1.2, 5.4); ax.axis("off")
steps = [
    (0.1, "Depunerea\ncererii"),
    (2.05, "Colectarea\ninformației\n(BIC, venit, gaj)"),
    (4.0, "Reguli de\neligibilitate\n(DSTI, LTV, KO)"),
    (5.95, "Estimarea PD\nși a scorului"),
    (7.9, "Decizia:\naprobare / condiții /\nexaminare / refuz"),
]
for x, t in steps:
    box(ax, x, 3.9, 1.85, 1.35, t, fc="#eef3ef")
for i in range(len(steps) - 1):
    arrow(ax, steps[i][0] + 1.85, 4.57, steps[i + 1][0], 4.57)
low = [
    (7.9, "Acordarea și\nrambursarea"),
    (5.95, "Monitorizarea:\nDPD, PAR30/90,\nstadii IFRS 9"),
    (4.0, "Recuperare,\nrestructurare,\ntrecere la pierderi"),
]
for x, t in low:
    box(ax, x, 1.45, 1.85, 1.35, t)
arrow(ax, 8.82, 3.9, 8.82, 2.8)
arrow(ax, 7.9, 2.12, 7.8, 2.12)
arrow(ax, 5.95, 2.12, 5.85, 2.12)
box(ax, 0.1, 1.45, 3.6, 1.35,
    "Date de performanță\n(neplata observată în 12 luni),\nfolosite la reantrenarea modelului", fc="#f6f6f6")
arrow(ax, 4.0, 2.12, 3.7, 2.12)
arrow(ax, 1.9, 2.8, 6.85, 3.9, ls="--")
ax.text(4.55, 3.42, "bucla de învățare", fontsize=9.5, style="italic", rotation=11)
fig.savefig(OUT + "/fig_1_1.png", bbox_inches="tight", facecolor="white")
plt.close(fig)

# Figura 1.2 - arhitectura conceptuala pe trei straturi
fig, ax = plt.subplots(figsize=(8.4, 4.4), dpi=200)
ax.set_xlim(0, 11.2); ax.set_ylim(0, 5.6); ax.axis("off")
box(ax, 0.1, 2.6, 1.75, 1.7, "Cererea și\ndosarul\n(complet sau\nincomplet)", fc="#f6f6f6", fs=10)
layers = [
    (2.15, "Stratul 1\nReguli de politică\n(eligibilitate,\nDSTI, LTV, KO)"),
    (4.35, "Stratul 2\nModel de învățare\nautomată (PD\ncalibrată, scor)"),
    (6.55, "Stratul 3\nZone de decizie\nși explicații (motive,\ndocumente lipsă)"),
]
for x, t in layers:
    box(ax, x, 2.6, 1.95, 1.7, t, fc="#eef3ef", fs=10)
arrow(ax, 1.85, 3.45, 2.15, 3.45)
arrow(ax, 4.1, 3.45, 4.35, 3.45)
arrow(ax, 6.3, 3.45, 6.55, 3.45)
outs = ["Aprobat", "Aprobat condiționat", "Examinare manuală", "Refuz"]
for i, o in enumerate(outs):
    y = 4.55 - i * 0.78
    box(ax, 9.0, y - 0.3, 2.1, 0.55, o, fs=9.5)
    arrow(ax, 8.5, 3.45, 9.0, y - 0.03)
box(ax, 2.15, 0.45, 6.35, 1.2,
    "Strat transversal\nmonitorizare (PSI, neplata pe clase, prognoză)\naudit, versionarea modelelor, supraveghere umană", fs=9.5)
for x in (3.12, 5.32, 7.52):
    arrow(ax, x, 1.65, x, 2.6, style="<|-|>", ls="--")
fig.savefig(OUT + "/fig_1_2.png", bbox_inches="tight", facecolor="white")
plt.close(fig)
print("ok")
