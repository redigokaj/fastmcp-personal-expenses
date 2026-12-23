"""Twelve months of fictional household expenses, ending today."""

import random
from datetime import date, timedelta

# (date, merchant, category, description, amount_cents, payment_method)
ExpenseRow = tuple[str, str, str, str, int, str]

# (day of month, merchant, category, description, cents, +/- variation, payment method)
MONTHLY = [
    (1, "Greenfield International School", "Kids School", "Monthly tuition, two children", 64000, 0, "Bank transfer"),
    (3, "Northlight Energy", "Utilities", "Electricity bill", 9200, 2600, "Direct debit"),
    (4, "ClearSpring Water", "Utilities", "Water bill", 3400, 700, "Direct debit"),
    (5, "FibreFast", "Utilities", "Home internet", 3990, 0, "Direct debit"),
    (6, "Telmo Mobile", "Phone Plan", "Family mobile plan", 5500, 0, "Direct debit"),
    (8, "SafeDrive Insurance", "Car Insurance", "Monthly car insurance premium", 7850, 0, "Direct debit"),
    (12, "Streambox", "Subscriptions", "Video streaming", 1399, 0, "Credit card"),
    (15, "Pulse Gym", "Health", "Gym membership", 4500, 0, "Credit card"),
]

# (days before today, merchant, category, description, cents, payment method)
ONE_OFF = [
    (300, "TechHaus", "Electronics", "Laptop, 14-inch, 32 GB RAM", 189900, "Credit card"),
    (298, "TechHaus", "Electronics", "Laptop sleeve and USB-C dock", 14900, "Credit card"),
    (142, "Mobile World", "Electronics", "Mobile phone, 256 GB", 89900, "Credit card"),
    (141, "Mobile World", "Electronics", "Phone case and screen protector", 4500, "Debit card"),
    (255, "AutoCare Garage", "Car Maintenance", "Annual service and oil change", 28500, "Debit card"),
    (60, "AutoCare Garage", "Car Maintenance", "Set of four winter tyres", 46000, "Credit card"),
    (175, "Blue Coast Hotel", "Travel", "Family holiday, seven nights", 124000, "Credit card"),
    (190, "SkyJet Airlines", "Travel", "Return flights for four", 68000, "Credit card"),
    (110, "Paper & Pencil", "Kids School", "School supplies and backpacks", 16800, "Debit card"),
    (105, "Greenfield International School", "Kids School", "School uniforms", 21500, "Debit card"),
    (45, "Greenfield International School", "Kids School", "Science museum field trip", 5000, "Bank transfer"),
    (80, "Bright Smile Dental", "Health", "Dental check-up and cleaning", 9500, "Debit card"),
]

# (merchant, category, description, min cents, max cents, times per month, payment method)
FREQUENT = [
    ("FreshMart", "Groceries", "Weekly groceries", 7500, 16500, 4, "Debit card"),
    ("Corner Bakery", "Groceries", "Bread and pastries", 600, 1800, 2, "Cash"),
    ("PetroGo", "Fuel", "Fuel", 4800, 7600, 2, "Debit card"),
    ("Trattoria Luna", "Dining", "Family dinner", 4200, 9500, 1, "Credit card"),
    ("Daily Grind", "Dining", "Coffee", 350, 950, 3, "Credit card"),
]


def generate_expenses(today: date) -> list[ExpenseRow]:
    rng = random.Random(42)
    rows: list[ExpenseRow] = []

    year, month = today.year, today.month
    for _ in range(12):
        for day, merchant, category, desc, cents, spread, method in MONTHLY:
            amount = cents + (rng.randint(-spread, spread) if spread else 0)
            rows.append((date(year, month, day).isoformat(), merchant, category, desc, amount, method))
        for merchant, category, desc, low, high, times, method in FREQUENT:
            for _ in range(times):
                when = date(year, month, rng.randint(1, 28))
                rows.append((when.isoformat(), merchant, category, desc, rng.randint(low, high), method))
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)

    for days_ago, merchant, category, desc, cents, method in ONE_OFF:
        when = today - timedelta(days=days_ago)
        rows.append((when.isoformat(), merchant, category, desc, cents, method))

    # The current month is only part-way through, so drop anything still in the future.
    return sorted(r for r in rows if r[0] <= today.isoformat())
