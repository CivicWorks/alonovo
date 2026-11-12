"""Peer groups for sector-relative grading (GHG emissions).

Company.sector mixes the 11 GICS sectors with older ad-hoc labels
("Technology", "Food Manufacturing", "Beverages", "Banking", ...). Grading
within those labels compares companies against the wrong peers or against
one or two others (Coca-Cola vs PepsiCo only). peer_sector() maps every
company to a GICS sector for grading. It does not change Company.sector,
so the sector filter and labels on the site are unaffected, and importers
that overwrite Company.sector can't undo it.
"""

GICS_SECTORS = {
    'Communication Services', 'Consumer Discretionary', 'Consumer Staples',
    'Energy', 'Financials', 'Health Care', 'Industrials',
    'Information Technology', 'Materials', 'Real Estate', 'Utilities',
}

# Ad-hoc label -> GICS sector, where the whole label maps one way.
LABEL_TO_GICS = {
    'Consumer Goods': 'Consumer Staples',          # household and personal products
    'Food Manufacturing': 'Consumer Staples',
    'Beverages': 'Consumer Staples',
    'Technology': 'Information Technology',
    'Retail': 'Consumer Discretionary',
    'Restaurants': 'Consumer Discretionary',
    'Apparel': 'Consumer Discretionary',
    'Automotive': 'Consumer Discretionary',
    'Hospitality': 'Consumer Discretionary',
    'Retail/Technology': 'Consumer Discretionary',  # Amazon
    'Banking': 'Financials',
    'Conglomerate': 'Financials',                  # Berkshire Hathaway
    'Telecommunications': 'Communication Services',
    'Telecommunications/Media': 'Communication Services',
    'Entertainment': 'Communication Services',
    'Oil & Gas': 'Energy',
    'Chemicals': 'Materials',
    'Manufacturing': 'Industrials',
    'Logistics': 'Industrials',
    'Airlines': 'Industrials',
    'Defense': 'Industrials',
    'Services': 'Industrials',
    'Private Prisons': 'Industrials',
}

# Companies whose ad-hoc label covers several GICS sectors (by Company.name).
COMPANY_TO_GICS = {
    # "Technology"
    'Alphabet (Google)': 'Communication Services',
    'Meta Platforms': 'Communication Services',
    'Nintendo': 'Communication Services',
    'Valve Corporation': 'Communication Services',
    'Roku': 'Communication Services',
    'Expedia': 'Consumer Discretionary',
    'Sony Group': 'Consumer Discretionary',
    'LG Electronics': 'Consumer Discretionary',
    'Hisense': 'Consumer Discretionary',
    'TCL Electronics': 'Consumer Discretionary',
    'Bose': 'Consumer Discretionary',
    'Sonos': 'Consumer Discretionary',
    'Signify': 'Industrials',
    # "Retail": grocers and big-box food retail are Consumer Staples
    'Costco': 'Consumer Staples',
    'Kroger': 'Consumer Staples',
    'Walmart': 'Consumer Staples',
    'Target': 'Consumer Staples',
    'Tesco': 'Consumer Staples',
    'Waitrose': 'Consumer Staples',
    "Raley's": 'Consumer Staples',
    'Sprouts Farmers Market': 'Consumer Staples',
    'Marks & Spencer': 'Consumer Staples',
    'CVS Health': 'Health Care',
    # "Manufacturing"
    'Ecolab': 'Materials',
    'Smith & Wesson': 'Consumer Discretionary',
    'Sturm Ruger': 'Consumer Discretionary',
    'Vista Outdoor': 'Consumer Discretionary',
    # no sector
    'EPAM Systems': 'Information Technology',
}


def peer_sector(company, fallback=''):
    """GICS sector to grade `company` against; `fallback` if it has none."""
    if company.name in COMPANY_TO_GICS:
        return COMPANY_TO_GICS[company.name]
    sector = (company.sector or '').strip()
    if sector in GICS_SECTORS:
        return sector
    if sector in LABEL_TO_GICS:
        return LABEL_TO_GICS[sector]
    return sector or fallback or 'Unknown'
