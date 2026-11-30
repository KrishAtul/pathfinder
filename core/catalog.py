"""Shared display catalogue: which line icon stands for each field and country.

Explore and Programmes both read this, so a field or country looks the same
everywhere. Icons are Lucide SVGs in assets/icons/ (see core.theme.icon).
"""

FIELD_ICONS = {
    "ai-ml": "brain",
    "data-science": "chart-column",
    "cybersecurity": "shield-check",
    "cloud-devops": "cloud",
    "iot-embedded": "cpu",
    "software-engineering": "code-xml",
}

# The countries the Programmes page offers, in display order. Must match
# "countries" in data/programmes.json.
COUNTRY_ICONS = {
    "India": "landmark",
    "Germany": "castle",
    "Ireland": "clover",
    "Sweden": "snowflake",
}


def field_icon(slug: str) -> str:
    """The icon for a field slug; 'layers' for one not listed."""
    return FIELD_ICONS.get(slug, "layers")


def country_icon(country: str) -> str:
    """The icon for a country; 'map' for one not listed."""
    return COUNTRY_ICONS.get(country, "map")
