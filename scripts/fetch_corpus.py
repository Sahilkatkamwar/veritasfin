"""Reproducible corpus downloader for Financial Document RAG.

Downloads 15 real public financial & regulatory documents:
- 6 RBI Circulars & Directions (including RAAI Guidance on Responsible AI)
- 5 SEBI Regulatory Circular PDFs (BRSR Core ESG, CRAs, AMCs, MII BCP/DR, EGR)
- 4 RBI Annual Report 2025-26 Chapters (Monetary Policy, Credit Delivery,
  Regulation & Financial Stability, Reserve Bank's Balance Sheet & Accounts)

Writes raw files to data/raw/, verifies extractability, and generates
data/corpus_manifest.json and data/secondary_feed.json.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
import sys
from bs4 import BeautifulSoup
import httpx
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
MANIFEST_PATH = ROOT / "data" / "corpus_manifest.json"
SECONDARY_FEED_PATH = ROOT / "data" / "secondary_feed.json"

DOCUMENTS = [
    # --- RBI Circulars & Master Directions (HTML official pages -> clean text) ---
    {
        "doc_id": "rbi-raai-guidance-2026",
        "filename": "rbi_raai_guidance_2026.txt",
        "format": "rbi_html",
        "title": "RBI Guidance on Responsible Adoption of Artificial Intelligence (RAAI) in the Financial Sector, 2026",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "RBI Circular",
        "circular_number": "RBI/2026-27/327",
        "published_date": "2026-12-10",
        "source_url": "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13782&Mode=0",
    },
    {
        "doc_id": "rbi-nri-debt-2026",
        "filename": "rbi_non_resident_debt_directions_2026.txt",
        "format": "rbi_html",
        "title": "RBI (Non-resident Investment in Debt Instruments) Directions, 2026",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "RBI Circular",
        "circular_number": "RBI/FMRD/2026-27/481",
        "published_date": "2026-12-08",
        "source_url": "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13779&Mode=0",
    },
    {
        "doc_id": "rbi-branch-auth-2026",
        "filename": "rbi_commercial_banks_branch_auth_2026.txt",
        "format": "rbi_html",
        "title": "RBI (Commercial Banks – Branch Authorisation) Amendment Directions, 2026",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "RBI Circular",
        "circular_number": "RBI/2026-27/332",
        "published_date": "2026-12-15",
        "source_url": "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13787&Mode=0",
    },
    {
        "doc_id": "rbi-ferr-fx-2026",
        "filename": "rbi_fx_risk_reserve_amendment_2026.txt",
        "format": "rbi_html",
        "title": "RBI Risk Management and Inter-Bank Dealings – Foreign Exchange Risk Reserve (FERR) Amendment",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "RBI Circular",
        "circular_number": "RBI/2026-27/320",
        "published_date": "2026-12-02",
        "source_url": "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13773&Mode=0",
    },
    {
        "doc_id": "rbi-universal-bank-licensing-2026",
        "filename": "rbi_universal_banks_licensing_2026.txt",
        "format": "rbi_html",
        "title": "RBI (Universal Banks – Licensing) Amendment Guidelines, 2026",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "RBI Circular",
        "circular_number": "RBI/DOR/2026-27/321",
        "published_date": "2026-12-03",
        "source_url": "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13774&Mode=0",
    },
    {
        "doc_id": "rbi-laf-rates-2026",
        "filename": "rbi_laf_policy_rates_2026.txt",
        "format": "rbi_html",
        "title": "RBI Liquidity Adjustment Facility (LAF) – Change in Policy Repo & Standing Facility Rates",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "RBI Circular",
        "circular_number": "RBI/2026-27/322",
        "published_date": "2026-12-04",
        "source_url": "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13775&Mode=0",
    },
    # --- SEBI Regulatory Circulars (Official PDFs) ---
    {
        "doc_id": "sebi-brsr-core-2023",
        "filename": "sebi_brsr_core_esg_2023.pdf",
        "format": "pdf",
        "title": "SEBI Circular – BRSR Core: Framework for Assurance and ESG Disclosures for Value Chain",
        "issuer": "Securities and Exchange Board of India (SEBI)",
        "doc_type": "SEBI Disclosure",
        "circular_number": "SEBI/HO/CFD/CFD-SEC-2/P/CIR/2023/122",
        "published_date": "2023-07-12",
        "source_url": "https://www.sebi.gov.in/sebi_data/attachdocs/jul-2023/1689166456465.pdf",
    },
    {
        "doc_id": "sebi-cra-reporting-2026",
        "filename": "sebi_cra_periodic_reporting_2026.pdf",
        "format": "pdf",
        "title": "SEBI Circular – Review of Periodic Reporting Format for Credit Rating Agencies (CRAs)",
        "issuer": "Securities and Exchange Board of India (SEBI)",
        "doc_type": "SEBI Disclosure",
        "circular_number": "SEBI/HO/DDHS/DDHS-PoD-2/P/CIR/2026/106293",
        "published_date": "2026-12-10",
        "source_url": "https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1797338580778.pdf",
    },
    {
        "doc_id": "sebi-amc-remuneration-2026",
        "filename": "sebi_amc_executive_remuneration_2026.pdf",
        "format": "pdf",
        "title": "SEBI Circular – Rationalisation of Disclosures Relating to Executive Remuneration by AMCs",
        "issuer": "Securities and Exchange Board of India (SEBI)",
        "doc_type": "SEBI Disclosure",
        "circular_number": "SEBI/HO/IMD/IMD-PoD-1/P/CIR/2026/106292",
        "published_date": "2026-12-09",
        "source_url": "https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1797335074571.pdf",
    },
    {
        "doc_id": "sebi-mii-bcp-dr-2026",
        "filename": "sebi_mii_bcp_disaster_recovery_2026.pdf",
        "format": "pdf",
        "title": "SEBI Circular – Strengthening BCP and Disaster Recovery (DR) of Market Infrastructure Institutions",
        "issuer": "Securities and Exchange Board of India (SEBI)",
        "doc_type": "SEBI Disclosure",
        "circular_number": "SEBI/HO/MRD/MRD-PoD-3/P/CIR/2026/83903",
        "published_date": "2026-12-02",
        "source_url": "https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1796295889062.pdf",
    },
    {
        "doc_id": "sebi-egr-vaulting-2026",
        "filename": "sebi_egr_vaulting_sop_2026.pdf",
        "format": "pdf",
        "title": "SEBI Circular – Framework for Electronic Gold Receipts (EGR) and Bullion Vaulting SOP",
        "issuer": "Securities and Exchange Board of India (SEBI)",
        "doc_type": "SEBI Disclosure",
        "circular_number": "SEBI/HO/CDMRD/CDMRD-PoD/P/CIR/2026/106309",
        "published_date": "2026-12-11",
        "source_url": "https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1797421603889.pdf",
    },
    # --- RBI Annual Report 2025-26 Chapters ---
    {
        "doc_id": "rbi-ar-monetary-policy-2026",
        "filename": "rbi_annual_report_monetary_policy_2026.txt",
        "format": "rbi_html",
        "title": "RBI Annual Report 2025-26 – Chapter III: Monetary Policy Operations",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "Annual Report",
        "circular_number": "RBI-AR-2025-26-CH03",
        "published_date": "2026-05-29",
        "source_url": "https://www.rbi.org.in/Scripts/AnnualReportPublications.aspx?Id=1463",
    },
    {
        "doc_id": "rbi-ar-credit-inclusion-2026",
        "filename": "rbi_annual_report_credit_inclusion_2026.txt",
        "format": "rbi_html",
        "title": "RBI Annual Report 2025-26 – Chapter IV: Credit Delivery and Financial Inclusion",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "Annual Report",
        "circular_number": "RBI-AR-2025-26-CH04",
        "published_date": "2026-05-29",
        "source_url": "https://www.rbi.org.in/Scripts/AnnualReportPublications.aspx?Id=1464",
    },
    {
        "doc_id": "rbi-ar-regulation-2026",
        "filename": "rbi_annual_report_regulation_supervision_2026.txt",
        "format": "rbi_html",
        "title": "RBI Annual Report 2025-26 – Chapter VI: Regulation, Supervision and Financial Stability",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "Annual Report",
        "circular_number": "RBI-AR-2025-26-CH06",
        "published_date": "2026-05-29",
        "source_url": "https://www.rbi.org.in/Scripts/AnnualReportPublications.aspx?Id=1466",
    },
    {
        "doc_id": "rbi-ar-accounts-2026",
        "filename": "rbi_annual_report_annual_accounts_2026.txt",
        "format": "rbi_html",
        "title": "RBI Annual Report 2025-26 – Chapter XII: The Reserve Bank's Accounts (Balance Sheet & Income)",
        "issuer": "Reserve Bank of India (RBI)",
        "doc_type": "Annual Report",
        "circular_number": "RBI-AR-2025-26-CH12",
        "published_date": "2026-05-29",
        "source_url": "https://www.rbi.org.in/Scripts/AnnualReportPublications.aspx?Id=1472",
    },
]

# Secondary Regulatory Cross-Reference Feed used by the Agent fallback tool
# when primary corpus retrieval has low confidence or misses an external cross-reference.
SECONDARY_FEED = [
    {
        "ref_id": "EXT-BASEL-LCR-01",
        "source": "BCBS / RBI Liquidity Coverage Ratio (LCR) Standard",
        "title": "Basel III Liquidity Coverage Ratio (LCR) Minimum Requirement",
        "content": (
            "Under the Basel III Liquidity Coverage Ratio (LCR) framework implemented by RBI, scheduled "
            "commercial banks must maintain a minimum LCR of 100% on an ongoing basis. LCR is defined as "
            "the stock of unencumbered High-Quality Liquid Assets (HQLA) divided by total net cash outflows "
            "over a 30-calendar-day stress period."
        ),
        "url": "https://www.rbi.org.in/Scripts/BS_ViewMasterDirections.aspx",
    },
    {
        "ref_id": "EXT-SEBI-LODR-30",
        "source": "SEBI (LODR) Regulations Cross-Reference",
        "title": "Regulation 30 Material Event Disclosure Timelines",
        "content": (
            "Under Regulation 30 of SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015, "
            "listed entities must disclose board-approved material decisions within 30 minutes of closure of "
            "the board meeting, internal material events within 12 hours, and external events within 24 hours."
        ),
        "url": "https://www.sebi.gov.in/",
    },
    {
        "ref_id": "EXT-RBI-DIGITAL-LENDING",
        "source": "RBI Digital Lending Directions Cross-Reference",
        "title": "Direct Disbursal and Key Fact Statement (KFS) Mandate",
        "content": (
            "RBI Digital Lending Directions mandate that all loan disbursals and repayments occur directly "
            "between the borrower's bank account and the Regulated Entity (RE) without any Lending Service "
            "Provider (LSP) pass-through pool account. A standardized Key Fact Statement (KFS) stating the "
            "Annual Percentage Rate (APR) must be provided prior to loan contract execution."
        ),
        "url": "https://www.rbi.org.in/",
    },
    {
        "ref_id": "EXT-NBFC-SBR-LAYERS",
        "source": "RBI Scale Based Regulation (SBR) Reference",
        "title": "Four-Layer Regulatory Structure for NBFCs",
        "content": (
            "RBI Scale Based Regulation (SBR) categorizes Non-Banking Financial Companies into four layers: "
            "Base Layer (NBFC-BL, asset size below Rs 1,000 crore), Middle Layer (NBFC-ML, asset size Rs 1,000 "
            "crore and above and deposit-taking NBFCs), Upper Layer (NBFC-UL, specifically identified "
            "systemically important NBFCs), and Top Layer (NBFC-TL, empty unless systemic risk escalates)."
        ),
        "url": "https://www.rbi.org.in/",
    },
]


def extract_rbi_html_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find(id="doublescroll") or soup.find("table", class_="tablebg") or soup.body
    if main is None:
        return ""
    for tag in main(["script", "style", "noscript"]):
        tag.decompose()
    lines = []
    for raw_line in main.get_text("\n", strip=True).splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line or line in {"(", ")", "kb", "|"}:
            continue
        if re.fullmatch(r"\(?\d+\s*kb\)?", line, re.I):
            continue
        lines.append(line)
    return "\n".join(lines)


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    manifest: list[dict] = []

    with httpx.Client(headers=headers, timeout=60.0, follow_redirects=True) as client:
        for doc in DOCUMENTS:
            dest = RAW_DIR / doc["filename"]
            fmt = doc["format"]
            if not dest.exists() or dest.stat().st_size < 400:
                print(f"Fetching {doc['doc_id']} ...")
                resp = client.get(doc["source_url"])
                resp.raise_for_status()
                if fmt == "rbi_html":
                    cleaned = extract_rbi_html_text(resp.text)
                    dest.write_text(cleaned, encoding="utf-8")
                else:
                    if not resp.content.startswith(b"%PDF"):
                        raise ValueError(f"Expected PDF for {doc['doc_id']}, got {resp.content[:40]!r}")
                    dest.write_bytes(resp.content)
            else:
                print(f"Cached: {doc['filename']}")

            raw_bytes = dest.read_bytes()
            sha256 = hashlib.sha256(raw_bytes).hexdigest()

            if fmt == "pdf":
                reader = PdfReader(str(dest))
                pages = len(reader.pages)
                chars = sum(len((p.extract_text() or "").strip()) for p in reader.pages)
            else:
                text = dest.read_text(encoding="utf-8")
                chars = len(text)
                pages = max(1, (chars // 3200) + 1)

            print(f"  -> {doc['filename']}: {pages} pages, {chars:,} chars, sha256={sha256[:12]}")
            manifest.append(
                {
                    "doc_id": doc["doc_id"],
                    "title": doc["title"],
                    "issuer": doc["issuer"],
                    "doc_type": doc["doc_type"],
                    "circular_number": doc["circular_number"],
                    "published_date": doc["published_date"],
                    "source_url": doc["source_url"],
                    "file_path": f"data/raw/{doc['filename']}",
                    "size_bytes": len(raw_bytes),
                    "sha256": sha256,
                    "page_count": pages,
                    "extracted_chars": chars,
                }
            )

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    SECONDARY_FEED_PATH.write_text(json.dumps(SECONDARY_FEED, indent=2), encoding="utf-8")
    print(f"\nSuccess: {len(manifest)} real financial documents saved to {RAW_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
