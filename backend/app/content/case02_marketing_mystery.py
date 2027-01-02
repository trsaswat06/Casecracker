"""Case 2: Marketing Mystery. Twice the advertising, fewer orders."""

import random

from .build import choice, col, dataset, evidence, metric, numeric, option, pick, rule, total, var

MONTHS = ["Apr", "May", "Jun"]
# channel: (weekly spend by month, cost per click, clicks per impression, orders per product view, share on mobile)
CHANNELS = {
    "Search ads": ([30000, 31500, 32500], 14, 0.041, 0.066, 0.62),
    "Social feed ads": ([22500, 30000, 37500], 6, 0.015, 0.030, 0.80),
    "Video ads": ([7500, 37500, 65000], 3, 0.008, 0.005, 0.86),
    "Influencers": ([12500, 17500, 22500], 8, 0.020, 0.020, 0.80),
    "Email": ([2500, 2500, 2500], 1.5, 0.050, 0.090, 0.58),
}
# Share of visitors who get past the landing page. The mobile page slowed down on 3 May.
VIEW_RATE = {"Mobile": [0.64, 0.38, 0.32], "Desktop": [0.67, 0.66, 0.67]}
# age group: share of each channel's June clicks, and how likely the group is to buy
AGES = ["18 to 24", "25 to 34", "35 to 44", "45 and over"]
CLICK_AGES = {
    "Search ads": [16, 39, 31, 14], "Social feed ads": [38, 36, 18, 8], "Video ads": [71, 17, 8, 4],
    "Influencers": [52, 32, 11, 5], "Email": [9, 42, 34, 15],
}
BUY_WEIGHT = [0.12, 1.5, 1.6, 1.0]
ORDER_VALUE = 1450

rng = random.Random(202)
channels, funnel = [], []
for week in range(1, 13):
    m = (week - 1) // 4
    devices = {d: {"sessions": 0, "views": 0, "orders": 0} for d in VIEW_RATE}
    for channel, (spend, per_click, ctr, buy, mobile) in CHANNELS.items():
        cost = round(spend[m] * (0.96 + 0.08 * rng.random()))
        clicks = round(cost / per_click * (0.96 + 0.08 * rng.random()))
        orders = 0
        for device, share in (("Mobile", mobile), ("Desktop", 1 - mobile)):
            sessions = round(clicks * mobile) if device == "Mobile" else clicks - round(clicks * mobile)
            views = round(sessions * VIEW_RATE[device][m] * (0.98 + 0.04 * rng.random()))
            bought = round(views * buy * (0.95 + 0.1 * rng.random()))
            orders += bought
            for key, value in (("sessions", sessions), ("views", views), ("orders", bought)):
                devices[device][key] += value
        channels.append({"week": week, "month": MONTHS[m], "channel": channel, "spend": cost,
                         "impressions": round(clicks / ctr * (0.97 + 0.06 * rng.random())), "clicks": clicks,
                         "orders": orders, "revenue": round(orders * ORDER_VALUE * (0.96 + 0.08 * rng.random()))})
    for device, d in devices.items():
        funnel.append({"week": week, "month": MONTHS[m], "device": device, "visits": d["sessions"],
                       "product_views": d["views"], "carts": round(d["orders"] / 0.40),
                       "checkouts": round(d["orders"] / 0.68), "orders": d["orders"]})


def split(amount: int, weights: list[float]) -> list[int]:
    """Share out a whole number so that the parts add up to it exactly."""
    parts = [int(amount * w / sum(weights)) for w in weights]
    parts[weights.index(max(weights))] += amount - sum(parts)
    return parts


audience = []
for channel, ages in CLICK_AGES.items():
    clicks = split(total(channels, "clicks", month="Jun", channel=channel), ages)
    orders = split(total(channels, "orders", month="Jun", channel=channel),
                   [share * weight for share, weight in zip(ages, BUY_WEIGHT)])
    audience += [{"channel": channel, "age_group": a, "clicks": c, "orders": o} for a, c, o in zip(AGES, clicks, orders)]

spend = {m: total(channels, "spend", month=m) for m in MONTHS}
orders = {m: total(channels, "orders", month=m) for m in MONTHS}

CASE = {
    "title": "Marketing Mystery",
    "domain": "Campaign performance",
    "difficulty": "EASY",
    "scenario": """
Tulsi & Thread sells handloom shirts and kurtas online from a small studio in Salem. Until April it grew slowly on search ads, a loyal email list and a little social media.

In May the company decided to grow faster. It raised its advertising budget, put much of the new money into video, and launched a redesigned website in the same week. By June the ads were winning record numbers of clicks.

The orders did not follow. The founder, Farah, has to explain the June figures to the family who put up the money. She will not raise the monthly advertising budget again, but she has ₹1,50,000 set aside for changes.

You have twelve weeks of advertising and website figures, from April to June 2026, and the project folder.
""".strip(),
    "problem_statement": "Advertising spend has more than doubled, but the number of orders has fallen.",
    "story": {
        "client": "Farah",
        "client_role": "Founder, Tulsi & Thread",
        "opening": "Everyone tells me the campaign is a hit. Look at the clicks! But I pack the parcels myself, and there are "
                   "fewer of them. Before I stand in front of my family, I need to know where the money went.",
        "endings": {
            "good": "We packed until ten last night, and my uncle asked to see your slides twice. The ads cost what they did "
                    "before, but now people buy. Thank you for looking past the clicks.",
            "mixed": "Orders are up a little and the family has stopped frowning, mostly. I still feel some of the money is "
                     "leaking out somewhere. Would you take one more look at where people leave?",
            "poor": "The clicks are still lovely and the packing table is still empty. My family has asked me to stop the "
                    "campaign. I think we treated the wrong problem.",
        },
    },
    "datasets": [
        dataset("Channel performance", [
            col("week", "Week"), col("month", "Month", "text"), col("channel", "Channel", "text"),
            col("spend", "Spend", unit="₹"), col("impressions", "Times shown"), col("clicks", "Clicks"),
            col("orders", "Orders"), col("revenue", "Revenue", unit="₹"),
        ], channels),
        dataset("Website funnel", [
            col("week", "Week"), col("month", "Month", "text"), col("device", "Device", "text"),
            col("visits", "Landing page visits"), col("product_views", "Product views"),
            col("carts", "Added to cart"), col("checkouts", "Started checkout"), col("orders", "Orders"),
        ], funnel),
        dataset("June audience", [
            col("channel", "Channel", "text"), col("age_group", "Age group", "text"),
            col("clicks", "Clicks"), col("orders", "Orders"),
        ], audience),
    ],
    "evidence": [
        evidence("Landing page report", "Report", """
Prepared by: web support, 20 June 2026
Subject: the new landing page, live since 3 May

Average time until the page can be used:

- Desktop: 1.9 seconds before the redesign, 2.0 seconds after.
- Mobile: 2.3 seconds before the redesign, 7.1 seconds after.

The new full-screen video banner loads before anything else on the page. Phones on mobile data are affected most.
""", key=True),
        evidence("Media plan memo", "Memo", """
From: the campaign agency
To: Farah
Date: 27 April 2026

Our goal for May and June is reach. We recommend putting most of the new budget into video, because a video click costs about ₹3 while a search click costs about ₹14.

We will show the videos to people aged 18 to 24, who watch the most. We will report clicks to you every Monday.
""", key=True),
        evidence("Customer comments", "Comments", """
A sample of messages sent to the shop in June.

- "I tapped the ad on my phone and stared at a white screen. Gave up."
- "Loved the video but I'm a student, these shirts are out of my budget."
- "Ordered on my laptop in the end. The phone site just kept loading."
- "Saw your ad five times today. Nice music."
""", key=True),
        evidence("Packing and delivery report", "Report", """
June 2026, studio operations.

- 98% of parcels left within one day.
- 1.4% of parcels came back, the same as in April.
- A new box supplier starts in August and will save about ₹2 a parcel.
"""),
        evidence("Competitor price check", "Research", """
Prices for a plain handloom shirt, checked on 12 June.

- Tulsi & Thread: ₹1,390
- Shop A: ₹1,350
- Shop B: ₹1,450
- Shop C: ₹1,420

No shop has changed its price since March.
"""),
        evidence("Craft award letter", "Letter", """
Dear Farah,

We are delighted to tell you that Tulsi & Thread has been shortlisted for the Regional Handloom Design Award. Winners will be announced in December.
"""),
    ],
    "challenges": [
        numeric("By what percentage did total advertising spend change from April to June?", "%",
                "(jun - apr) / apr * 100",
                {"jun": var("Channel performance", "sum", "spend", month="Jun"),
                 "apr": var("Channel performance", "sum", "spend", month="Apr")},
                "Sum spend for each month. Subtract April from June and divide by April. The percentage change tool in "
                "the Data Lab does this in one step."),
        numeric("What was the click-through rate of Video ads in June? Divide clicks by times shown, as a percentage.", "%",
                "clicks / shown * 100",
                {"clicks": var("Channel performance", "sum", "clicks", month="Jun", channel="Video ads"),
                 "shown": var("Channel performance", "sum", "impressions", month="Jun", channel="Video ads")},
                "Filter to June and Video ads. Sum clicks and divide by the sum of times shown. Do not average the "
                "weekly rates.", tolerance_abs=0.006),
        numeric("What was the overall conversion rate in June? Divide all orders by all clicks, as a percentage.", "%",
                "orders / clicks * 100",
                {"orders": var("Channel performance", "sum", "orders", month="Jun"),
                 "clicks": var("Channel performance", "sum", "clicks", month="Jun")},
                "Filter to June and keep every channel. Sum orders, then divide by the sum of clicks."),
        numeric("What did one order from Video ads cost in June? Divide spend by orders.", "₹",
                "spend / orders",
                {"spend": var("Channel performance", "sum", "spend", month="Jun", channel="Video ads"),
                 "orders": var("Channel performance", "sum", "orders", month="Jun", channel="Video ads")},
                "Filter to June and Video ads, then divide the sum of spend by the sum of orders."),
        choice("Which channel had the lowest cost per order in June?", [
            "Search ads", "Social feed ads", "Video ads", "*Email",
        ], "Group June by channel and compare the ratio of spend to orders. Cheap clicks and cheap orders are not the "
           "same thing.", dataset="Channel performance"),
        choice("On mobile, compare June with April. At which step did the share of people who left grow by the most "
               "percentage points?", [
            "*From the landing page to a product page",
            "From a product page to the cart",
            "From the cart to checkout",
            "From checkout to a finished order",
        ], "Filter the Website funnel to Mobile and group by month. For each step, the share who left is 1 minus the "
           "later count divided by the earlier one. Subtract April's share from June's.", dataset="Website funnel"),
        choice("Which statements does the data support? Choose all that apply.", [
            "*Most clicks on Video ads in June came from people aged 18 to 24, who rarely bought",
            "*Orders fell from April to June although clicks rose",
            "On desktop, the landing page lost as many more visitors as it did on mobile",
            "*Search ads brought cheaper orders than Video ads in June",
            "The ads were shown fewer times in June than in April",
        ], "Check each one separately: June audience for ages, Channel performance for clicks, orders and cost per "
           "order, and Website funnel for mobile against desktop."),
    ],
    "baseline": {
        "budget": 150000,
        "metrics": [
            metric("orders", "Orders per month", orders["Jun"], unit="", min=0),
            metric("spend", "Monthly ad spend", spend["Jun"], better="down", min=1),
            metric("cost_per_order", "Ad cost per order", better="down", formula="spend / max(orders, 1)"),
            metric("order_value", "Average order value", ORDER_VALUE, min=0),
            metric("revenue", "Monthly revenue", formula="orders * order_value"),
        ],
        "incompatible": [{
            "options": ["Rebuild the whole website", "Show reminder ads to people who left"],
            "reason": "Visitor tracking is switched off during a rebuild, so there is nobody to remind.",
        }],
    },
    "options": [
        option("Website", "Fix the mobile landing page", 60000,
               "Remove the video banner on phones and shrink the images, so that the page opens in about two seconds.",
               rule("orders", "MULTIPLY", 1.34)),
        option("Website", "Rebuild the whole website", 130000,
               "Hire an agency to design every page again over the next four months.",
               rule("orders", "MULTIPLY", 1.15)),
        option("Budget mix", "Move video money to search and email", 10000,
               "Keep the monthly total the same, but buy fewer video clicks and more search clicks.",
               rule("orders", "MULTIPLY", 1.24)),
        option("Budget mix", "Cut every channel by 30%", 0,
               "Reduce all five channels by the same share.",
               rule("spend", "MULTIPLY", 0.70), rule("orders", "MULTIPLY", 0.77)),
        option("Budget mix", "Buy twice as many video ads", 0,
               "Build on the record clicks by doubling the video budget.",
               rule("spend", "MULTIPLY", 1.40), rule("orders", "MULTIPLY", 1.07)),
        option("Audience", "Aim the ads at ages 25 to 44", 15000,
               "Ask the agency to change who sees the social and video ads.",
               rule("orders", "MULTIPLY", 1.13)),
        option("Audience", "Show reminder ads to people who left", 35000,
               "Follow up with visitors who looked at a product but did not buy.",
               rule("orders", "MULTIPLY", 1.08), rule("spend", "MULTIPLY", 1.02),
               rule("orders", "MULTIPLY", 1.07, when="Fix the mobile landing page")),
        option("Offer", "Give 20% off the first order", 30000,
               "Show a discount code to new visitors.",
               rule("orders", "MULTIPLY", 1.10), rule("order_value", "MULTIPLY", 0.89)),
        option("Offer", "Free delivery above ₹1,500", 45000,
               "Pay the delivery fee on larger baskets.",
               rule("orders", "MULTIPLY", 1.06), rule("order_value", "MULTIPLY", 1.05)),
    ],
    "rubric": {
        "problem": pick([
            "Too few people see the company's ads",
            "The shirts are more expensive than those of competitors",
            "*The ads win clicks, but far fewer of the visitors turn into customers",
            "Parcels arrive late, so customers do not come back",
        ], "Compare how spend, clicks and orders moved from April to June."),
        "root_cause": pick([
            "Customers have lost interest in handloom clothing",
            "*New money bought clicks from people unlikely to buy, and sent them to a mobile page that barely loads",
            "Search ads have become too expensive to be worth buying",
            "The discount on offer is too small",
        ], "Two things changed in the first week of May. Look at who the new ads reached, and what those people saw "
           "after they tapped."),
        "solution": {"accepted": [
            "Fix the mobile landing page", "Move video money to search and email", "Aim the ads at ages 25 to 44",
        ]},
        "objectives": [
            {"metric": "orders", "target": 1950, "weight": 60},
            {"metric": "cost_per_order", "target": 335, "weight": 40},
        ],
    },
}
