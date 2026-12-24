#!/usr/bin/env python3
"""Static and residential proxy monthly TCO calculator.

Data are transcribed from official public pricing pages captured on 2026-12-24.
The calculator uses only the Python standard library and never makes network calls.
"""

from __future__ import annotations

import argparse
import json
import sys
import unittest
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

CAPTURE_DATE = "2026-12-24"
MONEY = Decimal("0.01")


def D(value: Any) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid decimal value: {value!r}") from exc
    if not result.is_finite():
        raise ValueError(f"decimal value must be finite: {value!r}")
    return result


def money(value: Optional[Decimal]) -> Optional[float]:
    if value is None:
        return None
    return float(value.quantize(MONEY, rounding=ROUND_HALF_UP))


PROVIDERS: Dict[str, Dict[str, Any]] = {
    "webshare": {
        "name": "Webshare",
        "tax_status": "unknown (not stated on captured pages)",
        "dedicated": {
            "dc": {
                "monthly_100": 119.00,
                "included_gb_per_ip": None,
                "displayed_bandwidth_note": "250 GB base bandwidth shown; exact mapping to the 100-IP tier is unknown",
            },
            "isp": {
                "monthly_100": 178.50,
                "included_gb_per_ip": None,
                "displayed_bandwidth_note": "250 GB base bandwidth shown; exact mapping to the 100-IP tier is unknown",
            },
        },
        "residential": {
            "kind": "fixed_tiers",
            "tiers": [
                (1, 3.50), (10, 27.50), (25, 65.00), (50, 122.50),
                (100, 225.00), (250, 500.00), (500, 875.00),
                (1000, 1500.00), (3000, 4200.00),
            ],
        },
        "sources": [
            "https://www.webshare.io/pricing",
            "https://www.webshare.io/residential-proxy",
            "https://www.webshare.io/dedicated-datacenter-proxy",
            "https://www.webshare.io/dedicated-static-residential-proxy",
        ],
    },
    "brightdata": {
        "name": "Bright Data",
        "tax_status": "unknown (not stated on captured pages)",
        "dedicated": {
            "dc": {"monthly_100": 170.00, "included_gb_per_ip": 100},
            "isp": {"monthly_100": 275.00, "included_gb_per_ip": 100},
        },
        "residential": {
            "kind": "payg",
            "displayed_rate": 4.00,
            "base_rate": 8.00,
            "displayed_rate_months": 3,
        },
        "sources": [
            "https://brightdata.com/pricing/proxy-network/residential-proxies",
            "https://brightdata.com/pricing/proxy-network/datacenter-proxies",
            "https://brightdata.com/pricing/proxy-network/isp-proxies",
        ],
    },
    "oxylabs": {
        "name": "Oxylabs",
        "tax_status": "VAT may apply",
        "dedicated": {
            "dc": {"monthly_100": 145.00, "included_gb_per_ip": None},
            "isp": {"monthly_100": 260.00, "included_gb_per_ip": None},
        },
        "residential": {
            "kind": "credit_bands",
            "bands": [
                (3, 5.00, 15.00),
                (25, 4.00, 100.00),
                (142, 3.50, 500.00),
            ],
            "large_rate": 2.00,
        },
        "sources": [
            "https://oxylabs.io/pricing/residential-proxy-pool",
            "https://oxylabs.io/pricing/datacenter-proxies",
            "https://oxylabs.io/pricing/isp-proxies",
        ],
    },
    "decodo": {
        "name": "Decodo",
        "tax_status": "prices displayed + VAT",
        "dedicated": {
            "dc": {"monthly_100": 145.00, "included_gb_per_ip": None},
            "isp": {"monthly_100": 260.00, "included_gb_per_ip": None},
        },
        "residential": {
            "kind": "fixed_tiers",
            "tiers": [
                (3, 11.25), (10, 35.00), (25, 81.25), (50, 150.00),
                (100, 275.00), (250, 625.00), (1000, 2000.00),
            ],
            "payg_rate": 4.00,
        },
        "sources": [
            "https://decodo.com/proxies/residential-proxies/pricing",
            "https://decodo.com/proxies/datacenter-proxies/pricing",
            "https://decodo.com/proxies/isp-proxies/pricing",
        ],
    },
}


def validate_inputs(*, ips: int = 1, bandwidth_gb: Optional[Decimal] = None,
                    tax_rate: Decimal = Decimal("0"), months: int = 1,
                    residential_gbs: Optional[List[Decimal]] = None) -> None:
    if ips <= 0:
        raise ValueError("--ips must be a positive integer")
    if bandwidth_gb is not None and bandwidth_gb < 0:
        raise ValueError("--bandwidth-gb must be zero or positive")
    if tax_rate < 0 or tax_rate > 1:
        raise ValueError("--tax-rate must be a decimal fraction between 0 and 1")
    if months <= 0:
        raise ValueError("--months must be a positive integer")
    for value in residential_gbs or []:
        if value <= 0:
            raise ValueError("residential GB values must be positive")


def quote_dedicated(*, ip_kind: str, ips: int, bandwidth_gb: Optional[Decimal] = None,
                    included_gb_override: Optional[Decimal] = None,
                    bandwidth_usd_per_gb: Optional[Decimal] = None,
                    tax_rate: Decimal = Decimal("0"), months: int = 1) -> List[Dict[str, Any]]:
    if ip_kind not in ("dc", "isp"):
        raise ValueError("--ip-kind must be dc or isp")
    validate_inputs(ips=ips, bandwidth_gb=bandwidth_gb, tax_rate=tax_rate, months=months)
    rows: List[Dict[str, Any]] = []
    for key, provider in PROVIDERS.items():
        tier = provider["dedicated"][ip_kind]
        unit = D(tier["monthly_100"]) / D(100)
        modeled_ip = unit * D(ips)
        included_per_ip = tier.get("included_gb_per_ip")
        allowance: Optional[Decimal] = None
        allowance_source = "unknown"
        if included_per_ip is not None:
            allowance = D(included_per_ip) * D(ips)
            allowance_source = "published per-IP allowance"
        elif included_gb_override is not None:
            allowance = D(included_gb_override)
            allowance_source = "user scenario override; verify at checkout"

        billable_gb: Optional[Decimal] = None
        bandwidth_charge: Optional[Decimal] = None
        complete = True
        status = "ip_price_only"

        if bandwidth_gb is not None:
            if allowance is None:
                complete = False
                status = "incomplete_included_bandwidth_unknown"
            else:
                billable_gb = max(D(0), D(bandwidth_gb) - allowance)
                if billable_gb == 0:
                    bandwidth_charge = D(0)
                    status = "complete_within_included_allowance"
                elif bandwidth_usd_per_gb is None:
                    complete = False
                    status = "incomplete_overage_rate_unknown"
                else:
                    bandwidth_charge = billable_gb * D(bandwidth_usd_per_gb)
                    status = "complete_user_supplied_overage_rate"

        known_monthly = modeled_ip + (bandwidth_charge or D(0))
        tax = known_monthly * D(tax_rate)
        monthly_total = known_monthly + tax
        row: Dict[str, Any] = {
            "provider": key,
            "provider_name": provider["name"],
            "ip_kind": ip_kind,
            "ips": ips,
            "published_100ip_monthly_usd": money(D(tier["monthly_100"])),
            "modeled_ip_monthly_usd": money(modeled_ip),
            "exact_published_tier": ips == 100,
            "included_gb_total": money(allowance),
            "included_gb_source": allowance_source,
            "requested_bandwidth_gb": money(D(bandwidth_gb)) if bandwidth_gb is not None else None,
            "billable_gb": money(billable_gb),
            "bandwidth_charge_usd": money(bandwidth_charge),
            "known_monthly_floor_usd": money(known_monthly),
            "tax_scenario_usd": money(tax),
            "monthly_total_scenario_usd": money(monthly_total),
            "horizon_months": months,
            "horizon_total_scenario_usd": money(monthly_total * D(months)),
            "complete_for_requested_bandwidth": complete,
            "status": status,
            "tax_status": provider["tax_status"],
        }
        if tier.get("displayed_bandwidth_note"):
            row["bandwidth_note"] = tier["displayed_bandwidth_note"]
        rows.append(row)
    return rows


def _fixed_tier_quote(tiers: List[tuple], gb: Decimal,
                      payg_fallback: Optional[Decimal] = None) -> Dict[str, Any]:
    for plan_gb, monthly in tiers:
        if gb <= D(plan_gb):
            exact = gb == D(plan_gb)
            return {
                "plan_gb": plan_gb,
                "usage_value_usd": monthly if exact else None,
                "monthly_charge_usd": monthly,
                "status": "exact_published_tier" if exact else "smallest_covering_published_tier",
                "rounded_up": not exact,
                "rate_mode": "fixed_plan",
            }
    if payg_fallback is not None:
        return {
            "plan_gb": None,
            "usage_value_usd": money(gb * D(payg_fallback)),
            "monthly_charge_usd": money(gb * D(payg_fallback)),
            "status": "payg_linear_model",
            "rounded_up": False,
            "rate_mode": "payg",
        }
    return {
        "plan_gb": None,
        "usage_value_usd": None,
        "monthly_charge_usd": None,
        "status": "unknown_beyond_published_fixed_tiers",
        "rounded_up": False,
        "rate_mode": "unknown",
    }


def quote_residential(*, gbs: List[Decimal], bright_rate_mode: str = "displayed",
                      tax_rate: Decimal = Decimal("0"), months: int = 1) -> List[Dict[str, Any]]:
    if bright_rate_mode not in ("displayed", "base"):
        raise ValueError("bright_rate_mode must be displayed or base")
    validate_inputs(tax_rate=tax_rate, months=months, residential_gbs=gbs)
    rows: List[Dict[str, Any]] = []
    for gb in gbs:
        for key, provider in PROVIDERS.items():
            model = provider["residential"]
            kind = model["kind"]
            usage_value: Optional[Decimal] = None
            monthly_charge: Optional[Decimal] = None
            horizon_charge: Optional[Decimal] = None
            status = "complete"
            plan_gb: Optional[float] = None
            rate_mode = kind
            notes = ""

            if kind == "fixed_tiers":
                q = _fixed_tier_quote(model["tiers"], gb, model.get("payg_rate"))
                monthly_charge = D(q["monthly_charge_usd"]) if q["monthly_charge_usd"] is not None else None
                usage_value = D(q["usage_value_usd"]) if q["usage_value_usd"] is not None else None
                plan_gb = q["plan_gb"]
                status = q["status"]
                rate_mode = q["rate_mode"]
                horizon_charge = monthly_charge * D(months) if monthly_charge is not None else None
            elif kind == "payg":
                displayed = D(model["displayed_rate"])
                base = D(model["base_rate"])
                displayed_months = int(model["displayed_rate_months"])
                rate = displayed if bright_rate_mode == "displayed" else base
                monthly_charge = gb * rate
                usage_value = monthly_charge
                rate_mode = f"payg_{bright_rate_mode}_rate"
                horizon_charge = monthly_charge * D(months)
                if bright_rate_mode == "displayed" and months > displayed_months:
                    horizon_charge = (gb * displayed * D(displayed_months)
                                      + gb * base * D(months - displayed_months))
                    status = "blended_after_displayed_rate_period"
                    notes = f"{displayed_months} displayed-rate months, then ${base}/GB base rate"
                else:
                    status = "payg_linear_from_displayed_rate" if bright_rate_mode == "displayed" else "payg_linear_from_base_rate"
            elif kind == "credit_bands":
                selected = None
                for max_gb, rate, plan_floor in model["bands"]:
                    if gb <= D(max_gb):
                        selected = (D(rate), D(plan_floor), max_gb)
                        break
                if selected is None:
                    usage_value = gb * D(model["large_rate"])
                    monthly_charge = None
                    horizon_charge = None
                    rate_mode = "credit_band_plan_floor_unknown"
                    status = "incomplete_monthly_plan_floor_unknown"
                    notes = "published usage rate exists, but the required subscription floor is unknown"
                else:
                    rate, plan_floor, max_gb = selected
                    usage_value = gb * rate
                    monthly_charge = plan_floor
                    horizon_charge = plan_floor * D(months)
                    rate_mode = "credit_band"
                    status = "monthly_plan_floor_applies"
                    notes = f"${rate}/GB band through {max_gb} GB; ${plan_floor} monthly credit plan floor"

            known_monthly = monthly_charge if monthly_charge is not None else D(0)
            tax = known_monthly * D(tax_rate)
            monthly_total = known_monthly + tax
            horizon_total = (horizon_charge * (D(1) + D(tax_rate))) if horizon_charge is not None else None
            rows.append({
                "provider": key,
                "provider_name": provider["name"],
                "requested_gb": money(gb),
                "plan_gb": plan_gb,
                "billing_model": rate_mode,
                "published_usage_value_usd": money(usage_value),
                "monthly_charge_usd": money(monthly_charge),
                "tax_scenario_usd": money(tax),
                "monthly_total_scenario_usd": money(monthly_total) if monthly_charge is not None else None,
                "horizon_months": months,
                "horizon_total_scenario_usd": money(horizon_total),
                "status": status,
                "tax_status": provider["tax_status"],
                "notes": notes,
            })
    return rows


def markdown_table(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return ""
    headers = list(rows[0].keys())
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join("unknown" if row[h] is None else str(row[h]) for h in headers) + " |")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=("dedicated", "residential", "all"), default="dedicated")
    p.add_argument("--ips", type=int, default=100, help="number of dedicated IPs (default: 100)")
    p.add_argument("--ip-kind", choices=("dc", "isp"), default="dc")
    p.add_argument("--bandwidth-gb", type=str, default=None)
    p.add_argument("--included-gb-override", type=str, default=None,
                   help="scenario-only total included GB for providers whose mapping is unknown")
    p.add_argument("--bandwidth-usd-per-gb", type=str, default=None,
                   help="scenario-only overage rate for explicitly modeled excess transfer")
    p.add_argument("--residential-gb", nargs="+", type=str, default=["10", "100"])
    p.add_argument("--bright-rate", choices=("displayed", "base"), default="displayed")
    p.add_argument("--tax-rate", "--vat-rate", dest="tax_rate", type=str, default="0",
                   help="uniform tax scenario as a fraction, e.g. 0.20; it is not a tax ruling")
    p.add_argument("--months", type=int, default=1)
    p.add_argument("--json", action="store_true")
    p.add_argument("--selftest", action="store_true")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.selftest:
        return run_selftest()
    try:
        tax_rate = D(args.tax_rate)
        bandwidth = D(args.bandwidth_gb) if args.bandwidth_gb is not None else None
        override = D(args.included_gb_override) if args.included_gb_override is not None else None
        bw_rate = D(args.bandwidth_usd_per_gb) if args.bandwidth_usd_per_gb is not None else None
        gbs = [D(x) for x in args.residential_gb]
        validate_inputs(ips=args.ips, bandwidth_gb=bandwidth, tax_rate=tax_rate,
                        months=args.months, residential_gbs=gbs)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    result: Dict[str, Any] = {
        "capture_date": CAPTURE_DATE,
        "currency": "USD",
        "parameters": {
            "mode": args.mode,
            "ips": args.ips,
            "ip_kind": args.ip_kind,
            "bandwidth_gb": args.bandwidth_gb,
            "included_gb_override": args.included_gb_override,
            "bandwidth_usd_per_gb": args.bandwidth_usd_per_gb,
            "residential_gb": args.residential_gb,
            "bright_rate": args.bright_rate,
            "tax_rate_uniform_scenario": str(tax_rate),
            "months": args.months,
        },
        "caveats": [
            "Only public list prices captured on 2026-12-24 are modeled.",
            "Non-100 IP counts linearly scale the published 100-IP tier and are estimates, not checkout quotes.",
            "Unknown included bandwidth is never silently treated as zero or unlimited.",
            "Tax is a user-supplied uniform sensitivity scenario, not a tax determination.",
        ],
    }
    if args.mode in ("dedicated", "all"):
        result["dedicated"] = quote_dedicated(
            ip_kind=args.ip_kind, ips=args.ips, bandwidth_gb=bandwidth,
            included_gb_override=override, bandwidth_usd_per_gb=bw_rate,
            tax_rate=tax_rate, months=args.months,
        )
    if args.mode in ("residential", "all"):
        result["residential"] = quote_residential(
            gbs=gbs, bright_rate_mode=args.bright_rate,
            tax_rate=tax_rate, months=args.months,
        )

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Proxy TCO model — official pages captured {CAPTURE_DATE} (USD)\n")
        if "dedicated" in result:
            print("## Dedicated static IPs")
            print(markdown_table(result["dedicated"]))
            print()
        if "residential" in result:
            print("## Residential bandwidth")
            print(markdown_table(result["residential"]))
            print()
        print("Caveats:")
        for item in result["caveats"]:
            print(f"- {item}")
    return 0


class CalculatorTests(unittest.TestCase):
    def test_dedicated_100_dc_prices(self):
        rows = {r["provider"]: r for r in quote_dedicated(ip_kind="dc", ips=100)}
        self.assertEqual(rows["webshare"]["modeled_ip_monthly_usd"], 119.00)
        self.assertEqual(rows["brightdata"]["modeled_ip_monthly_usd"], 170.00)
        self.assertEqual(rows["oxylabs"]["modeled_ip_monthly_usd"], 145.00)
        self.assertEqual(rows["decodo"]["modeled_ip_monthly_usd"], 145.00)
        self.assertTrue(all(r["exact_published_tier"] for r in rows.values()))

    def test_dedicated_100_isp_prices(self):
        rows = {r["provider"]: r for r in quote_dedicated(ip_kind="isp", ips=100)}
        self.assertEqual(rows["webshare"]["modeled_ip_monthly_usd"], 178.50)
        self.assertEqual(rows["brightdata"]["modeled_ip_monthly_usd"], 275.00)
        self.assertEqual(rows["oxylabs"]["modeled_ip_monthly_usd"], 260.00)
        self.assertEqual(rows["decodo"]["modeled_ip_monthly_usd"], 260.00)

    def test_non_100_ips_are_flagged_as_linear_estimate(self):
        rows = {r["provider"]: r for r in quote_dedicated(ip_kind="dc", ips=50)}
        self.assertEqual(rows["webshare"]["modeled_ip_monthly_usd"], 59.50)
        self.assertFalse(rows["webshare"]["exact_published_tier"])

    def test_bright_bundled_allowance_at_10000gb(self):
        rows = {r["provider"]: r for r in quote_dedicated(
            ip_kind="dc", ips=100, bandwidth_gb=D("10000"))}
        row = rows["brightdata"]
        self.assertEqual(row["included_gb_total"], 10000.0)
        self.assertEqual(row["billable_gb"], 0.0)
        self.assertEqual(row["monthly_total_scenario_usd"], 170.00)
        self.assertTrue(row["complete_for_requested_bandwidth"])

    def test_bright_overage_scenario(self):
        rows = {r["provider"]: r for r in quote_dedicated(
            ip_kind="dc", ips=100, bandwidth_gb=D("10500"),
            bandwidth_usd_per_gb=D("0.05"))}
        row = rows["brightdata"]
        self.assertEqual(row["billable_gb"], 500.0)
        self.assertEqual(row["bandwidth_charge_usd"], 25.00)
        self.assertEqual(row["monthly_total_scenario_usd"], 195.00)

    def test_unknown_allowance_is_not_silently_included(self):
        rows = {r["provider"]: r for r in quote_dedicated(
            ip_kind="dc", ips=100, bandwidth_gb=D("10000"),
            bandwidth_usd_per_gb=D("0.05"))}
        row = rows["webshare"]
        self.assertFalse(row["complete_for_requested_bandwidth"])
        self.assertEqual(row["known_monthly_floor_usd"], 119.00)
        self.assertEqual(row["status"], "incomplete_included_bandwidth_unknown")

    def test_user_override_is_explicit(self):
        rows = {r["provider"]: r for r in quote_dedicated(
            ip_kind="dc", ips=100, bandwidth_gb=D("1000"),
            included_gb_override=D("250"), bandwidth_usd_per_gb=D("0.05"))}
        row = rows["webshare"]
        self.assertTrue(row["complete_for_requested_bandwidth"])
        self.assertEqual(row["included_gb_total"], 250.0)
        self.assertIn("scenario override", row["included_gb_source"])
        self.assertEqual(row["monthly_total_scenario_usd"], 156.50)

    def test_tax_scenario_and_horizon(self):
        rows = {r["provider"]: r for r in quote_dedicated(
            ip_kind="dc", ips=100, tax_rate=D("0.10"), months=12)}
        self.assertEqual(rows["webshare"]["tax_scenario_usd"], 11.90)
        self.assertEqual(rows["webshare"]["horizon_total_scenario_usd"], 1570.80)

    def test_webshare_residential_fixed_tiers(self):
        rows = {r["requested_gb"]: r for r in quote_residential(gbs=[D("10"), D("100")], months=1)
                if r["provider"] == "webshare"}
        self.assertEqual(rows[10.0]["monthly_charge_usd"], 27.50)
        self.assertEqual(rows[100.0]["monthly_charge_usd"], 225.00)

    def test_decodo_residential_fixed_tiers(self):
        rows = {r["requested_gb"]: r for r in quote_residential(gbs=[D("10"), D("100")], months=1)
                if r["provider"] == "decodo"}
        self.assertEqual(rows[10.0]["monthly_charge_usd"], 35.00)
        self.assertEqual(rows[100.0]["monthly_charge_usd"], 275.00)

    def test_bright_residential_displayed_and_base(self):
        rows = {r["requested_gb"]: r for r in quote_residential(gbs=[D("10"), D("100")], months=1)
                if r["provider"] == "brightdata"}
        self.assertEqual(rows[10.0]["monthly_charge_usd"], 40.00)
        self.assertEqual(rows[100.0]["monthly_charge_usd"], 400.00)
        base_rows = [r for r in quote_residential(gbs=[D("10")], bright_rate_mode="base")
                     if r["provider"] == "brightdata"]
        self.assertEqual(base_rows[0]["monthly_charge_usd"], 80.00)

    def test_bright_horizon_blends_after_three_months(self):
        row = [r for r in quote_residential(gbs=[D("10")], months=12)
               if r["provider"] == "brightdata"][0]
        self.assertEqual(row["status"], "blended_after_displayed_rate_period")
        self.assertEqual(row["horizon_total_scenario_usd"], 840.00)

    def test_oxylabs_credit_bands_and_plan_floor(self):
        rows = {r["requested_gb"]: r for r in quote_residential(gbs=[D("10"), D("100")], months=1)
                if r["provider"] == "oxylabs"}
        self.assertEqual(rows[10.0]["published_usage_value_usd"], 40.00)
        self.assertEqual(rows[10.0]["monthly_charge_usd"], 100.00)
        self.assertEqual(rows[100.0]["published_usage_value_usd"], 350.00)
        self.assertEqual(rows[100.0]["monthly_charge_usd"], 500.00)

    def test_decodo_above_fixed_tier_uses_payg_linear_model(self):
        row = [r for r in quote_residential(gbs=[D("1200")])
               if r["provider"] == "decodo"][0]
        self.assertEqual(row["monthly_charge_usd"], 4800.00)
        self.assertEqual(row["status"], "payg_linear_model")

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            quote_dedicated(ip_kind="dc", ips=0)
        with self.assertRaises(ValueError):
            quote_dedicated(ip_kind="dc", ips=100, tax_rate=D("1.5"))
        with self.assertRaises(ValueError):
            quote_residential(gbs=[D("0")])

    def test_non_finite_values_raise(self):
        with self.assertRaises(ValueError):
            D("NaN")
        with self.assertRaises(ValueError):
            D("Infinity")

    def test_json_mode_is_machine_readable(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = main(["--ips", "100", "--ip-kind", "dc", "--json"])
        self.assertEqual(rc, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["capture_date"], CAPTURE_DATE)
        self.assertEqual(len(payload["dedicated"]), 4)


def run_selftest() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CalculatorTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
