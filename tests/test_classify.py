import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from classify import classify, dollars
import pytest


@pytest.mark.parametrize("text,cat", [
    ("An ordinance authorizing the issuance of $250 million Water Revenue Refunding Bonds, Series 2026", "debt"),
    ("Resolution approving issuance of general obligation bonds to fund street repairs", "debt"),
    ("Authorize tax and revenue anticipation notes for FY2027 cash flow", "debt"),
    ("Report on the unfunded actuarial liability of the Police and Fire Retirement System", "pension_opeb"),
    ("Update on OPEB trust funding", "pension_opeb"),
    ("Briefing on the General Fund budget deficit and projected $120 million shortfall", "budget_stress"),
    ("Authorizing use of rainy day reserves to balance the budget", "budget_stress"),
    ("Moody's downgrades the City's general obligation rating", "ratings"),
    ("Receive a report on the City's credit rating from S&P and Fitch", "ratings"),
    ("Approve settlement of Smith v. City of Oakland for $4.2 million", "litigation"),
    ("Approve a memorandum of understanding with the firefighters bargaining unit", "labor"),
    ("Ratify the collective bargaining agreement with Local 21", "labor"),
    ("Ordinance adjusting water rates and sewer rates for 2027", "utility_rates"),
    ("Emergency appropriation of $3 million for storm damage", "emergency"),
])
def test_flags(text, cat):
    assert cat in classify(text)


@pytest.mark.parametrize("text", [
    "Call to order",
    "Approval of the minutes of the previous meeting",
    "The Council Briefing meeting scheduled for November 9, 2026, has been cancelled.",
    "Proclamation recognizing National Library Week",
    "Appointment of Jane Doe to the Parks Advisory Board",
    "Approve a contract for street tree trimming services",
])
def test_not_flagged(text):
    assert classify(text) == {}


def test_boilerplate_closed_session_litigation_below_threshold():
    t = "Closed session: conference with legal counsel regarding anticipated litigation"
    assert "litigation" not in classify(t)


def test_dollar_bonus_pushes_over_threshold():
    assert "debt" not in classify("Report on general obligation bonds")
    assert "debt" in classify("Report on $50 million general obligation bonds")


def test_dollars_parser():
    assert dollars("approve $1,250,000 contract") == 1_250_000
    assert dollars("$4.2 million settlement and $300,000 fee") == 4_200_000
    assert dollars("a $1.5 billion plan") == 1_500_000_000
    assert dollars("no money") is None


def test_multiple_categories():
    c = classify("Pension obligation bonds refunding to address the unfunded liability")
    assert "debt" in c and "pension_opeb" in c


def test_mou_requires_labor_context():
    assert "labor" in classify("MOU Between The City And The IAFF, CMEA, IBEW, And SEIU")
    assert "labor" not in classify("County Medi-Cal Administrative Activities Memoranda Of Understanding")


def test_executive_session_boilerplate():
    assert "litigation" not in classify("Executive Session on Pending, Potential, or Actual Litigation*")


def test_emergency_ordinance_alone_not_fiscal():
    assert "emergency" not in classify("Adopt An Emergency Ordinance Amending The Fire Code")


def test_funding_source_parenthetical_not_debt():
    assert "debt" not in classify("Valley Youth Theatre - Construction Manager at Risk Services (General Obligation Bond) (Ordinance S-52952)")
    assert "debt" not in classify("Construction contract; transfer within the Streets and Highways Bond Fund")


def test_upgrade_is_not_a_rating_action():
    assert "ratings" not in classify("Software Upgrade and Maintenance Agreement Extension")
    assert "ratings" in classify("Fitch assigns rating upgrade to the City's bonds")


def test_name_with_initial_v_is_not_a_case():
    assert "litigation" not in classify("Appointment of Gabriel V. Navarro as member, Community Involvement Commission")
    assert "litigation" in classify("Settlement of Claim(s) Johnson v. City of Phoenix")


def test_gap_alone_is_not_budget_stress():
    assert "budget_stress" not in classify("Order for a hearing to discuss the opportunity gap for young women")
    assert "budget_stress" in classify("Briefing on the structural budget gap")


def test_acronyms_are_case_sensitive():
    assert "debt" not in classify("Reappointment of Jennifer Tran as member, Seattle Women's Commission")
    assert "debt" not in classify("Master Purchase Order with Trans-West for fleet trailers")
    assert "debt" in classify("Authorizing TRANs in an amount not to exceed $200,000,000")


def test_utility_rate_needs_adjacent_rate_word():
    assert "utility_rates" not in classify("Director of Columbus Water and Power to enter into a construction contract for the Water Line Improvements project at a fixed rate")
    assert "utility_rates" in classify("Sewer Rate Setting Audit Report")
    assert "utility_rates" in classify("To enact new electric service rates for the year beginning January 1, 2027")


def test_rate_fund_names_are_not_rate_actions():
    assert "utility_rates" not in classify("appropriate funds within the Water - Fresh Water Market Rate Fund")
