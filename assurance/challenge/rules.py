"""Compute cents from public inputs only and show the arithmetic to the reviewer."""

RULES = {
    "Parking": "The first 15 minutes are free. Charge the stated rate for every started 15-minute period after that, including a partial period.",
    "Utilities": "Charge the first 50 units at 7 cents each, units 51 through 100 at 11 cents each and any further units at 17 cents each. Add the three charges.",
    "Promotion": "Sort prices highest first. In that order, every third item is free. Pay for the others at full price.",
    "Late fees": "Day 1 is Monday, day 7 is Sunday and weekdays repeat every 7 days. Charge the daily rate on weekdays strictly after the due day through and including the return day. Exclude weekends and the one closure day.",
}


def calculate(family, inputs):
    """Separate implementation. Neither the generated outcomes nor any label enter here."""
    if family == "Parking":
        minutes, rate = inputs["minutes"], inputs["rate"]
        billable = max(0, minutes - 15)
        whole, extra = divmod(billable, 15)
        periods = whole + int(extra > 0)
        charge = rate * periods
        return charge, [
            f"{minutes} minutes less up to 15 free leaves {billable} billable minutes.",
            f"{whole} whole periods and {extra} extra minutes count as {periods} started periods.",
            f"{periods} × {rate} = {charge} cents.",
        ]
    if family == "Utilities":
        units = inputs["units"]
        low = min(50, units)
        middle = min(50, units - low)
        high = units - low - middle
        parts = [low * 7, middle * 11, high * 17]
        return sum(parts), [
            f"{units} units split across the tiers as {low} + {middle} + {high}.",
            f"Tier charges are {low} × 7 = {parts[0]}, {middle} × 11 = {parts[1]} and {high} × 17 = {parts[2]} cents.",
            f"{parts[0]} + {parts[1]} + {parts[2]} = {sum(parts)} cents.",
        ]
    if family == "Promotion":
        prices = sorted(inputs["prices"], reverse=True)
        waived = prices[2::3]
        due = sum(prices) - sum(waived)
        return due, [
            "Prices from highest to lowest in cents · " + ", ".join(map(str, prices)),
            "Every third item is free. Deduct "
            + (" + ".join(map(str, waived)) or "0")
            + f" = {sum(waived)} cents.",
            f"{sum(prices)} − {sum(waived)} = {due} cents.",
        ]
    if family == "Late fees":
        due, end = inputs["due"], inputs["returned"]
        closed, rate = inputs["closed"], inputs["rate"]
        days = [i for i in range(due + 1, end + 1) if (i - 1) % 7 < 5 and i != closed]
        return len(days) * rate, [
            f"Count days {due + 1} through {end}, including the return day.",
            f"Exclude weekends and day {closed}. Billable days · "
            + (", ".join(map(str, days)) or "none"),
            f"{len(days)} × {rate} = {len(days) * rate} cents.",
        ]
    raise ValueError("Unregistered business rule")
