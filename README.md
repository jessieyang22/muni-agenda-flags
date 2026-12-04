# muni-agenda-flags

Reads municipal board agendas from the public Legistar Web API, flags the items a credit analyst would care about (debt issuance, pensions and OPEB, budget stress, ratings, litigation, labor contracts, utility rates, emergency appropriations), and writes a per-issuer watchlist with links back to the agenda.

It is an independent side project built as a small proxy for the problem [Oasive](https://www.oasive.ai) works on. It is not affiliated with Oasive. It uses public data only: no paid APIs, no logins, no EMMA scraping.

## What Oasive does

Oasive (YC Fall 2026, San Francisco) does credit research for bond investors. Its site describes research for institutional fixed income teams, starting with municipal credit monitoring. The pitch, as I read it, is that a muni analyst's inputs are scattered across audited financials, board meetings, news and bond documents, and that Oasive consolidates them with every figure linked to its source.

Sources: [oasive.ai](https://www.oasive.ai) and [ycombinator.com/companies/oasive](https://www.ycombinator.com/companies/oasive).

## The problem

Most muni issuers are small, and their credit story is told in public meetings long before it shows up in a rating action or an official statement. A council votes to draw on reserves, settle a lawsuit, ratify a union contract or authorize a refunding, and it sits in an agenda PDF. An analyst covering 200 issuers cannot read 200 agendas a week. So the question is whether a transparent first pass can pull the credit-relevant items out of the agenda stream, with a link to each, so a person reads 20 items instead of 2,000.

## What I built

A Python pipeline in `src/`.

1. **Fetch** (`fetch.py`). Legistar Web API `/events` and `/events/{id}/eventitems` for 11 issuers, meetings dated 2025-12-05 to 2026-12-04. Cached in `data/raw/` (gitignored, about 92 MB). A first fetch takes about 40 minutes at 0.15 s between calls.
2. **Classify** (`classify.py`). Keyword and regex rules with weights, per category. A category score is the sum of the weights of the rules that matched, plus 1 if the item quotes a dollar amount of $1 million or more. An item is flagged in a category at a score of 2 or more. Procedural items ("call to order", cancelled meetings) are skipped. Closed-session litigation boilerplate with no named case is down-weighted. Every pattern and weight is in the file.
3. **Ratios** (`ratios.py`). Five debt ratios per issuer from the Census Bureau's Annual Survey of State and Local Government Finances, 2022 Individual Unit File. Each row carries its source URL and the item codes used.
4. **Watchlist** (`pipeline.py`). Unique matters (a bill that goes through committee and council counts once), counts by issuer, category and month, top items per issuer, two charts, and an HTML report.
5. **Precision check** (`sample_labels.py`). Random samples of flagged items that I labeled by hand.

### Which Legistar clients work

I probed 45 client names against `webapi.legistar.com/v1/{client}/events`. What I found:

| Result | Clients |
|---|---|
| Used here (11), current data | seattle, oakland, sanjose, denver, boston, kingcounty, alameda (City of Alameda, CA), phoenix, milwaukee, pittsburgh, columbus |
| Respond but not used | sacramento, fresno, baltimore, kansascity, louisville, newark, nashville (data present, I stopped at 11), longbeach (last meeting 2023), sanantonio (2021), detroit (2017), miamidade (2018) |
| HTTP 403 (API blocked or token required) | nyc, phila |
| HTTP 400, "Agenda Draft Status ... not setup" | sfgov |
| HTTP 500, "LegistarConnectionString setting is not set up" (API not enabled for the client) | chicago, lacity, portland, austin, houston, sandiego, cook, dallas, atlanta, cleveland, minneapolis, charlotte, tampa, orlando, jacksonville, stlouis, cityofmadison, raleigh, hawaii, honolulu, elpaso |

So NYC, Chicago, LA, SF and Houston, the biggest issuers, are not reachable through this API without a token or are not enabled.

## How to run

```bash
pip install -r requirements.txt
./run.sh                       # tests, fetch (cached), classify, ratios, charts, report
python3 -m pytest -q tests     # classifier tests only
python3 src/sample_labels.py   # recompute precision from data/labels_v*_flagged.csv
python3 src/sample_labels.py draw 11   # draw a fresh 60-item sample to label
```

Outputs are in `results/`:

| File | What |
|---|---|
| `watchlist.html` | The report: summary table, charts, ratios with source links, top items per issuer with meeting links |
| `flagged_matters.csv` | 624 unique flagged matters: issuer, first and last agenda date, categories, score, first dollar amount, last status, meeting links |
| `flagged_agenda_items.csv` | Every flagged agenda-item row (matter on a given meeting), with the Legistar API URL it came from |
| `flag_counts_by_issuer_category.csv`, `flag_counts_by_month.csv` | Counts over time |
| `top_flagged_items.csv` | Top 5 per issuer |
| `ratios.csv` | Ratios, each with `source_url` and `source_items` |
| `precision.csv` | Hand-label results |
| `flags_by_issuer_category.png`, `flags_by_month.png` | Charts |

## Results

### Coverage

58,928 agenda items from 2,708 meetings with item data, across 11 issuers. 624 unique matters were flagged (1,484 agenda rows).

| Issuer | Meetings with items | Agenda items | Flagged matters |
|---|---|---|---|
| Milwaukee, WI | 511 | 11,181 | 96 |
| Denver, CO | 470 | 9,126 | 84 |
| Phoenix, AZ | 112 | 3,040 | 79 |
| Oakland, CA | 154 | 4,361 | 74 |
| Pittsburgh, PA | 235 | 6,132 | 65 |
| Columbus, OH | 58 | 5,833 | 62 |
| Boston, MA | 288 | 3,504 | 50 |
| San Jose, CA | 119 | 4,884 | 34 |
| Alameda, CA | 158 | 2,343 | 28 |
| King County, WA | 284 | 4,791 | 28 |
| Seattle, WA | 319 | 3,733 | 24 |

By category (a matter can have more than one): litigation 282, labor 123, debt 92, pension/OPEB 69, budget stress 51, utility rates 27, ratings 8, emergency 3.

### Example flags

All of these were passed by the body, per the Legistar action field on the last agenda it appeared on.

- **Columbus, OH.** On 2026-10-19 City Council approved an ordinance authorizing unlimited tax general obligation bonds "in an amount not to exceed $682,395,000.00" to refund outstanding GO bonds, plus a $35.8M limited tax GO series the same day (matters 2875-2026 and 2876-2026). [Meeting](https://columbus.legistar.com/MeetingDetail.aspx?LEGID=6217&GID=139&G=4F637594-17B0-4E92-8196-37F14328D337).
- **King County, WA.** Introduced 2026-05-05, passed 2026-06-02: sewer revenue bonds and limited tax GO bonds payable from sewer revenues, up to $1,000,000,000, with a refunding component (2026-0104). [Meeting](https://kingcounty.legistar.com/MeetingDetail.aspx?LEGID=12678&GID=111&G=D64F10C7-C196-4013-ABF6-0DA49839DE59).
- **Oakland, CA.** FY2026-27 tax and revenue anticipation notes up to $200,000,000 payable from the General Fund: ordinance approved for final passage 2026-06-02 (26-0640), resolution adopted 2026-07-07 (26-0739). Cash-flow borrowing by a city that also has 10 budget-stress flags this year. [Meeting](https://oakland.legistar.com/MeetingDetail.aspx?LEGID=9559&GID=134&G=15529D0E-EFE8-4C09-817E-CE554309072E).
- **Milwaukee, WI.** 2026-07-29 resolution authorizing up to $275,000,000 of school revenue anticipation notes (260398), passed 2026-07-31. Also $25M of general obligation notes on 2026-01-14 and a $10M contingent GO promissory note for "excess 2025 expenditures" on 2025-12-10. [Meeting](https://milwaukee.legistar.com/MeetingDetail.aspx?LEGID=13426&GID=5&G=08FEFB22-B33A-4882-9C5A-6D37E84EF01D).
- **Denver, CO.** 2026-03-23 to 2026-03-31, an ordinance approving a lease-purchase structure tied to Certificates of Participation, Series 2026, for the Colorado Convention Center fire alarm project ($108M quoted in the item). In November, a $500M airport bond anticipation note ordinance (26-1633). [Meeting](https://denver.legistar.com/MeetingDetail.aspx?LEGID=12607&GID=655&G=928A1C29-26D7-4A5D-8DD4-947A533B1CC6).
- **Boston, MA.** Order for a $40,000,000 appropriation to the OPEB Liability Trust Fund (2026-0735), first referred 2026-04-08. The item text itself states the OPEB unfunded liability at $2.68 billion per the 2023 valuation. [Meeting](https://boston.legistar.com/MeetingDetail.aspx?LEGID=14184&GID=847&G=AC4A50E2-9128-4EA8-8ACF-04F7A6E02E82).
- **Seattle, WA.** On 2026-11-20 Council passed a bundle of four bond ordinances (CB 121326 to 121329: LTGO bonds and water, drainage and wastewater, and electric system revenue bond authorizations) plus, the same week, a resolution on funding the City Employees' Retirement System per the 1 January 2026 actuarial study (Res 32223). [Meeting](https://seattle.legistar.com/MeetingDetail.aspx?LEGID=6924&GID=393&G=FFE3B678-CEF6-4197-84AC-5204EA4CFC0C).

Every row in `results/flagged_matters.csv` has links to the first and latest meeting page. Legistar's API does not expose a stable per-item URL, so the link goes to the meeting page and the matter file number (for example `2875-2026`) finds the item on it.

### Precision of the flagger

The labeling is mine. I am an AI model reading the item title, not a muni credit professional, and no second person checked it. I labeled an item 1 if at least one assigned category is a fair description of the item, regardless of materiality. A $5,869 car-damage claim settlement counts as a correct litigation flag even though it is not a credit event.

| Run | Rules | Sample | Correct | Precision | 95% CI (Wilson) |
|---|---|---|---|---|---|
| v1 | first draft | 60 random flagged matters (seed 7) | 33 | 55% | 42% to 67% |
| v2 | after fixes made from the v1 errors | 60 fresh random flagged matters (seed 11) | 45 | 75% | 63% to 84% |

The v1 errors were mostly keyword collisions: Columbus appropriations "from the Streets and Highways Bond Fund" flagged as debt, "upgrade" in software contracts flagged as a ratings action, "Gabriel V. Navarro" read as a lawsuit. I fixed those rules and drew a new sample, so v2 is not scored on the items I tuned against. Two more rule fixes came after v2 (case-sensitive acronyms such as TRAN after "Jennifer Tran" flagged as a note issue, and "Water Market Rate Fund" read as a utility rate). They only remove flags, and 59 of the 60 v2 items keep their flags, so v2 precision on the final rules is about 76% (45 of 59), but that last number is partly tuned and is an upper bound.

v2 by first category: debt 8 of 8, labor 11 of 11, litigation 17 of 26, pension/OPEB 4 of 6, budget stress 5 of 6, utility rates 0 of 3 (the Columbus fund-name bug, since fixed). Ratings and emergency had no items in the sample, and they are rare (8 and 3 matters), so I have no precision estimate for them. Litigation is the weakest large category: it catches contracts for outside counsel and routine small claim payments next to real settlements.

Recall is not measured. I scanned 80 random unflagged agenda titles and found no obvious misses, but the unflagged pool is about 21,000 matters of ordinary contracts and appointments, so that check can only catch common misses.

### Fiscal ratios

Census Annual Survey of State and Local Government Finances, 2022 Individual Unit File, `https://www2.census.gov/programs-surveys/gov-finances/tables/2022/2022_Individual_Unit_File.zip`. Amounts are for each unit's fiscal year 2022. The unit ID is in `results/ratios.csv` next to each figure.

| Issuer | LT debt outstanding ($M) | Debt per capita | Debt / own taxes | Interest on debt, % of taxes | Property tax, % of taxes |
|---|---|---|---|---|---|
| Seattle | 5,615 | $7,295 | 2.6x | 10.9% | 35.8% |
| Oakland | 1,671 | $3,933 | 1.6x | 6.8% | 45.3% |
| San Jose | 3,814 | $3,762 | 2.4x | 5.5% | 45.4% |
| Denver | 8,676 | $11,796 | 4.5x | 17.4% | 28.1% |
| Boston | 2,048 | $2,962 | 0.7x | 2.2% | 92.0% |
| King County | 4,839 | $2,127 | 2.1x | 6.7% | 47.7% |
| Alameda (city) | 140 | $1,773 | 1.0x | 2.4% | 42.2% |
| Phoenix | 8,161 | $4,778 | 4.9x | 21.2% | 17.4% |
| Milwaukee | 1,549 | $2,629 | 4.0x | 15.4% | 93.3% |
| Pittsburgh | 473 | $1,580 | 1.0x | 3.6% | 34.1% |
| Columbus | 5,183 | $5,734 | 4.5x | 13.9% | 5.3% |

Definitions: debt is item code 49U (long-term debt outstanding at fiscal year end); taxes are the sum of all T-codes (own-source taxes); interest is the sum of I-codes; property tax is T01; population is from `Fin_PID_2022.txt` in the same zip.

## Limits

- **Titles, not documents.** The classifier sees the item title and matter name only. It never reads the staff report or the bond ordinance, so it sees "authorizing the issuance of bonds" but not the coupon, the security or the rating.
- **An agenda item is not an event.** Introduced is not passed. I show the last Legistar action and a pass flag, and many items (Boston, Alameda, San Jose) have no pass flag at all. A "not to exceed" amount is an authorization, not an issue size.
- **Keyword rules.** Precision is about 75% on my labels and I have no recall estimate. Boston shows 0 debt flags, and the one capital budget item that mentions "loan orders and lease-purchase agreements" (Dockets 0738-0740) is not flagged, because my debt rules do not know that Massachusetts term. Other local vocabulary will be missed the same way.
- **Materiality is not scored.** A $5,000 claim payment and a $682M refunding are both flags. The top-items ranking uses category weights and dollar size, but the counts do not.
- **Dollar amounts.** The amount shown is the first dollar figure in the title. For Boston's OPEB order the title also quotes the $2.68B unfunded liability, so the largest figure is not the action.
- **Coverage is uneven.** 11 issuers, chosen because their API responds, not for credit interest. The largest issuers (NYC, Chicago, LA, SF, Houston) are blocked or not enabled. San Jose's API returned item data for only 119 of 542 meetings, Oakland for 154 of 171, and Denver 470 of 514. Columbus has only 58 council meetings. Some Legistar clients mix several bodies (King County and Seattle include committees), which inflates meeting counts.
- **Boilerplate closed sessions.** Alameda's top-ranked flags are recurring "conference with labor negotiators" notices with no terms.
- **Entities.** King County and the cities are not the same credit as their school districts, transit agencies and enterprise systems that also appear on agendas (for example, Milwaukee's school RANs are for the school board). Some items concern other issuers entirely, such as BART or AC Transit on the Oakland agenda.
- **Ratios are old and coarse.** The newest public-use Census file at run time is fiscal year 2022. Debt includes utility and enterprise debt, not only tax-supported debt. Taxes exclude intergovernmental aid and charges. There is no pension or OPEB liability in the Census unit file, so those ratios are not here. Census uses its own names, and I matched units by name in `Fin_PID_2022.txt`. I corrected one mismatch during the build (Alameda County versus the City of Alameda).
- **Dates.** The run date is 2026-12-04. Meetings after it are excluded.
- **Not investment advice**, and not a substitute for the official statement or a rating agency.

## How it could plug into Oasive

- **Board-meeting feed.** The product already links board meetings to financials. A rule-based first pass like this one can rank which agenda items to extract and summarize, and it gives a baseline for an LLM extractor to beat on the same labeled sample.
- **Event timeline per issuer.** The matter-level view (introduced, referred, passed) is the shape of an issuer timeline: refunding authorized in October, notes sold in November, rating action in December.
- **Labeled sample as an eval.** The `sample_labels.py` flow is the start of a gold set. A credit analyst's labels on 200 items would replace mine and give real precision and recall.
- **Cross-source flags.** An agenda flag becomes more useful when it sits beside the issuer's latest audited ratios: a reserve draw means more when the reserve is already thin.

## Layout

```
src/fetch.py          Legistar client, cache, issuer list
src/classify.py       rules, weights, dollar parser
src/ratios.py         Census 2022 unit-file ratios with source URLs
src/pipeline.py       flag, dedupe to matters, charts, HTML report
src/sample_labels.py  draw label samples, score precision
tests/                pytest on fixed examples (34 tests)
data/labels_v*.csv    my hand labels (v1, v2)
results/              CSVs, PNGs, watchlist.html
run.sh                full run
```
