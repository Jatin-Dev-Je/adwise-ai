from __future__ import annotations

import csv
import io
import random
from PIL import Image, ImageDraw, ImageFont
from datetime import date, timedelta

DEMO_PROFILE = {
    "name": "Nila & Co.", "industry": "Home essentials", "business_model": "D2C",
    "country": "India", "currency": "INR", "reporting_timezone": "Asia/Kolkata",
    "platforms": ["meta", "google"], "objective": "conversions", "website": "",
}
DEMO_GOALS = {
    "target_cpa": "520", "target_roas": "2.25", "monthly_budget": "600000",
    "remaining_budget": "100000", "gross_margin": "0.55", "minimum_conversions": 15,
    "maximum_increase_pct": 25, "requires_creative_approval": True,
}
TEMPLATE_HEADERS = (
    "date", "available_on", "platform", "account_id", "campaign_id", "campaign_name",
    "ad_set_id", "ad_set_name", "ad_id", "ad_name", "creative_id", "currency",
    "impressions", "reach", "clicks", "link_clicks", "spend", "purchases", "revenue",
    "purchase_revenue", "refunds", "cancellations", "attribution_window", "conversion_event",
    "reporting_status", "clearance_status",
)

CAMPAIGNS = (
    ("meta", "m-summer", "Everyday Essentials", "Prospecting", "Founder demo", 5860, 18, 22),
    ("google", "g-brand", "Brand Search", "Brand keywords", "Core search ad", 3600, 16, 17),
    ("meta", "m-retarget", "Warm Retargeting", "14-day visitors", "Product carousel", 2870, 10, 6),
    ("google", "g-shop", "Shopping · Home & Living", "Home collection", "Product feed", 4780, 13, 14),
    ("meta", "m-winter", "Winter Lookbook", "Lookalike audience", "Studio reel", 3950, 11, 3),
    ("google", "g-discovery", "Discovery Trial", "New audience", "Discovery assets", 820, 0, 1),
)


def creative_image():
    image = Image.new("RGB", (720,480), "#e9efe3")
    canvas = ImageDraw.Draw(image)
    font = lambda size: ImageFont.load_default(size=size)
    canvas.text((48,49),"NILA & CO.",fill="#174637",font=font(24))
    canvas.text((48,148),"Make space",fill="#173e35",font=font(47))
    canvas.text((48,205),"for the everyday.",fill="#173e35",font=font(47))
    canvas.rounded_rectangle((48,305,180,355),radius=9,fill="#174637")
    canvas.text((72,319),"Shop now",fill="#ffffff",font=font(20))
    canvas.ellipse((453,76,676,299),fill="#d8e6cf")
    for box,color in [((429,295,662,349),"#658673"),((447,244,680,296),"#ab9b73"),((419,194,655,246),"#e0c8a3")]:
        canvas.rounded_rectangle(box,radius=13,fill=color)
    canvas.line((443,224,630,224),fill="#bca37b",width=3)
    canvas.text((48,422),"Synthetic product creative",fill="#446457",font=font(16))
    stream = io.BytesIO()
    image.save(stream,"PNG")
    return stream.getvalue()


def demo_csv(end=None):
    end = end or date.today()
    rng = random.Random(9472)
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=TEMPLATE_HEADERS)
    writer.writeheader()
    for age in range(89, -1, -1):
        day = end - timedelta(days=age)
        for platform, campaign, name, group, creative, typical, low, high in CAMPAIGNS:
            if campaign == "g-discovery" and age > 8:
                continue
            for variant in (1, 2):
                spend = int(typical * (0.66 if variant == 1 else 0.34) * rng.uniform(.79, 1.21))
                ratio = low + (high - low) * (89 - age) / 89
                orders = max(0, round(ratio * (0.66 if variant == 1 else 0.34) + rng.uniform(-2, 2)))
                impressions = round(spend * rng.uniform(14, 24))
                frequency = 1.45 + (89 - age) / 55 if campaign == "m-winter" else rng.uniform(1.25, 1.95)
                clicks = max(orders * 2, round(impressions * rng.uniform(.009, .022)))
                revenue = orders * rng.randrange(95, 145) * 10
                returns = round(orders * rng.uniform(.01, .1))
                available = day + timedelta(days=2 if variant == 1 else 1)
                pending = available > end
                writer.writerow(dict(date=day, available_on=available, platform=platform, account_id=platform+"-demo",
                    campaign_id=campaign, campaign_name=name, ad_set_id=campaign+f"-group-{variant}",
                    ad_set_name=group if variant == 1 else group+" alternate",
                    ad_id=campaign+f"-ad-{variant}", ad_name=creative if variant == 1 else creative+" variant",
                    creative_id=campaign+f"-creative-{variant}", currency="INR", impressions=impressions,
                    reach=round(impressions / frequency), clicks=clicks, link_clicks=int(clicks * .77),
                    spend=spend, purchases="" if pending else orders, revenue="" if pending else revenue,
                    purchase_revenue="" if pending else revenue, refunds="" if pending else returns,
                    cancellations="" if pending else 0, attribution_window="7-day click",
                    conversion_event="purchase", reporting_status="pending" if pending else "settled",
                    clearance_status="pending" if campaign=="g-discovery" else "approved"))
    return out.getvalue().encode("utf-8")
