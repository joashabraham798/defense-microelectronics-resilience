# Mitigating Single-Point-of-Failure Bottlenecks in Defense Microelectronics Supply Chains

> **Independent portfolio project. All data is synthetic and all findings are simulated.** It was not commissioned by, reviewed by, or implemented for the Department of Defense or any company. No real supplier relationships are represented.

## Overview and business problem
A defense program can be delayed by one component with a sole supplier, a long lead time and little stock. This project asks: which components carry the most delay risk, what would dual sourcing the worst 10 cost, and what system would give a Program Manager early warning?

## Repository
| Path | Contents |
|---|---|
| `data/supplier_risk_dataset.csv` | 50 synthetic Tier-2/3 records |
| `analysis/risk_analysis.py` | Generates the data, scores, scenarios, charts and sensitivity tests |
| `outputs/` | Top 10, baseline vs. dual-sourcing comparison, 4-panel chart |
| `architecture/system_architecture.png` | Proposed architecture |
| `reports/executive_strategy_memo.pdf` | One-page memo to a fictional PEO |

## Reproduce
From the project folder (tested on Python 3.13):

```bash
pip install -r analysis/requirements.txt
python analysis/risk_analysis.py
```

The script uses a fixed seed (2026), overwrites the dataset and `outputs/`, and prints the summary figures quoted below. The memo and diagram are static documents and do not update if assumptions change.

## Methodology
**Delay Risk Score (0-100)** = 100 x weighted sum of five factors, each scaled 0-1:

| Factor | Weight | Scaling |
|---|---|---|
| Lead time | 30% | (days - 30) / (420 - 30), clipped |
| Geopolitical risk | 25% | (score - 1) / 9 |
| Single source | 20% | Yes = 1, No = 0 |
| Inventory shortfall | 15% | 1 - min(months / 12, 1) |
| Country concentration | 10% | country's share of records / largest share |

Fixed bounds (not dataset min-max) keep baseline and scenario scores comparable. Weights are analyst judgment, not calibrated to real delay data. The score ranks exposure; it is not a probability of delay.

## Data assumptions
- 15 of 50 records (30%) form an elevated-risk cohort: China or Taiwan, geopolitical score 7-10, lead time 210-400 days, 70% chance of single source, 1-8 months of inventory.
- The other 35: seven countries with country-specific risk ranges, lead time 45-200 days, 25% chance of single source, 3-14 months of inventory.
- Unit costs are drawn from an invented range for each component category. Platform and tier assignments are random or rule-based and carry no real-world meaning.
- Geopolitical scores are invented and are not an assessment of any country.

## Dual-sourcing scenario assumptions (top 10 only)
| Assumption | Value |
|---|---|
| Volume moved to second (U.S. or allied) source | 40% |
| Price premium on moved volume | 18% |
| One-time qualification cost per component | $250,000 |
| Second-source lead time | 75% of baseline, capped at 180 days |
| Second-source geopolitical score | 3 |
| One-time added buffer | 3 months |
| Annual carrying cost | 20% of buffer value |
| Horizon | 5 years, undiscounted, flat prices and demand |

Annual demand is assumed by category (see `ANNUAL_UNITS` in the script). Disruption cover = inventory / (1 - second-source share): it assumes the primary source stops and the second source keeps delivering its contracted 40%.

## Findings (simulated)
**Portfolio:** 15 of 50 records have both elevated geopolitical risk and long lead times; 14 are single-source. Taiwan holds 15 records, the U.S. 10, Malaysia 8. Country HHI is 1,824.

**Top 10:** SYN-031, 037, 015, 029, 002, 034, 039, 038, 016, 020. Eight are Taiwan and two China; eight are single-source. Median lead time is 260 days (160 overall) and median inventory 3.5 months (7.8 overall). All 10 hold less stock than one primary lead time.

**Baseline vs. scenario:**

| Measure | Baseline | Dual source + buffer |
|---|---|---|
| Mean risk score | 77.9 | 47.1 |
| Mean volume-weighted lead time (days) | 285.7 | 242.0 |
| Mean disruption cover (months) | 3.4 | 10.7 |
| Items with a coverage gap | 10 | 0 |
| Annual procurement (top 10) | $6.51M | $6.98M |

**5-year incremental cost: $8.33M** (qualification $2.50M, premium $2.34M, buffer $1.74M, carrying $1.74M). No savings are claimed. Break-even requires avoiding about $83M, $33M or $17M of delay losses if the chance of a major disruption over 5 years is 10%, 25% or 50%.

**Sensitivity:** across a 10-30% premium and $150k-500k qualification cost, the total ranges from $6.19M to $12.55M. Over 2,000 random reweightings (+/-25% per weight), nine of the top 10 stayed in every time and SYN-020 in 94%.

**Best value:** SYN-029, 037 and 034 cost about $9k-11k per risk point reduced; SYN-016 costs about $100k.

## Proposed technical architecture
Not built, assessed or certified.

| Component | Purpose | Decision it supports |
|---|---|---|
| Supplier, ERP, procurement and external feeds | Lead times, stock, orders, BOM, risk events | Whether the picture is current |
| 1. Ingestion (API gateway, secure file transfer, schema checks) | Accept and validate data; accommodate suppliers without APIs | Whether a record can be trusted |
| 2. Data platform (raw and curated) | Keep source records unchanged; link parts, suppliers and programs | Which programs a supplier problem touches |
| 3. Risk engine | Apply the documented score | What to work on first |
| 4. Digital twin | Simulate supplier loss, lead-time shocks and dual sourcing against inventory and demand | Which mitigation to fund |
| 5. Alerts | Threshold breaches with owner and due date | Who acts, and by when |
| 6. PM dashboard | Top risks, coverage gaps, action status, data age | Approve, defer or escalate |

The "digital twin" here is a design concept; the Python scenario is only a static, simplified version of it.

### Security and compliance considerations
- **NIST SP 800-53 Rev. 5** ([Release 5.2.0, Aug. 2025](https://csrc.nist.gov/News/2025/nist-releases-revision-to-sp-800-53-controls)): access control with RBAC and least privilege (AC), MFA (IA), encryption in transit and at rest (SC), audit logging (AU), monitoring (SI), supply chain risk management (SR).
- **Roles:** Program Manager (read, approve), supply chain analyst (edit scenarios), supplier (submit and see own data only), administrator (no business approvals), auditor (read logs).
- **CMMC:** applies to contractor systems handling FCI or CUI, at the level the contract specifies. Phase 1 self-assessments began Nov. 10, 2025. The DoD [suspended Phase 2](https://www.governmentcontractslaw.com/2026/07/dod-suspends-cmmc-phase-2-what-happened-what-it-means-and-what-nobody-is-telling-you/) on July 13, 2026; existing DFARS safeguarding duties remain. Level 2 is based on NIST SP 800-171 Rev. 2. Re-check status before relying on this.
- **FedRAMP:** 2026 rules [renamed authorization to "Certification"](https://www.atlassian.com/trust/compliance/resources/fedramp) and Low/Moderate/High baselines to Classes B/C/D. A DoD system also needs DoD authorization at the appropriate Impact Level (typically IL4 or higher for CUI). FedRAMP certification alone is not enough.

## Technologies
Used: Python, pandas, NumPy, Matplotlib, ReportLab (memo PDF). Proposed only: cloud API gateway, object storage, data warehouse, BI dashboard, ERP connectors.

## Limitations
- Results reflect how the synthetic data and assumptions were built. The China/Taiwan concentration in the top 10 is designed in, not discovered.
- Much of the score reduction is mechanical: adding a second source sets the 20-point single-source factor to zero. The zero coverage gap likewise follows from the capped lead time and added stock.
- The scenario is a steady state after qualification and buffer delivery. It does not model the transition period, when exposure remains.
- Real qualification of defense microelectronics, especially radiation-hardened parts, can take years and cost far more than assumed. Some parts may have no viable second source.
- Concentration is measured by country, not by company, parent or shared sub-tier fab.
- No discounting, inflation, obsolescence, demand variation or correlated disruptions.
- A second source for items already listed as multi-source (SYN-038, 016) adds less.
