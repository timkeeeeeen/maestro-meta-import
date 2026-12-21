"""Convert one complete Meta Insights export into a Maestro delivery CSV."""

import argparse
import csv
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
import sys


COLUMNS = (
    "source_row_id source_file source_reference account_id campaign_id campaign_name "
    "adset_id adset_name ad_id ad_name date_start date_stop currency spend "
    "impressions link_clicks platform_action_name platform_attributed_actions"
).split()
IDENTITY = COLUMNS[3:12]
FIELDS = set(IDENTITY + ["account_currency", "spend", "impressions", "inline_link_clicks", "actions"])
PLACEHOLDERS = {
    "unknown", "not applicable", "n/a", "na", "pending", "unavailable", "denied",
    "none", "tbd", "to be determined", "-"
}


def label(value, field):
    if type(value) not in (int, str):
        raise ValueError(f"missing or invalid {field}")
    s = str(value).strip()
    if not s or s.lower() in PLACEHOLDERS or s[0] in "=+-@" or any(ord(c) < 32 for c in s):
        raise ValueError(f"empty, placeholder or unsafe {field}")
    return s


def number(value, field, money=False):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?" if money else r"[0-9]+", str(value)):
        raise ValueError(f"invalid {field}")
    if Decimal(value) > 9007199254740991:
        raise ValueError(f"{field} too large for browser report")
    return str(value)


def convert(records, filename, action, missing_zero=False):
    """Validate the full batch before returning rows. Never choose among duplicate ads."""
    action = label(action, "action")
    filename = label(filename, "filename")
    if isinstance(records, dict):
        if not isinstance(records.get("paging", {}), dict) or records.get("paging", {}).get("next"):
            raise ValueError("incomplete export: combine all pages into a JSON array")
        records = records.get("data")
    if not isinstance(records, list) or not records:
        raise ValueError("expected a nonempty JSON array or a data array")
    rows, seen, scope = [], {}, None
    for i, item in enumerate(records, 1):
        try:
            if not isinstance(item, dict) or set(item) - FIELDS:
                raise ValueError("unexpected fields or breakdowns: use only the documented fields")
            row = {k: label(item.get(k), k) for k in IDENTITY}
            currency = label(item.get("account_currency"), "account_currency")
            if not re.fullmatch("[A-Z]{3}", currency):
                raise ValueError("expected three uppercase currency letters")
            start, stop = (row[k] for k in ("date_start", "date_stop"))
            if not all(date.fromisoformat(v).isoformat() == v for v in (start, stop)) or start > stop:
                raise ValueError("invalid date range")
            current = (row["account_id"], currency, start, stop)
            if scope is not None and current != scope:
                raise ValueError("mixed accounts, currencies or reporting windows")
            scope = current
            ad = row["ad_id"]
            if ad in seen:
                raise ValueError(f"duplicate ad from row {seen[ad]}")
            seen[ad] = i
            actions = item.get("actions")
            if not isinstance(actions, list) or any(
                not isinstance(a, dict) or not isinstance(a.get("action_type"), str)
                or not a["action_type"].strip() for a in actions
            ):
                raise ValueError("expected an actions array with named actions")
            matches = [a for a in actions if a["action_type"] == action]
            if len(matches) > 1 or (not matches and not missing_zero):
                raise ValueError("selected action missing or repeated")
            count = matches[0].get("value") if matches else 0
            clicks = number(item.get("inline_link_clicks"), "inline_link_clicks")
            impressions = number(item.get("impressions"), "impressions")
            if int(clicks) > int(impressions):
                raise ValueError("link clicks exceed impressions")
            row.update(
                source_row_id=f"M-{i:06}", source_file=filename,
                source_reference=f"{filename} record {i}", currency=currency,
                spend=number(item.get("spend"), "spend", money=True),
                impressions=impressions, link_clicks=clicks,
                platform_action_name=action,
                platform_attributed_actions=number(count, "action count"),
            )
            rows.append(row)
        except ValueError as exc:
            raise ValueError(f"row {i}: {exc}") from exc
    return rows


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--action", required=True, help="exact action_type, for example lead")
    parser.add_argument("--missing-zero", action="store_true",
                        help="use zero only for a missing action in a present actions array")
    parser.add_argument("--out", required=True, type=Path, help="new CSV path")
    args = parser.parse_args()
    try:
        with args.export.open(encoding="utf-8-sig") as handle:
            data = json.load(handle, parse_float=Decimal, object_pairs_hook=unique_keys)
        rows = convert(data, args.export.name, args.action, args.missing_zero)
        with args.out.open("x", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Wrote {len(rows)} ads", file=sys.stderr)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
