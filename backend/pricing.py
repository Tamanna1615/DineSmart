"""
pricing.py — Single source of truth for reservation pricing.

Rules:
- Each table type has a FLAT price regardless of party size.
- Party size is capped at the table's max capacity (enforced by the booking routes).
- Extras (seating preference, occasion) are charged per table, not per person.
- Bulk discounts apply when booking multiple tables.
- Promo codes give a percentage off the base cost (after bulk discount).
"""

# Flat price per table (INR) — no per-person multiplier
TABLE_PRICES: dict[str, int] = {
    'intimate': 500,
    'small':    800,
    'family':  1200,
    'large':   2000,
    'banquet': 4000,
}

# Max allowed guests per single table
TABLE_CAPACITY: dict[str, int] = {
    'intimate': 2,
    'small':    4,
    'family':   6,
    'large':   10,
    'banquet': 20,
}

SEATING_PREMIUMS: dict[str, int] = {
    'indoor':  0,
    'outdoor': 50,
    'window':  100,
    'private': 150,
}

OCCASION_COSTS: dict[str, int] = {
    'none':        0,
    'birthday':    500,
    'anniversary': 700,
    'corporate':  1000,
}

PROMO_CODES: dict[str, float] = {
    'FIRST10': 0.10,
    'BULK20':  0.20,
    'VIP25':   0.25,
}


def calc_reservation_cost(
    table_type: str,
    table_quantity: int = 1,
    seating_preference: str = 'indoor',
    occasion_type: str = 'none',
    discount_code: str | None = None,
) -> dict:
    """
    Calculate reservation cost.  party_size is no longer an input — the flat
    table price already covers any party up to TABLE_CAPACITY[table_type].

    Returns a dict with: base_cost, extras_cost, bulk_discount, promo_discount, total_cost
    """
    tt  = (table_type or 'small').lower()
    qty = max(1, int(table_quantity or 1))
    dc  = (discount_code or '').upper().strip()

    base_unit  = TABLE_PRICES.get(tt, 800)
    base_cost  = base_unit * qty

    seat_extra = SEATING_PREMIUMS.get((seating_preference or 'indoor').lower(), 0)
    occ_extra  = OCCASION_COSTS.get((occasion_type or 'none').lower(), 0)
    extras_cost = (seat_extra + occ_extra) * qty

    bulk_discount = 0
    if qty >= 3:
        bulk_discount = base_cost * 0.15
    elif qty >= 2:
        bulk_discount = base_cost * 0.10

    promo_discount = 0
    if dc and dc in PROMO_CODES:
        promo_discount = (base_cost - bulk_discount) * PROMO_CODES[dc]

    total_cost = round(base_cost - bulk_discount - promo_discount + extras_cost, 2)

    return {
        'base_cost':      round(base_cost, 2),
        'extras_cost':    round(extras_cost, 2),
        'bulk_discount':  round(bulk_discount, 2),
        'promo_discount': round(promo_discount, 2),
        'total_cost':     total_cost,
    }
