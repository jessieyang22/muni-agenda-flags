"""Transparent keyword classifier for municipal credit relevance.

Every rule is (regex, weight). An item's score in a category is the sum of the weights of the
distinct rules that matched, plus a +1 bonus when a dollar amount of $1 million or more appears
and the category has at least one rule match. An item is flagged in a category when its score is
at or above THRESHOLD. Boilerplate (procedural) items are dropped before scoring.
"""
import re

THRESHOLD = 2.0

RULES = {
    "debt": [
        (r"\brefunding\b|\brefinanc", 3),
        (r"\b(revenue|general obligation|go|lease revenue|pension obligation|sales tax|special tax|tax increment) (refunding )?(bonds?|notes?)\b", 1.5),
        (r"\bbond proceeds\b", 2),
        (r"\bissuance of\b.{0,80}\bobligations\b|\bexcise tax.{0,20}obligations\b", 3),
        (r"\b(issuance|issue|sale) of\b.{0,60}\b(bonds?|notes?|certificates? of participation)\b", 2),
        (r"\bbond (ordinance|anticipation|purchase|counsel|financing|proceeds)\b|\bbond anticipation\b", 2),
        (r"\bcertificates? of participation\b|(?-i:\bCOPs?\b)", 2.5),
        (r"\b(tax and revenue|revenue|tax) anticipation notes?\b|(?-i:\bTRANs?\b)", 3),
        (r"\bcommercial paper\b|\bline of credit\b|\bcredit facility\b", 2),
        (r"\bdebt (service|issuance|management|policy)\b|\bborrowing\b", 1.5),
        (r"\bfinancing authority\b|\bpublic financing\b", 1),
    ],
    "pension_opeb": [
        (r"\bpension\b", 2.5),
        (r"(?-i:\bOPEB\b)|\bretiree (health|medical)\b|\bother post.?employment\b", 3),
        (r"\bretirement (system|board|fund|plan|contribution)s?\b", 2),
        (r"\bunfunded (actuarial |accrued |pension )?liabilit", 3),
        (r"\bactuarial\b|(?-i:\bCalPERS\b|\bPERS\b|\bPSERS\b|\bOPERS\b)", 2),
    ],
    "budget_stress": [
        (r"\b(budget|funding|revenue|structural|fiscal|financing|general fund) (deficit|shortfall|gap)s?\b", 3),
        (r"\b(deficit|shortfall)s?\b", 2.5),
        (r"\b(reserves?|rainy day|budget stabilization|fund balance|contingency fund)\b", 1.5),
        (r"\b(draw|drawdown|use|withdraw\w*|transfer)\b.{0,40}\b(reserves?|rainy day|fund balance|stabilization)\b", 2),
        (r"\b(hiring freeze|furlough|layoffs?|austerity|fiscal (emergency|crisis|outlook|stress))\b", 3),
        (r"\b(mid.?year|midyear|midcycle|mid-cycle) (budget|adjustment)|\bbudget (adjustment|amendment|reduction|cuts?)\b", 2),
        (r"\bsupplemental appropriation\b", 1.5),
        (r"\brevenue (forecast|projection|estimate)s?\b|\bfinancial (status|condition|report|outlook)\b|\bfiscal (year|status)\b.{0,30}\b(forecast|update)\b", 1.5),
        (r"\bproposed budget\b|\bbudget hearing\b|\badopt\w* (the )?(fiscal year )?(20\d\d.{0,6})?budget\b", 1),
    ],
    "ratings": [
        (r"\bcredit rating\b|\brating agenc", 3),
        (r"\bmoody'?s\b|\bs&p\b|\bstandard (&|and) poor|\bfitch\b|\bkroll\b", 3),
        (r"\b(downgrade[sd]?|(credit|rating|bond) upgrade|rating action|negative outlook|credit outlook)\b", 2.5),
    ],
    "litigation": [
        (r"\bsettle(ment)?\b|\bsettling\b", 2.5),
        (r"\b(lawsuit|litigation|judgment|class action|plaintiffs?|verdict|consent decree)\b", 2.5),
        (r"\bv\.?s?\.?\s+(the )?(city|county|state|authority|district|board|department|denver|phoenix|oakland|seattle|boston|milwaukee|pittsburgh|columbus|san jos|alameda|king)\b", 2),
        (r"\blegal counsel\b.{0,80}\b(litigation|case)\b|\bclaims? against\b|\bliability claims?\b", 2),
    ],
    "labor": [
        (r"\bcollective bargaining\b|\blabor (agreement|contract|negotiat\w+)|\bunion contract\b", 3),
        (r"(?:(?-i:\bMOUs?\b)|\bmemorand(?:um|a) of (understanding|agreement))\b.{0,160}\b(association|union|local \d+|employees|police officers|firefighters|IAFF|SEIU|IBEW|IFPTE|CMEA|AFSCME|teamsters|bargaining|unrepresented)", 3),
        (r"(?-i:\bMOUs?\b)|\bmemorand(um|a) of (understanding|agreement)\b", 1),
        (r"\bbargaining unit\b|\bemployee (association|organization)\b|\blabor negotiators?\b", 2),
        (r"\b(wage|salary|compensation) (increase|adjustment|agreement)s?\b|\bcost.of.living\b|(?-i:\bCOLA\b)", 2),
        (r"\b(police|fire|firefighters?|teachers?|AFSCME|SEIU|IBEW|Teamsters?|local \d+)\b.{0,60}\b(agreement|contract|MOU)\b", 1.5),
    ],
    "utility_rates": [
        (r"\b(rate|rates|fee|fees|charges?|tariff)\b.{0,40}\b(increase|adjustment|change|schedule)s?\b", 1.5),
        (r"\b(water|sewer|sewerage|wastewater|stormwater|electric|power|solid waste|garbage|recycling|drainage|transit|fare)( \w+){0,3} (?<!interest )(?<!market )(rates?|tariffs?|fares?)\b(?! (loan )?fund)", 2.5),
        (r"\butility (rate|rates|charges|fees)\b|\brates? (ordinance|case|study)\b|\bcost of service\b", 2.5),
    ],
    "emergency": [
        (r"\bemergency (appropriation|funding|spending|expenditure|budget)s?\b", 3),
        (r"\bemergency (ordinance|declaration|measure)s?\b", 1),
        (r"\b(declar\w+|ratif\w+|extend\w*|renew\w*) (of )?(a |the )?(local |state of )?emergency\b|\bstate of emergency\b", 1),
        (r"\bdisaster (declaration|relief|recovery)\b", 1.5),
        (r"\bfema\b|\bunanticipated (expense|cost|revenue)s?\b", 1),
        (r"\bemergency\b", 0.5),
    ],
}

# Items that are pure procedure; never flagged.
PROCEDURAL = re.compile(
    r"^\s*(call to order|roll call|pledge of allegiance|invocation|adjourn\w*|public comment|"
    r"approval of (the )?(agenda|minutes)|minutes|presentation of|announcements?|opening ceremonies|"
    r"agenda review|open forum|general public comment|the .{0,60}meeting .{0,60}(cancel+ed|rescheduled))",
    re.I,
)
CANCELLED = re.compile(r"\b(cancel+ed|no meeting|not be held)\b", re.I)

# Closed-session boilerplate such as "Conference with legal counsel - anticipated litigation" has no
# amount or case. It is detected so reports can down-weight it.
BOILERPLATE_LITIGATION = re.compile(
    r"(conference with legal counsel|closed session|executive session).{0,300}(anticipated|existing|pending|potential|actual) litigation"
    r"|(closed session|executive session).{0,400}(city attorney|legal counsel|attorney)"
    r"|legal (services|document)\b.{0,80}\blitigation|\blitigation\b.{0,80}\blegal (services|document)", re.I)

MONEY = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)\s*(billion|million|bn|mm|m|b|k|thousand)?\b", re.I)


def dollars(text, first=False):
    """Largest dollar amount in the text, in dollars (None if none). first=True returns the first one instead."""
    best = None
    for m in MONEY.finditer(text or ""):
        try:
            v = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        u = (m.group(2) or "").lower()
        v *= {"billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "mm": 1e6, "m": 1e6,
              "thousand": 1e3, "k": 1e3}.get(u, 1)
        if first:
            return v
        best = v if best is None else max(best, v)
    return best


_COMPILED = {c: [(re.compile(p, re.I), w, p) for p, w in rs] for c, rs in RULES.items()}


def score(text):
    """Return {category: (score, [matched patterns])} for categories with any match."""
    if not text or PROCEDURAL.search(text) or CANCELLED.search(text[:200]):
        return {}
    amt = dollars(text)
    out = {}
    for cat, rules in _COMPILED.items():
        hits = [(w, p) for rx, w, p in rules if rx.search(text)]
        if not hits:
            continue
        s = sum(w for w, _ in hits)
        if amt and amt >= 1_000_000:
            s += 1.0
        if cat == "litigation" and BOILERPLATE_LITIGATION.search(text) and not amt:
            s -= 3.0
        out[cat] = (round(s, 2), [p for _, p in hits])
    return out


def classify(text):
    """Flagged categories (score >= THRESHOLD), as {category: score}."""
    return {c: s for c, (s, _) in score(text).items() if s >= THRESHOLD}
