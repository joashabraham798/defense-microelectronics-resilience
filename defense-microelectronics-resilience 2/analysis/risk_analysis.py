"""Defense microelectronics supply chain risk analysis (SYNTHETIC DATA, SIMULATED FINDINGS).

Independent portfolio project. Not commissioned by, or implemented for, the DoD.
Run from any directory:  python analysis/risk_analysis.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "supplier_risk_dataset.csv"
OUT = ROOT / "outputs"
SEED = 2026

# ---------------- Model assumptions ----------------
WEIGHTS = {"lead": 0.30, "geo": 0.25, "single": 0.20, "inventory": 0.15, "concentration": 0.10}
LEAD_RANGE = (30, 420)      # days; fixed bounds so scores are comparable across scenarios
INV_TARGET = 12.0           # months of cover at which inventory risk is zero
ANNUAL_UNITS = {            # assumed annual demand per record, by component category
    "Radiation-Hardened FPGA": 400, "GaN RF Amplifier": 900, "Mixed-Signal ASIC": 600,
    "High-Speed ADC/DAC": 1000, "MEMS Inertial Sensor": 800, "Secure Microcontroller": 2000,
    "Rad-Tolerant Memory": 1200, "Power Management IC": 3000,
    "Advanced Substrate": 2500, "Specialty Wafer (GaAs/SiC)": 1500,
}
ALT_SHARE = 0.40            # share of volume moved to the second source
ALT_PREMIUM = 0.18          # unit price premium at the second source
QUAL_COST = 250_000         # one-time qualification/NRE per component
ALT_LEAD_FACTOR = 0.75      # second-source lead time relative to baseline
ALT_LEAD_CAP = 180          # second source assumed to quote no more than this
ALT_GEO = 3                 # geopolitical score of a qualified allied/domestic source
BUFFER_MONTHS = 3           # one-time added safety stock
HOLDING_RATE = 0.20         # annual carrying cost, share of inventory value
HORIZON = 5                 # years for cost view


def generate_data() -> pd.DataFrame:
    """Build 50 fictional records; 15 (30%) form a deliberately elevated-risk cohort."""
    rng = np.random.default_rng(SEED)
    platforms = ["Radar", "Guidance", "Communications", "Electronic Warfare",
                 "Space Sensing", "Unmanned Systems"]
    cost_range = {
        "Radiation-Hardened FPGA": (3500, 9500), "GaN RF Amplifier": (600, 2400),
        "Mixed-Signal ASIC": (900, 3200), "High-Speed ADC/DAC": (300, 1500),
        "MEMS Inertial Sensor": (400, 2000), "Secure Microcontroller": (60, 350),
        "Rad-Tolerant Memory": (250, 1200), "Power Management IC": (20, 140),
        "Advanced Substrate": (40, 260), "Specialty Wafer (GaAs/SiC)": (200, 1100),
    }
    cats = list(cost_range)
    high = set(rng.choice(50, 15, replace=False).tolist())
    rows = []
    for i in range(50):
        h = i in high
        cat = cats[rng.integers(len(cats))]
        if h:
            country = rng.choice(["China", "Taiwan"], p=[0.45, 0.55])
            geo, lead = rng.integers(7, 11), rng.integers(210, 401)
            single = rng.random() < 0.70
            inv = rng.uniform(1.0, 8.0)
        else:
            country = rng.choice(
                ["United States", "Japan", "South Korea", "Malaysia", "Germany", "Israel", "Taiwan"],
                p=[0.34, 0.14, 0.12, 0.14, 0.10, 0.07, 0.09])
            geo = rng.integers(*{"United States": (1, 3), "Japan": (2, 5), "Germany": (2, 4),
                                 "South Korea": (3, 7), "Malaysia": (3, 7), "Israel": (4, 7),
                                 "Taiwan": (5, 7)}[country])
            lead = rng.integers(45, 201)
            single = rng.random() < 0.25
            inv = rng.uniform(3.0, 14.0)
        lo, hi = cost_range[cat]
        rows.append({
            "Component_ID": f"SYN-{i + 1:03d}",
            "System_Platform": platforms[rng.integers(len(platforms))],
            "Component_Category": cat,
            "Supplier_Country": str(country),
            "Supplier_Tier": "Tier-3" if (cat in cats[-2:] or rng.random() < 0.35) else "Tier-2",
            "Lead_Time_Days": int(lead),
            "Unit_Cost_USD": round(float(rng.uniform(lo, hi)), 2),
            "Geopolitical_Risk_Score": int(geo),
            "Single_Source_Flag": "Yes" if single else "No",
            "Current_Inventory_Months": round(float(inv), 1),
        })
    return pd.DataFrame(rows)


def score(df: pd.DataFrame, country_share: pd.Series, weights=WEIGHTS) -> pd.DataFrame:
    """Return the five normalized factors (0-1) and the 0-100 delay risk score."""
    f = pd.DataFrame(index=df.index)
    f["lead"] = ((df["Lead_Time_Days"] - LEAD_RANGE[0]) / (LEAD_RANGE[1] - LEAD_RANGE[0])).clip(0, 1)
    f["geo"] = (df["Geopolitical_Risk_Score"] - 1) / 9
    f["single"] = (df["Single_Source_Flag"] == "Yes").astype(float)
    f["inventory"] = 1 - (df["Current_Inventory_Months"] / INV_TARGET).clip(0, 1)
    f["concentration"] = df["Supplier_Country"].map(country_share) / country_share.max()
    f["score"] = 100 * sum(f[k] * w for k, w in weights.items())
    return f


def dual_source(top: pd.DataFrame, country_share, premium=ALT_PREMIUM,
                qual=QUAL_COST, share=ALT_SHARE) -> pd.DataFrame:
    """Baseline vs. dual-source + buffer scenario for the selected components.

    Assumptions: the second source is allied/domestic; volume-weighted lead time and
    geopolitical score apply; the single-source factor becomes 0; concentration uses
    the volume-weighted share (the second source counts as the United States).
    """
    units = top["Component_Category"].map(ANNUAL_UNITS)
    alt_lead = np.minimum(top["Lead_Time_Days"] * ALT_LEAD_FACTOR, ALT_LEAD_CAP)
    alt_lead = np.minimum(alt_lead, top["Lead_Time_Days"])
    mix = lambda base, alt: (1 - share) * base + share * alt

    base_annual = units * top["Unit_Cost_USD"]
    premium_annual = base_annual * share * premium
    buffer_value = units / 12 * BUFFER_MONTHS * top["Unit_Cost_USD"] * (1 + share * premium)
    holding_annual = buffer_value * HOLDING_RATE
    incremental = qual + buffer_value + HORIZON * (premium_annual + holding_annual)

    base_f = score(top, country_share)
    alt = base_f.copy()
    lead_mix = mix(top["Lead_Time_Days"], alt_lead)
    inv_alt = top["Current_Inventory_Months"] + BUFFER_MONTHS
    alt["lead"] = ((lead_mix - LEAD_RANGE[0]) / (LEAD_RANGE[1] - LEAD_RANGE[0])).clip(0, 1)
    alt["geo"] = (mix(top["Geopolitical_Risk_Score"], np.minimum(ALT_GEO, top["Geopolitical_Risk_Score"])) - 1) / 9
    alt["single"] = 0.0
    alt["inventory"] = 1 - (inv_alt / INV_TARGET).clip(0, 1)
    us_conc = country_share.get("United States", 0) / country_share.max()
    alt["concentration"] = mix(base_f["concentration"], us_conc)
    alt_score = 100 * sum(alt[k] * w for k, w in WEIGHTS.items())

    res = pd.DataFrame({
        "Component_ID": top["Component_ID"],
        "Component_Category": top["Component_Category"],
        "Annual_Units_Assumed": units,
        "Baseline_Annual_Procurement_USD": base_annual,
        "Dual_Annual_Procurement_USD": base_annual + premium_annual,
        "Qualification_Cost_USD": qual,
        "Buffer_Stock_Investment_USD": buffer_value,
        "Incremental_Annual_Holding_USD": holding_annual,
        "Incremental_5yr_Cost_USD": incremental,
        "Baseline_Lead_Time_Days": top["Lead_Time_Days"],
        "Dual_Weighted_Lead_Time_Days": lead_mix,
        "Baseline_Inventory_Months": top["Current_Inventory_Months"],
        "Scenario_Inventory_Months": inv_alt,
        # Cover if the primary source stops: stock divided by the unmet share of demand,
        # assuming the second source keeps delivering only its contracted share.
        "Baseline_Disruption_Cover_Months": top["Current_Inventory_Months"],
        "Dual_Disruption_Cover_Months": inv_alt / (1 - share),
        "Baseline_Gap_Months": np.maximum(top["Lead_Time_Days"] / 30.4 - top["Current_Inventory_Months"], 0),
        "Dual_Gap_Months": np.maximum(alt_lead / 30.4 - inv_alt / (1 - share), 0),
        "Baseline_Risk_Score": base_f["score"],
        "Dual_Risk_Score": alt_score,
    })
    res["Risk_Points_Reduced"] = res["Baseline_Risk_Score"] - res["Dual_Risk_Score"]
    res["USD_per_Risk_Point"] = res["Incremental_5yr_Cost_USD"] / res["Risk_Points_Reduced"]
    return res.round(2)


def charts(df, top, comp):
    navy, red, grey = "#1f3a5f", "#c0392b", "#b8c2cc"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(2, 2, figsize=(14, 10))

    order = top.iloc[::-1]
    left = np.zeros(10)
    labels = {"lead": "Lead time", "geo": "Geopolitical", "single": "Single source",
              "inventory": "Low inventory", "concentration": "Country concentration"}
    for k, c in zip(WEIGHTS, [navy, red, "#e08e45", "#5b8db8", grey]):
        vals = order[f"pts_{k}"].to_numpy()
        ax[0, 0].barh(order["Component_ID"], vals, left=left, color=c, label=labels[k])
        left += vals
    ax[0, 0].set_title("A. Top 10 delay risk scores by driver", loc="left", weight="bold")
    ax[0, 0].set_xlabel("Score (0-100)")
    ax[0, 0].set_xlim(0, 100)
    ax[0, 0].legend(fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.11), frameon=False)

    in_top = df["Component_ID"].isin(top["Component_ID"])
    for single, marker in (("Yes", "o"), ("No", "^")):
        m = df["Single_Source_Flag"] == single
        ax[0, 1].scatter(df.loc[m, "Geopolitical_Risk_Score"], df.loc[m, "Lead_Time_Days"],
                         s=20 + 8 * df.loc[m, "Current_Inventory_Months"], marker=marker,
                         c=np.where(in_top[m], red, grey), edgecolors=navy, linewidths=0.6,
                         label="Single source" if single == "Yes" else "Multi-source")
    ax[0, 1].set_title("B. Exposure map (red = top 10; size = inventory)", loc="left", weight="bold")
    ax[0, 1].set_xlabel("Geopolitical risk score (1-10)")
    ax[0, 1].set_ylabel("Lead time (days)")
    ax[0, 1].legend(frameon=False)

    x = np.arange(10)
    ax[1, 0].bar(x - 0.2, comp["Baseline_Risk_Score"], 0.4, color=grey, label="Baseline")
    ax[1, 0].bar(x + 0.2, comp["Dual_Risk_Score"], 0.4, color=navy, label="Dual source + buffer")
    ax[1, 0].set_xticks(x, comp["Component_ID"], rotation=45, ha="right")
    ax[1, 0].set_title("C. Modeled risk score, baseline vs. scenario", loc="left", weight="bold")
    ax[1, 0].set_ylim(0, 100)
    ax[1, 0].legend(frameon=False)

    cost = comp["Incremental_5yr_Cost_USD"] / 1e6
    ax[1, 1].scatter(cost, comp["Risk_Points_Reduced"], color=navy, s=45)
    for cid, cx, cy in zip(comp["Component_ID"], cost, comp["Risk_Points_Reduced"]):
        ax[1, 1].annotate(cid[-3:], (cx, cy), xytext=(4, 3), textcoords="offset points", fontsize=8)
    ax[1, 1].set_title("D. Cost vs. benefit (label = component number)", loc="left", weight="bold")
    ax[1, 1].set_xlabel("Incremental 5-year cost (USD millions)")
    ax[1, 1].set_ylabel("Risk score points reduced")

    fig.suptitle("Defense Microelectronics Supply Chain Risk: SYNTHETIC DATA, SIMULATED RESULTS",
                 weight="bold", fontsize=13)
    fig.tight_layout()
    fig.savefig(OUT / "risk_analysis_charts.png", dpi=170)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    DATA.parent.mkdir(exist_ok=True)
    generate_data().to_csv(DATA, index=False)
    df = pd.read_csv(DATA)
    assert len(df) == 50 and df["Component_ID"].is_unique
    share = df["Supplier_Country"].value_counts(normalize=True)

    f = score(df, share)
    scored = df.copy()
    for k, w in WEIGHTS.items():
        scored[f"pts_{k}"] = 100 * w * f[k]
    scored["Program_Delay_Risk_Score"] = f["score"]
    top = scored.sort_values(["Program_Delay_Risk_Score", "Component_ID"],
                             ascending=[False, True]).head(10).reset_index(drop=True)
    top.insert(0, "Rank", range(1, 11))
    top.round(2).to_csv(OUT / "top_10_risks.csv", index=False)

    comp = dual_source(top, share)
    comp.to_csv(OUT / "dual_sourcing_comparison.csv", index=False)
    charts(df, top, comp)

    # ---------------- Summary ----------------
    elevated = (df.Geopolitical_Risk_Score >= 7) & (df.Lead_Time_Days >= 210)
    print("=== PORTFOLIO (synthetic) ===")
    print(f"Elevated geo risk AND long lead: {elevated.sum()} of 50")
    print(f"Single source: {(df.Single_Source_Flag == 'Yes').sum()} of 50; in top 10: {(top.Single_Source_Flag == 'Yes').sum()}")
    print("Country share:", (share * 50).round().astype(int).to_dict())
    print(f"Country HHI: {((share * 100) ** 2).sum():.0f}")
    print("Top 10 countries:", top.Supplier_Country.value_counts().to_dict())
    print("Top 10 platforms:", top.System_Platform.value_counts().to_dict())
    print("Top 10 categories:", top.Component_Category.value_counts().to_dict())
    for name, sub in (("All 50", df), ("Top 10", top)):
        print(f"{name}: median lead {sub.Lead_Time_Days.median():.0f} d, median inventory "
              f"{sub.Current_Inventory_Months.median():.1f} mo, mean geo {sub.Geopolitical_Risk_Score.mean():.1f}, "
              f"inventory below lead time: {(sub.Current_Inventory_Months < sub.Lead_Time_Days / 30.4).sum()}")
    print(top[["Rank", "Component_ID", "System_Platform", "Component_Category", "Supplier_Country",
               "Lead_Time_Days", "Geopolitical_Risk_Score", "Single_Source_Flag",
               "Current_Inventory_Months", "Program_Delay_Risk_Score"]].round(1).to_string(index=False))

    print("\n=== DUAL SOURCING, TOP 10 (simulated) ===")
    s = comp.sum(numeric_only=True)
    for c in ["Baseline_Annual_Procurement_USD", "Dual_Annual_Procurement_USD", "Qualification_Cost_USD",
              "Buffer_Stock_Investment_USD", "Incremental_Annual_Holding_USD", "Incremental_5yr_Cost_USD"]:
        print(f"{c}: {s[c]:,.0f}")
    for c in ["Baseline_Lead_Time_Days", "Dual_Weighted_Lead_Time_Days", "Baseline_Risk_Score",
              "Dual_Risk_Score", "Baseline_Disruption_Cover_Months", "Dual_Disruption_Cover_Months",
              "Baseline_Gap_Months", "Dual_Gap_Months"]:
        print(f"mean {c}: {comp[c].mean():.1f}")
    print("Components with a coverage gap: baseline", (comp.Baseline_Gap_Months > 0).sum(),
          "scenario", (comp.Dual_Gap_Months > 0).sum())
    print(comp[["Component_ID", "Incremental_5yr_Cost_USD", "Risk_Points_Reduced", "USD_per_Risk_Point",
                "Baseline_Gap_Months", "Dual_Gap_Months"]].sort_values("USD_per_Risk_Point").to_string(index=False))

    # Break-even: avoided delay cost per disruption needed to justify the 5-year spend,
    # using an ASSUMED probability of at least one major disruption in the horizon.
    print("\n=== BREAK-EVEN AVOIDED LOSS (USD M) ===")
    for p in (0.10, 0.25, 0.50):
        print(f"p={p:.0%}: {s['Incremental_5yr_Cost_USD'] / p / 1e6:,.1f}")

    print("\n=== SENSITIVITY: 5-yr incremental cost (USD M) ===")
    for prem in (0.10, 0.18, 0.30):
        for q in (150_000, 250_000, 500_000):
            v = dual_source(top, share, premium=prem, qual=q)["Incremental_5yr_Cost_USD"].sum()
            print(f"premium {prem:.0%}, qual ${q:,}: {v / 1e6:.2f}")

    print("\n=== SENSITIVITY: top-10 stability under random weights (+/-25%, 2000 draws) ===")
    rng = np.random.default_rng(SEED)
    hits = pd.Series(0, index=df.Component_ID)
    for _ in range(2000):
        w = np.array(list(WEIGHTS.values())) * rng.uniform(0.75, 1.25, 5)
        w = dict(zip(WEIGHTS, w / w.sum()))
        ids = df.Component_ID[score(df, share, w)["score"].nlargest(10).index]
        hits[ids] += 1
    print((hits[top.Component_ID] / 2000).to_string())


if __name__ == "__main__":
    main()
