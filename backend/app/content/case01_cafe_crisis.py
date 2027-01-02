"""Case 1: Café Crisis. More visitors, less profit."""

import random
from datetime import date

from ..money import inr
from .build import (
    choice, col, dataset, days, evidence, metric, numeric, option, pick, rule, total, var,
)

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
VISITORS = [150, 156, 166, 178, 187, 195]             # average per day
DISCOUNT = [0.02, 0.02, 0.08, 0.13, 0.15, 0.17]       # share of menu price given away on drinks and combos
# item: (menu price, ingredient cost in January, cost growth by month, units per 100 bills by month)
ITEMS = {
    "Filter Coffee": (60, 16, [1, 1, 1.10, 1.16, 1.16, 1.18], [46, 45, 43, 41, 39, 38]),
    "Masala Chai": (40, 11, [1, 1, 1.12, 1.20, 1.20, 1.22], [40, 39, 38, 36, 35, 34]),
    "Cappuccino": (120, 46, [1, 1, 1.14, 1.22, 1.24, 1.26], [28, 28, 30, 31, 32, 33]),
    "Veg Sandwich": (130, 62, [1, 1, 1.02, 1.04, 1.05, 1.06], [22, 22, 20, 18, 17, 16]),
    "Paneer Wrap": (170, 98, [1, 1, 1.06, 1.10, 1.12, 1.13], [12, 12, 13, 14, 15, 15]),
    "Chocolate Brownie": (110, 66, [1, 1, 1.05, 1.08, 1.10, 1.12], [10, 11, 14, 17, 19, 21]),
}
OVERHEADS = {
    "Rent": [72000] * 6,
    "Salaries": [90000, 90000, 90000, 92000, 92000, 92000],
    "Utilities": [17200, 16900, 18100, 19400, 20600, 20100],
    "Other": [9100, 8700, 9400, 9000, 9600, 9300],
}

rng = random.Random(101)
sales, footfall = [], []
for day in days(date(2026, 1, 1), date(2026, 6, 30)):
    m = day.month - 1
    weekend = 1.18 if day.weekday() >= 5 else 0.93
    visitors = round(VISITORS[m] * weekend * (0.94 + 0.12 * rng.random()))
    bills = round(visitors * (0.80 + 0.03 * rng.random()))
    footfall.append({"date": day.isoformat(), "month": MONTHS[m], "visitors": visitors, "bills": bills})
    for item, (price, unit_cost, growth, per_100) in ITEMS.items():
        units = round(bills * per_100[m] / 100 * (0.88 + 0.24 * rng.random()))
        gross = units * price
        discount = round(gross * DISCOUNT[m] * (0.5 if item == "Veg Sandwich" else 1))
        sales.append({"date": day.isoformat(), "month": MONTHS[m], "item": item, "units": units,
                      "gross_sales": gross, "discount": discount, "net_sales": gross - discount,
                      "ingredient_cost": round(units * unit_cost * growth[m])})
overheads = [{"month": month, "cost_type": kind, "amount": amounts[i]}
             for i, month in enumerate(MONTHS) for kind, amounts in OVERHEADS.items()]


def month_profit(month: str) -> int:
    return (total(sales, "net_sales", month=month) - total(sales, "ingredient_cost", month=month)
            - total(overheads, "amount", month=month))


revenue = total(sales, "net_sales", month="Jun")
cost = total(sales, "ingredient_cost", month="Jun") + total(overheads, "amount", month="Jun")
visitors = round(total(footfall, "visitors", month="Jun") / 30)

CASE = {
    "title": "Café Crisis",
    "domain": "Profitability analysis",
    "difficulty": "EASY",
    "scenario": """
Bean Street is a neighbourhood café that opened four years ago beside a college and a small office park. It sells coffee, chai, sandwiches, wraps and brownies, and it has never been busier. In the last six months the queue has started to reach the door at lunchtime.

The owner, Meera, expected a good half year. Instead the accountant's June statement shows the smallest monthly profit since the café opened. Meera has asked you to find out why, and to recommend a plan for July with a budget of ₹60,000.

You have the café's sales, overheads and footfall for January to June 2026, along with a folder of notices and memos.
""".strip(),
    "problem_statement": "Monthly profit is falling even though more customers visit every month.",
    "story": {
        "client": "Meera",
        "client_role": "Owner, Bean Street Café",
        "opening": "You should see the queue at lunch. I hired a cousin to help carry the trays! So please explain to me why "
                   "my accountant looks like somebody died. We are busier than ever. Where is the money?",
        "endings": {
            "good": "The accountant smiled at me today. I did not know he could. We still have the queue, and now there is "
                    "something left in the till at closing time. Your first coffee here is free, at full price for everybody else.",
            "mixed": "It is better, thank you, and I can pay the supplier without closing my eyes. But we are not where you "
                     "said we could be. Is there something in those numbers we both walked past?",
            "poor": "We did everything in your plan, and July looks just like June. I think we fixed something that was not "
                    "broken. Could you go through the bills again, one at a time?",
        },
    },
    "datasets": [
        dataset("Daily sales", [
            col("date", "Date", "date"), col("month", "Month", "text"), col("item", "Item", "text"),
            col("units", "Units sold"), col("gross_sales", "Sales at menu price", unit="₹"),
            col("discount", "Discount given", unit="₹"), col("net_sales", "Net sales", unit="₹"),
            col("ingredient_cost", "Ingredient cost", unit="₹"),
        ], sales),
        dataset("Monthly overheads", [
            col("month", "Month", "text"), col("cost_type", "Overhead", "text"), col("amount", "Amount", unit="₹"),
        ], overheads),
        dataset("Footfall log", [
            col("date", "Date", "date"), col("month", "Month", "text"), col("visitors", "Visitors"),
            col("bills", "Bills"),
        ], footfall),
    ],
    "evidence": [
        evidence("Supplier price notice", "Notice", """
From: Nandini Agencies, wholesale supplier
To: Bean Street Café
Date: 24 February 2026

We regret to inform you that our prices will change in two steps because of higher procurement costs.

- From 1 March: milk up 12%, coffee beans up 10%, paneer up 6%.
- From 1 April: a further 7% on milk and 5% on coffee beans.

Customers who sign a twelve-month supply contract will be offered a lower fixed price. Please contact our office to discuss terms.
""", key=True),
        evidence("Discount policy memo", "Memo", """
From: Meera
To: Counter staff
Date: 28 February 2026

Starting 1 March we will offer the "Happy Bean" discount to bring in more students. Give the discount on drinks, wraps and brownies at any time of day. No minimum bill is needed.

You may increase the discount if a customer seems unsure. Let's fill those tables!
""", key=True),
        evidence("Accountant's profit note", "Report", f"""
Monthly profit after ingredients and overheads:

- January: {inr(month_profit('Jan'))}
- March: {inr(month_profit('Mar'))}
- May: {inr(month_profit('May'))}
- June: {inr(month_profit('Jun'))}

Rent has not changed. Salaries rose slightly in April. I would look first at what is left from each bill after ingredients and discounts, and not at the number of bills.
""", key=True),
        evidence("Interview with the counter manager", "Interview notes", """
"It's packed. Most people now ask for the discount before they order. Regulars who used to pay full price for a coffee get it too.

Cappuccinos and brownies fly out. Fewer people buy the plain filter coffee, which is a pity, because it costs us almost nothing to make."
""", key=True),
        evidence("Customer comment cards", "Survey", """
A summary of 64 cards collected in June.

- 41 people like the friendly staff.
- 17 people would like more seats by the window.
- 9 people asked for oat milk.
- 6 people said the music is too loud.
"""),
        evidence("Flyer from a new competitor", "Flyer", """
OPENING SOON: Brew Brothers, 2 km away on Ring Road.

Speciality coffee from ₹180. Free parking. Opening in September 2026.
"""),
    ],
    "challenges": [
        choice("Compare January with June. What happened to the number of visitors and to the average bill value "
               "(net sales ÷ bills)?", [
                   "Visitors fell and the average bill rose",
                   "*Visitors rose and the average bill fell",
                   "Both rose",
                   "Both fell",
               ], "Sum visitors by month in the Footfall log. Then divide net sales by bills for each of the two months.",
               dataset="Footfall log"),
        numeric("What was the average bill value in June? Divide June net sales by the number of June bills.", "₹",
                "sales / bills", {"sales": var("Daily sales", "sum", "net_sales", month="Jun"),
                                  "bills": var("Footfall log", "sum", "bills", month="Jun")},
                "Filter Daily sales to June and sum net sales. Filter the Footfall log to June and sum bills. "
                "Divide the first by the second."),
        numeric("What was the contribution margin of Cappuccino in June, as a percentage of its net sales? "
                "Contribution = net sales − ingredient cost.", "%",
                "(sales - cost) / sales * 100",
                {"sales": var("Daily sales", "sum", "net_sales", month="Jun", item="Cappuccino"),
                 "cost": var("Daily sales", "sum", "ingredient_cost", month="Jun", item="Cappuccino")},
                "Filter to June and Cappuccino. Subtract ingredient cost from net sales, then divide by net sales, "
                "not by sales at menu price."),
        choice("Which item had the lowest contribution margin percentage in June?", [
            "Filter Coffee", "Cappuccino", "Veg Sandwich", "*Chocolate Brownie",
        ], "Group June sales by item and compare the ratio of ingredient cost to net sales. The highest ratio is the "
           "lowest margin.", dataset="Daily sales"),
        numeric("By what percentage did total ingredient cost change from January to June?", "%",
                "(jun - jan) / jan * 100",
                {"jun": var("Daily sales", "sum", "ingredient_cost", month="Jun"),
                 "jan": var("Daily sales", "sum", "ingredient_cost", month="Jan")},
                "Sum ingredient cost for each month. Subtract January from June and divide by January. "
                "The percentage change tool in the Data Lab does this in one step."),
        numeric("What was the café's profit in June, after ingredient cost and all overheads?", "₹",
                "sales - ingredients - overheads",
                {"sales": var("Daily sales", "sum", "net_sales", month="Jun"),
                 "ingredients": var("Daily sales", "sum", "ingredient_cost", month="Jun"),
                 "overheads": var("Monthly overheads", "sum", "amount", month="Jun")},
                "Start from June net sales. Subtract June ingredient cost, then the June total of all four overheads."),
        choice("Which changes reduced the café's margin between January and June? Choose all that apply.", [
            "*A bigger share of menu-price sales was given away as discount",
            "*Ingredients cost more per unit",
            "*Sales shifted towards items with a lower margin",
            "The rent increased",
            "Fewer customers bought something",
        ], "Compare the two months one factor at a time: discount ÷ sales at menu price, ingredient cost ÷ units for "
           "one item, each item's share of units, and each overhead."),
    ],
    "baseline": {
        "budget": 60000,
        "metrics": [
            metric("revenue", "Monthly revenue", revenue, min=0),
            metric("cost", "Monthly cost", cost, better="down", min=0),
            metric("profit", "Monthly profit", formula="revenue - cost"),
            metric("demand", "Visitors per day", visitors, unit="", min=0),
        ],
        "incompatible": [{
            "options": ["Switch to the cheapest supplier", "Redesign the menu around high-margin drinks"],
            "reason": "The new drinks menu depends on the quality of the current beans.",
        }],
    },
    "options": [
        option("Pricing", "Raise every price by 10%", 5000,
               "Print a new menu with all prices 10% higher.",
               rule("revenue", "MULTIPLY", 1.01), rule("cost", "MULTIPLY", 0.96), rule("demand", "MULTIPLY", 0.91),
               rule("revenue", "MULTIPLY", 0.94, when="End every discount"),
               rule("demand", "MULTIPLY", 0.94, when="End every discount")),
        option("Pricing", "Raise prices of low-margin items by 6%", 5000,
               "Reprice only the wrap, brownie and cappuccino, where costs rose most.",
               rule("revenue", "MULTIPLY", 1.028), rule("demand", "MULTIPLY", 0.99)),
        option("Discounts", "End every discount", 0,
               "Stop the Happy Bean offer completely from 1 July.",
               rule("revenue", "MULTIPLY", 1.06), rule("cost", "MULTIPLY", 0.95), rule("demand", "MULTIPLY", 0.89)),
        option("Discounts", "Limit discounts to 10% in quiet hours", 4000,
               "Offer 10% off from 3 to 5 pm on weekdays only, with a minimum bill.",
               rule("revenue", "MULTIPLY", 1.065), rule("cost", "MULTIPLY", 0.99), rule("demand", "MULTIPLY", 0.98)),
        option("Menu", "Redesign the menu around high-margin drinks", 22000,
               "Put filter coffee, chai and sandwich combos first, and move brownies off the counter.",
               rule("revenue", "MULTIPLY", 1.012), rule("cost", "MULTIPLY", 0.975), rule("demand", "MULTIPLY", 1.015)),
        option("Menu", "Add premium cakes and desserts", 35000,
               "Buy in a range of cakes to sell at ₹200 and above.",
               rule("revenue", "MULTIPLY", 1.045), rule("cost", "MULTIPLY", 1.05), rule("demand", "MULTIPLY", 1.02)),
        option("Supplier", "Sign a twelve-month supply contract", 12000,
               "Accept the fixed price that the current supplier offers, with a deposit.",
               rule("cost", "MULTIPLY", 0.965)),
        option("Supplier", "Switch to the cheapest supplier", 6000,
               "Move all buying to a low-cost wholesaler with lower-grade beans and milk.",
               rule("cost", "MULTIPLY", 0.92), rule("revenue", "MULTIPLY", 0.93), rule("demand", "MULTIPLY", 0.92)),
        option("Promotion", "Advertise to nearby offices", 20000,
               "Leaflets and a month of social media posts for the office park.",
               rule("demand", "MULTIPLY", 1.05), rule("revenue", "MULTIPLY", 1.035), rule("cost", "MULTIPLY", 1.028)),
    ],
    "rubric": {
        "problem": pick([
            "The café does not attract enough customers",
            "*The café earns less from each bill, so profit falls although visits rise",
            "Rent and salaries have grown faster than sales",
            "Customers are unhappy with the service",
        ], "Compare how visitors, average bill and profit moved over the six months."),
        "root_cause": pick([
            "The rent takes too large a share of revenue",
            "A new competitor is taking regular customers",
            "*Open-ended discounts and higher ingredient costs shrank the margin while menu prices stayed the same",
            "Staff are too slow to serve the lunchtime queue",
        ], "Look at what changed on 1 March, and what the café did not change in response."),
        "solution": {"accepted": [
            "Raise prices of low-margin items by 6%", "Limit discounts to 10% in quiet hours",
            "Redesign the menu around high-margin drinks", "Sign a twelve-month supply contract",
        ]},
        "objectives": [
            {"metric": "profit", "target": 105000, "weight": 65},
            {"metric": "demand", "target": 200, "weight": 35},
        ],
    },
}
