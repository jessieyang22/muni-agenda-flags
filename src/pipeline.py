"""Flag agenda items, build the watchlist CSVs, charts and report."""
import re, json, pathlib, html, datetime as dt
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import fetch, classify, ratios

ROOT = pathlib.Path(__file__).resolve().parent.parent
RES = ROOT / "results"
CATS = ["debt", "pension_opeb", "budget_stress", "ratings", "litigation", "labor", "utility_rates", "emergency"]
CAT_LABEL = {"debt": "Debt issuance/refunding", "pension_opeb": "Pension/OPEB", "budget_stress": "Budget stress/reserves",
             "ratings": "Ratings", "litigation": "Litigation/settlements", "labor": "Labor contracts",
             "utility_rates": "Utility rates", "emergency": "Emergency appropriations"}


def norm(s):
    return re.sub(r"\W+", " ", (s or "").lower()).strip()[:160]


def flatten(events_by_client):
    rows = []
    for client, events in events_by_client.items():
        for e in events:
            for it in e.get("EventItems", []):
                title = it.get("EventItemTitle") or ""
                matter = it.get("EventItemMatterName") or ""
                text = " | ".join(x for x in [title, matter if matter != title else "", it.get("EventItemMatterType") or ""] if x)
                if not title and not matter:
                    continue
                rows.append(dict(
                    client=client, issuer=fetch.ISSUERS[client], event_id=e["EventId"], body=e.get("EventBodyName"),
                    date=e["EventDate"][:10], event_item_id=it["EventItemId"], matter_id=it.get("EventItemMatterId"),
                    matter_file=it.get("EventItemMatterFile"), title=title.strip(), matter_name=matter.strip(),
                    action=it.get("EventItemActionName"), passed=it.get("EventItemPassedFlagName"),
                    text=text, meeting_url=e.get("EventInSiteURL"),
                    agenda_pdf=e.get("EventAgendaFile"),
                    api_url=f"{fetch.BASE}/{client}/events/{e['EventId']}/eventitems"))
    df = pd.DataFrame(rows)
    df["key"] = df.apply(lambda r: f"{r.client}:{r.matter_id}" if pd.notna(r.matter_id) else f"{r.client}:t:{norm(r.title)}", axis=1)
    return df


def flag(df):
    sc = df["text"].map(classify.score)
    for c in CATS:
        df[f"s_{c}"] = sc.map(lambda d: d.get(c, (0, []))[0])
    df["cats"] = sc.map(lambda d: ",".join(c for c in CATS if d.get(c, (0,))[0] >= classify.THRESHOLD))
    df["max_score"] = df[[f"s_{c}" for c in CATS]].max(axis=1)
    df["amount_usd"] = df["text"].map(lambda t: classify.dollars(t, first=True))  # first amount quoted in the item
    return df


def unique_matters(df):
    """One row per matter (first and last agenda date), so a bill that goes through committee and council counts once."""
    f = df[df.cats != ""].sort_values("date")
    g = f.groupby("key", sort=False)
    u = g.agg(client=("client", "first"), issuer=("issuer", "first"), first_date=("date", "min"), last_date=("date", "max"),
              n_agendas=("date", "size"), title=("title", "first"), matter_file=("matter_file", "first"), cats=("cats", "first"),
              max_score=("max_score", "max"), amount_usd=("amount_usd", "max"), last_action=("action", "last"),
              last_passed=("passed", "last"), meeting_url=("meeting_url", "last"), first_meeting_url=("meeting_url", "first"), body=("body", "last")).reset_index()
    return u


def charts(u, allitems):
    RES.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
    # 1: flagged matters by issuer and category (stacked)
    long = u.assign(cat=u.cats.str.split(",")).explode("cat")
    piv = long.pivot_table(index="issuer", columns="cat", values="key", aggfunc="count", fill_value=0).reindex(columns=CATS, fill_value=0)
    piv = piv.loc[piv.sum(axis=1).sort_values().index]
    pal = ["#1b4965", "#5fa8d3", "#bee9e8", "#cae9ff", "#f4a261", "#e76f51", "#8d99ae", "#2a9d8f"]
    ax = piv.rename(columns=CAT_LABEL).plot.barh(stacked=True, figsize=(10, 5.5), color=pal, edgecolor="white", linewidth=0.5)
    ax.set_xlabel("Unique flagged agenda matters, Dec 2025 to Dec 2026"); ax.set_ylabel("")
    ax.set_title("Credit-relevant agenda matters by issuer and category", loc="left", fontsize=12)
    ax.legend(fontsize=8, frameon=False, loc="lower right"); plt.tight_layout()
    plt.savefig(RES / "flags_by_issuer_category.png", dpi=150); plt.close()
    # 2: monthly flagged matters, debt + budget stress highlighted
    long["month"] = long.first_date.str[:7]
    months = sorted(long.month.unique())
    m = long.pivot_table(index="month", columns="cat", values="key", aggfunc="count", fill_value=0).reindex(months).reindex(columns=CATS, fill_value=0)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for c, col in zip(["debt", "budget_stress", "labor", "pension_opeb"], ["#1b4965", "#e76f51", "#2a9d8f", "#f4a261"]):
        ax.plot(m.index, m[c], marker="o", label=CAT_LABEL[c], color=col)
    ax.set_title("Flagged matters by month of first agenda (all 11 issuers)", loc="left", fontsize=12)
    ax.set_ylabel("Unique matters"); ax.legend(frameon=False, fontsize=8); plt.xticks(rotation=45, ha="right"); plt.tight_layout()
    plt.savefig(RES / "flags_by_month.png", dpi=150); plt.close()
    return piv


CAT_WEIGHT = {"debt": 3.0, "ratings": 3.0, "pension_opeb": 2.0, "budget_stress": 2.0, "emergency": 2.0,
              "utility_rates": 1.5, "labor": 1.0, "litigation": 0.5}


def rank(r):
    import math
    w = max(CAT_WEIGHT[c] for c in r.cats.split(","))
    amt = 0.5 * math.log10(max(r.amount_usd, 1e5) / 1e5) if pd.notna(r.amount_usd) else 0
    done = 0.5 if isinstance(r.last_passed, str) and re.search("pass|approv|adopt", r.last_passed, re.I) else 0
    return w + 0.3 * r.max_score + amt + done


def top_items(u, n=5):
    u = u.assign(rank=u.apply(rank, axis=1))
    return pd.concat([g.sort_values(["rank", "first_date"], ascending=[False, False]).head(n) for _, g in u.groupby("client")])


def money(v):
    if v is None or pd.isna(v): return ""
    return f"${v/1e9:.2f}B" if v >= 1e9 else f"${v/1e6:.1f}M" if v >= 1e6 else f"${v:,.0f}"


def report(df, u, piv, rat, top, prec):
    esc = html.escape
    cov = df.groupby("issuer").agg(meetings=("event_id", "nunique"), items=("event_item_id", "size"), first=("date", "min"), last=("date", "max"))
    fl = u.groupby("issuer").size().rename("flagged_matters")
    wl = cov.join(fl).join(piv.sum(axis=1).rename("tot")).fillna(0)
    out = ["<!doctype html><meta charset=utf-8><title>Muni agenda credit flags</title>",
           "<style>body{font:14px/1.45 -apple-system,Helvetica,Arial,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#1d2733}"
           "table{border-collapse:collapse;width:100%;margin:8px 0 20px}td,th{border-bottom:1px solid #dde;padding:4px 6px;text-align:left;vertical-align:top}"
           "th{background:#f3f6fa}h2{margin-top:32px}.s{color:#667;font-size:12px}img{max-width:100%}</style>",
           f"<h1>Municipal board-agenda credit flags</h1><p class=s>Generated {dt.date.today()} from the public Legistar Web API. Flagger precision on my hand-labeled sample: {prec}. See README for limits.</p>",
           "<h2>Watchlist summary</h2><table><tr><th>Issuer</th><th>Meetings</th><th>Agenda items</th><th>Flagged matters</th>" + "".join(f"<th>{CAT_LABEL[c]}</th>" for c in CATS) + "</tr>"]
    for iss in wl.sort_values("flagged_matters", ascending=False).index:
        r = wl.loc[iss]
        out.append(f"<tr><td>{esc(iss)}</td><td>{int(r.meetings)}</td><td>{int(r['items'])}</td><td>{int(r.flagged_matters)}</td>" + "".join(f"<td>{int(piv.loc[iss, c]) if iss in piv.index else 0}</td>" for c in CATS) + "</tr>")
    out.append("</table><img src=flags_by_issuer_category.png><img src=flags_by_month.png>")
    out.append("<h2>Fiscal ratios (Census FY2022)</h2><table><tr><th>Issuer</th><th>LT debt $M</th><th>Debt per capita</th><th>Debt / own taxes</th><th>Interest % taxes</th><th>Property tax % taxes</th><th>Source</th></tr>")
    for _, r in rat.iterrows():
        out.append(f"<tr><td>{esc(fetch.ISSUERS[r.client])}</td><td>{r.lt_debt_outstanding_usd_m:,.0f}</td><td>${r.debt_per_capita_usd:,}</td><td>{r.debt_to_own_taxes_x}x</td><td>{r.interest_on_debt_pct_of_taxes}%</td><td>{r.property_tax_pct_of_taxes}%</td><td><a href='{ratios.ZIP_URL}'>Census unit file</a> ({r.census_name.title()})</td></tr>")
    out.append("</table><p class=s>Debt includes utility and enterprise debt, not only tax-supported debt. Taxes are own-source taxes in the unit file.</p>")
    out.append("<h2>Top flagged items per issuer</h2>")
    for iss, g in top.groupby("issuer", sort=False):
        out.append(f"<h3>{esc(iss)}</h3><table><tr><th>First agenda</th><th>Categories</th><th>Item</th><th>First $ amount</th><th>Last status</th><th>Agenda link (meeting)</th></tr>")
        for _, r in g.iterrows():
            t = r.title if len(r.title) < 260 else r.title[:257] + "..."
            out.append(f"<tr><td>{r.first_date}</td><td>{esc(r.cats)}</td><td>{esc(str(r.matter_file or ''))} {esc(t)}</td><td>{money(r.amount_usd)}</td><td>{esc(str(r.last_passed or r.last_action or ''))}</td><td><a href='{esc(str(r.first_meeting_url))}'>first</a> / <a href='{esc(str(r.meeting_url))}'>latest</a></td></tr>")
        out.append("</table>")
    (RES / "watchlist.html").write_text("\n".join(out))


def run(prec_text="see README"):
    ev = fetch.fetch_all()
    df = flag(flatten(ev))
    RES.mkdir(exist_ok=True)
    df.drop(columns=["text"]).to_csv(ROOT / "data" / "all_items_scored.csv", index=False)  # 40 MB, gitignored
    df[df.cats != ""].drop(columns=["text"]).to_csv(RES / "flagged_agenda_items.csv", index=False)
    u = unique_matters(df)
    u.to_csv(RES / "flagged_matters.csv", index=False)
    piv = charts(u, df)
    piv.to_csv(RES / "flag_counts_by_issuer_category.csv")
    long = u.assign(cat=u.cats.str.split(",")).explode("cat")
    long["month"] = long.first_date.str[:7]
    long.groupby(["issuer", "cat", "month"]).size().rename("matters").reset_index().to_csv(RES / "flag_counts_by_month.csv", index=False)
    rat = ratios.build(); rat.to_csv(RES / "ratios.csv", index=False)
    top = top_items(u); top.to_csv(RES / "top_flagged_items.csv", index=False)
    return df, u, piv, rat, top


if __name__ == "__main__":
    import sys
    prec = sys.argv[1] if len(sys.argv) > 1 else "see README"
    df, u, piv, rat, top = run()
    report(df, u, piv, rat, top, prec)
    print(len(df), "items;", len(u), "flagged matters")
