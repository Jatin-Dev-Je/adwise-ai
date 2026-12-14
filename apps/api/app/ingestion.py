from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
MAX_COLUMNS = 80
MAX_AMOUNT = Decimal("1000000000000")

ALIASES = {
    "platform": ("platform", "ad platform", "source"),
    "account_id": ("account id", "customer id", "ad account id"),
    "campaign_id": ("campaign id",),
    "campaign_name": ("campaign name", "campaign", "campaign title"),
    "ad_set_id": ("ad set id", "adset id", "ad group id"),
    "ad_set_name": ("ad set name", "ad set", "ad group", "ad group name"),
    "ad_id": ("ad id", "advertisement id"),
    "ad_name": ("ad name", "ad", "advertisement"),
    "creative_id": ("creative id", "asset id"),
    "date": ("date", "day", "reporting day", "reporting starts"),
    "available_on": ("available on", "reported on", "publication date"),
    "reporting_timezone": ("reporting timezone", "timezone"),
    "currency": ("currency", "currency code", "account currency"),
    "impressions": ("impressions", "impr", "impr."),
    "reach": ("reach",),
    "clicks": ("clicks", "clicks all", "all clicks"),
    "link_clicks": ("link clicks", "outbound clicks"),
    "spend": ("spend", "amount spent", "cost", "ad spend", "total cost"),
    "conversions": ("conversions", "results", "all conv", "all conversions"),
    "purchases": ("purchases", "orders", "website purchases"),
    "qualified_leads": ("qualified leads",),
    "revenue": ("revenue", "conversion value", "conv value", "purchase conversion value",
                "attributed revenue", "website purchases conversion value"),
    "purchase_revenue": ("purchase revenue",),
    "refunds": ("refunds", "returns"),
    "cancellations": ("cancellations", "cancelled orders"),
    "attribution_window": ("attribution window", "attribution setting", "attribution"),
    "conversion_event": ("conversion event", "result type", "conversion action"),
    "geography": ("geography", "region", "country"),
    "device": ("device", "device platform"),
    "audience": ("audience",),
    "placement": ("placement",),
    "video_views": ("video views", "views"),
    "video_completion_rate": ("video completion rate", "video 100 percent"),
    "reporting_status": ("reporting status", "status", "report status"),
    "new_customers": ("new customers", "first time customers"),
    "acquisition_spend": ("acquisition spend",),
    "total_revenue": ("total revenue", "business revenue"),
    "marketing_spend": ("total marketing spend", "marketing spend"),
    "variable_costs": ("variable costs", "cogs and variable costs"),
    "frequency": ("frequency",),
    "clearance_status": ("clearance status", "creative approval", "approval"),
}

NUMBERS = {
    "impressions", "reach", "clicks", "link_clicks", "spend", "conversions", "purchases",
    "qualified_leads", "revenue", "purchase_revenue", "refunds", "cancellations",
    "video_views", "video_completion_rate", "new_customers", "acquisition_spend",
    "total_revenue", "marketing_spend", "variable_costs", "frequency",
}
MONEY_FIELDS = {"spend", "revenue", "purchase_revenue", "acquisition_spend", "total_revenue",
                "marketing_spend", "variable_costs"}
KINDS = {"INR", "USD", "EUR", "GBP", "CAD", "AUD", "JPY", "SGD", "AED", "NZD", "BRL",
         "MXN", "CHF", "ZAR", "SEK", "NOK", "PLN", "DKK", "HKD", "SAR", "KRW", "THB",
         "IDR", "VND", "PHP", "MYR", "ILS", "TWD", "CNY", "PKR", "BDT", "LKR"}
SIGNED_MONEY = {"revenue", "purchase_revenue", "total_revenue"}
PENDING_FIELDS = {"conversions", "purchases", "qualified_leads", "revenue", "purchase_revenue",
                  "new_customers", "refunds", "cancellations"}
REQUIRED = ("date", "campaign_name", "spend")
GRAIN = ("platform", "account_id", "campaign_id", "ad_set_id", "ad_id", "date",
         "currency", "attribution_window", "conversion_event", "metric_family",
         "reporting_timezone", "geography", "device", "audience", "placement", "level")


def canonical(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().lower()).strip()


def cell(value):
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
    return str(value).strip()


def read_sheet(raw: bytes, filename: str):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Choose a CSV or XLSX file up to 5 MB.")
    if filename.lower().endswith(".csv"):
        if b"\x00" in raw:
            raise ValueError("CSV must be UTF-8 text.")
        try:
            contents = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Save the CSV as UTF-8 and retry.") from exc
        try:
            dialect = csv.Sniffer().sniff(contents[:8192], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        parsed = list(csv.reader(io.StringIO(contents, newline=""), dialect, strict=True))
    elif filename.lower().endswith(".xlsx"):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                entries = archive.infolist()
                if len(entries) > 500 or sum(item.file_size for item in entries) > 25 * MAX_BYTES:
                    raise ValueError("The expanded spreadsheet is too large.")
            book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True, keep_links=False)
            try:
                sheet = book.worksheets[0]
                if (sheet.max_column or 0) > MAX_COLUMNS or (sheet.max_row or 0) > MAX_ROWS + 1:
                    raise ValueError("The spreadsheet exceeds 10,000 rows or 80 columns.")
                parsed = list(sheet.iter_rows(max_row=min(sheet.max_row or MAX_ROWS + 1, MAX_ROWS + 2),
                                               max_col=min(sheet.max_column or MAX_COLUMNS, MAX_COLUMNS),
                                               values_only=True))
            finally:
                book.close()
        except (zipfile.BadZipFile, KeyError, IndexError, OSError) as exc:
            raise ValueError("That file is not a readable XLSX workbook.") from exc
    else:
        raise ValueError("Upload a .csv or .xlsx file.")
    parsed = [row for row in parsed if any(cell(item) for item in row)]
    if len(parsed) < 2 or len(parsed) > MAX_ROWS + 1:
        raise ValueError("Include a header and 1 to 10,000 data rows.")
    headers = [cell(value) for value in parsed[0]]
    while headers and not headers[-1]:
        headers.pop()
    if not headers or len(headers) > MAX_COLUMNS or any(
        not h or len(h) > 120 for h in headers
    ) or len({canonical(h) for h in headers}) != len(headers):
        raise ValueError("Headers must be present, distinct and at most 120 characters.")
    rows = []
    for index, row in enumerate(parsed[1:], 2):
        if any(cell(value) for value in row[len(headers):]):
            raise ValueError(f"Row {index} contains values beyond the header. Check column delimiters.")
        values = [cell(value) for value in row[:len(headers)]]
        if any(len(value) > 500 for value in values):
            raise ValueError(f"Row {index} has a cell longer than 500 characters.")
        rows.append(dict(zip(headers, values + [""] * (len(headers) - len(values)))))
    return headers, rows


def mappings(headers):
    normalized = {canonical(name): name for name in headers}
    result = {}
    for field, aliases in ALIASES.items():
        if canonical(field) in normalized:
            result[field] = {"column": normalized[canonical(field)], "confidence": "exact"}
            continue
        matches = [normalized[canonical(alias)] for alias in aliases if canonical(alias) in normalized]
        if not matches and field in MONEY_FIELDS:
            matches = [name for key, name in normalized.items()
                       if any(key == canonical(alias) + " " + code.lower() for alias in aliases for code in KINDS)]
        if matches:
            result[field] = {"column": matches[0],
                             "confidence": "review" if len(set(matches)) > 1 or canonical(matches[0]) == "results" else "alias"}
    return result


def parse_date(value, format_hint):
    try:
        return date.fromisoformat(value)
    except ValueError:
        pass
    formats = {"dmy": "%d/%m/%Y", "mdy": "%m/%d/%Y"}
    if format_hint in formats:
        for separator in ("/", "-", "."):
            try:
                return datetime.strptime(value, formats[format_hint].replace("/", separator)).date()
            except ValueError:
                continue
    try:
        return datetime.strptime(value, "%d %b %Y").date()
    except ValueError as exc:
        raise ValueError("use YYYY-MM-DD or select the correct date format") from exc


def parse_number(value, field):
    if value.strip().lower() in ("", "-", "—", "n/a", "na", "null", "undefined"):
        return None
    value = value.strip()
    sign = Decimal(1)
    if field in MONEY_FIELDS:
        if value.startswith("(") and value.endswith(")"):
            sign=Decimal(-1)
            value=value[1:-1].strip()
        elif value.startswith(("-","−")):
            sign=Decimal(-1)
            value=value[1:].strip()
        value = re.sub(r"^[₹$€£]|^[A-Z]{3}\s+|\s+[A-Z]{3}$", "", value).strip()
    percent = value.endswith("%")
    if percent and field != "video_completion_rate":
        raise ValueError("percentage supplied for a numeric count or amount")
    if percent:
        value = value[:-1].strip()
    if "," in value and not re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?|\d{1,2}(,\d{2})*,\d{3}(\.\d+)?", value):
        raise ValueError("invalid thousands separator")
    try:
        number = Decimal(value.replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError("invalid number") from exc
    number*=sign
    if not number.is_finite() or abs(number)>MAX_AMOUNT or (number<0 and field not in SIGNED_MONEY):
        raise ValueError("number must be finite and within the accepted range for this field")
    if field == "video_completion_rate":
        number = number / 100 if percent else number
        if number > 1:
            raise ValueError("use a fraction from 0 to 1, or include the percent sign")
    quantum = ".01" if field in MONEY_FIELDS else ".000001"
    if number != number.quantize(Decimal(quantum)):
        raise ValueError("too many decimal places")
    return format(number.normalize(), "f")


def token(data, keys):
    return hashlib.sha256("\x1f".join(str(data.get(key) or "") for key in keys).encode()).hexdigest()


def explicit_currency(value):
    text=value.lstrip(" (−-+")
    symbol={"₹":"INR","$":"DOLLAR","€":"EUR","£":"GBP"}.get(text[:1])
    if symbol:
        return symbol
    code=re.search(r"^([A-Z]{3})\s+|\s+([A-Z]{3})\s*\)?$",text)
    return next((item for item in code.groups() if item),None) if code else None


def normalize(rows, mapping, defaults):
    required = [field for field in REQUIRED if not mapping.get(field)]
    if required:
        raise ValueError("Map the required fields: " + ", ".join(required))
    results, problems, seen = [], [], set()
    header_currencies = {match.group(1).upper() for field in MONEY_FIELDS if mapping.get(field)
                         for match in [re.search(r"(?:^| )([A-Z]{3})$", canonical(mapping[field]).upper())]
                         if match and match.group(1).upper() in KINDS}
    if len(header_currencies) > 1:
        raise ValueError("Mapped money columns declare different currencies.")
    header_currency = next(iter(header_currencies), None)
    totals = 0
    for line, row in enumerate(rows, 2):
        def get(field):
            return row.get(mapping.get(field), "")
        name = get("campaign_name")
        if canonical(name) in {"total", "grand total", "summary", "all campaigns", "account total"}:
            totals += 1
            continue
        try:
            if not name:
                raise ValueError("campaign name is missing")
            report_date = parse_date(get("date"), defaults["date_format"])
            published_raw = get("available_on")
            published = (parse_date(published_raw, defaults["date_format"]) if published_raw else
                         max(report_date, date.fromisoformat(defaults["imported_on"])) if defaults.get("imported_on")
                         else report_date)
            if published < report_date:
                raise ValueError("publication date precedes delivery date")
            if get("reporting_timezone") and get("reporting_timezone") != defaults["reporting_timezone"]:
                raise ValueError("reporting timezone conflicts with the workspace")
            code = (get("currency") or header_currency or defaults["currency"]).upper()
            indicated={value for field in MONEY_FIELDS if (value:=explicit_currency(get(field))) is not None}
            accepted={code}
            if code in {"USD","CAD","AUD","SGD","NZD","HKD","MXN"}:
                accepted.add("DOLLAR")
            if code not in KINDS or (header_currency and code!=header_currency) or indicated-accepted:
                raise ValueError("invalid or conflicting currency")
            values = {}
            for field in sorted(NUMBERS):
                try:
                    values[field] = parse_number(get(field), field)
                except ValueError as exc:
                    raise ValueError(f"{field}: {exc}") from exc
            if values["spend"] is None:
                raise ValueError("spend is missing")
            if code in {"JPY","KRW","VND"} and any(values[field] is not None and Decimal(values[field]) % 1
                                                     for field in MONEY_FIELDS):
                raise ValueError(f"{code} amounts require whole units")
            platform = canonical(get("platform") or defaults["platform"]) or "other"
            platform = {"facebook": "meta", "facebook ads": "meta", "meta ads": "meta",
                        "instagram": "meta", "google ads": "google", "adwords": "google"}.get(platform, platform)
            settled = canonical(get("reporting_status") or defaults["reporting_status"] or "unverified")
            if settled in {"settled", "final", "complete", "confirmed"}:
                settled = "settled"
            elif settled in {"pending", "partial", "unsettled", "incomplete"}:
                settled = "pending"
            else:
                settled = "unverified"
            event = canonical(get("conversion_event") or defaults["conversion_event"])
            attrib = canonical(get("attribution_window") or defaults["attribution_window"])
            campaign_id = get("campaign_id") or "name:" + canonical(name)
            row_out = {field: get(field) for field in ("account_id", "ad_set_id", "ad_set_name",
                       "ad_id", "ad_name", "creative_id", "geography", "device", "audience", "placement")}
            if not row_out["ad_id"] and row_out["ad_name"]:
                row_out["ad_id"] = "name:" + canonical(row_out["ad_name"])
            if not row_out["ad_set_id"] and row_out["ad_set_name"]:
                row_out["ad_set_id"] = "name:" + canonical(row_out["ad_set_name"])
            preferred_family = {"purchase":"purchases","purchases":"purchases","order":"purchases",
                                "qualified lead":"qualified_leads","qualified leads":"qualified_leads"}.get(event)
            families = tuple(dict.fromkeys((preferred_family, "conversions", "purchases", "qualified_leads")))
            metric_family = next((key for key in families if key and mapping.get(key)), "unknown")
            level = "ad" if row_out["ad_id"] else "ad_set" if row_out["ad_set_id"] else "campaign"
            row_out.update(date=report_date.isoformat(), available_on=published.isoformat(), source_row=line,
                           campaign_id=campaign_id, campaign_name=name, platform=platform, currency=code,
                           publication_confirmed=bool(published_raw),
                           reporting_timezone=defaults["reporting_timezone"],
                           attribution_window=attrib, conversion_event=event, metric_family=metric_family,
                           reporting_status=settled, level=level, clearance_status=canonical(get("clearance_status")),
                           values=values)
            row_out["campaign_key"] = token(row_out, ("platform", "account_id", "campaign_id"))[:20]
            row_out["row_key"] = token(row_out, GRAIN)
            if row_out["row_key"] in seen:
                raise ValueError("duplicate reporting grain inside this file")
            seen.add(row_out["row_key"])
            results.append(row_out)
        except ValueError as exc:
            problems.append({"row": line, "message": str(exc)})
    return results, problems, totals
