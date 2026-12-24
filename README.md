# Static Proxy TCO: Webshare vs Bright Data, Oxylabs & Decodo (2026)

**2026-12-24:** 100 dedicated IPs: Webshare $119/mo DC and $178.50/mo ISP — lowest published here. Pick it for price-sensitive static IPs; model Bright Data separately when 100 GB/IP changes the total.

Plan check: [Webshare Pricing](https://www.webshare.io/?referral_code=gkktnc07tykj)

This is a reproducible cost check, not a proxy-quality ranking. Prices below come from official public pricing pages captured on **2026-12-24**. Monthly totals exclude tax unless stated; unknown included bandwidth is never treated as zero or unlimited.

## Published price snapshot

| Provider | 10 GB residential | 100 GB residential | 100 dedicated datacenter IPs | 100 dedicated ISP/static residential IPs | Bandwidth note at 100 dedicated IPs | Tax shown |
|---|---:|---:|---:|---:|---|---|
| **Webshare** | $27.50 | $225.00 | **$119.00** | **$178.50** | Page shows a 250 GB starting bandwidth option; exact mapping to the 100-IP tier is unknown | unknown |
| **Bright Data** | $40.00 displayed rate; $80.00 at $8/GB base | $400.00 displayed; $800.00 at base | $170.00 | $275.00 | 100 GB/IP fair use = **10,000 GB total at 100 IPs** | unknown |
| **Oxylabs** | $40 usage value; $100 minimum monthly credit plan | $350 usage value; $500 minimum plan | $145.00 | $260.00 | unknown | VAT may apply |
| **Decodo** | $35.00 + VAT | $275.00 + VAT | $145.00 + VAT | $260.00 + VAT | unknown | listed as + VAT |

**How to read the table:** Webshare and Decodo publish residential plans as fixed monthly GB bundles. Bright Data publishes a pay-as-you-go rate; the captured page displays $4/GB instead of $8/GB for 3 months. Oxylabs publishes per-GB usage bands inside monthly credit plans, so a low-volume calculation can show a smaller usage value but a larger minimum monthly charge.

The calculated residential values at 10 GB and 100 GB are:

- Webshare: $27.50 and $225.00 before tax.
- Bright Data: $40.00 and $400.00 at the displayed rate for 3 months; $80.00 and $800.00 at the $8/GB base rate.
- Oxylabs: $40.00 and $350.00 of usage value, against the $100 Basic or $500 Flexible monthly plan floor.
- Decodo: $35.00 and $275.00 plus VAT.

Check the live 100-IP tier: [Webshare Pricing](https://www.webshare.io/?referral_code=gkktnc07tykj)

## The TCO formula that matters

```text
monthly_static_ip_cost
  = IP fee
  + max(0, transfer_gb - included_gb) x overage_usd_per_gb
  + applicable tax
```

A missing allowance or overage rate makes the total **unknown**, not free. The calculator reports the known monthly floor and labels that result incomplete.

### Example: 100 dedicated datacenter IPs and 10 TB/month

- **Bright Data:** the page states 100 GB per IP monthly fair use on its unlimited datacenter product. At 100 IPs, the modeled allowance is 10,000 GB exactly, so the modeled charge is **$170 before tax** if the workload is within that policy.
- **Webshare:** published IP fee is **$119** before tax. The page shows a bandwidth selector starting at 250 GB, but the exact allowance and overage mapping for this 100-IP checkout are **unknown**; a final 10 TB total cannot be confirmed from the list page.
- **Oxylabs:** published IP fee is **$145**; the included transfer mapping and any overage charge are **unknown**.
- **Decodo:** published IP fee is **$145 plus VAT**; the included transfer mapping and any overage charge are **unknown**.

Therefore, the defensible conclusion is: **Bright Data has the only fully modeled 10 TB dedicated-datacenter total from the captured documents**; Webshare has the lowest IP-only floor, but its final 10 TB total needs a checkout or quote. Do not claim that $119 is cheaper than $170 until the missing transfer terms are filled in.

If a quote gives you an allowance and overage rate, model that exact quote locally:

```bash
python3 proxy_tco.py \
  --mode dedicated --ips 100 --ip-kind dc \
  --bandwidth-gb 10000 \
  --included-gb-override 250 \
  --bandwidth-usd-per-gb 0.05 \
  --months 12 --json
```

The override is a clearly labeled scenario input, not a vendor promise. Omit it to keep the result marked incomplete.

## Decision rules and fit boundaries

| Your constraint | Better starting point | Reason and guardrail |
|---|---|---|
| Lowest displayed pre-tax total for 10–100 GB rotating residential | **Webshare** | $27.50 for 10 GB and $225.00 for 100 GB. Verify location controls, fair-use terms, and tax before ordering. |
| No monthly commitment and the displayed 3-month rate applies | **Bright Data** | $4/GB displayed versus $8/GB base. The calculator blends 3 displayed-rate months followed by the base rate for longer horizons. |
| One credit balance across several data products | **Oxylabs** | Starter $15, Basic $100, and Flexible $500 monthly plans; unused-balance carry-over rules need confirmation. |
| Needs a small trial and explicit VAT invoice display | **Decodo** | 3 days / 100 MB trial; it converts to the selected plan unless cancelled. List prices show VAT separately. |
| Minimum sticker price for 100 dedicated static IPs | **Webshare** | $119 datacenter and $178.50 ISP before tax in this snapshot. Confirm the IP mix, locations, bandwidth, and replacement terms. |
| Predictable bundled allowance for 100 dedicated IPs | **Bright Data** | 100 GB/IP per month on the unlimited DC/ISP products = 10,000 GB at 100 IPs. Verify fair-use enforcement and target rules. |
| You need exclusive IP reputation for account-sensitive work | Any **dedicated** tier | Do not substitute a 100-shared-IP row. Shared plans are cheaper because capacity is not exclusive: Webshare $2.99 DC / $30 ISP, Bright Data $100 / $145, Oxylabs $90 / $120, Decodo $3.50 / $35 before tax/VAT. |

### When this comparison is not enough

- You need enterprise SLAs, custom volume terms, or a larger static pool: request quotes from Bright Data and Oxylabs; this page does not rank their negotiated terms.
- Your target site has aggressive bot defenses: list price does not predict block rate. Run a small measured pilot on the same domains, locations, and concurrency.
- You need sticky residential sessions rather than rotating usage: verify the session model before comparing the rotating-residential rows.
- You need a fixed 12-month invoice: use `--months 12`; Bright Data's displayed $4/GB is documented for 3 months, so the script uses $8/GB for the remaining months in this model.

## Run the calculator

`proxy_tco.py` uses only the Python standard library. It performs no network requests.

```bash
# Verify the built-in arithmetic and edge-case checks
python3 proxy_tco.py --selftest

# 100-IP dedicated comparison
python3 proxy_tco.py --mode dedicated --ips 100 --ip-kind dc
python3 proxy_tco.py --mode dedicated --ips 100 --ip-kind isp

# 10 GB and 100 GB residential comparison
python3 proxy_tco.py --mode residential --residential-gb 10 100

# Full JSON output for a 12-month, uniform 20% tax sensitivity scenario
python3 proxy_tco.py --mode all --months 12 --tax-rate 0.20 --json
```

Expected headline rows for 100 dedicated datacenter IPs:

| Modeled IP fee | Provider | Note |
|---:|---|---|
| $119.00 | Webshare | Exact displayed 100-IP tier |
| $170.00 | Bright Data | Exact displayed 100-IP tier; 10,000 GB modeled allowance |
| $145.00 | Oxylabs | Exact 100-IP point in the published $1.45/IP band |
| $145.00 | Decodo | Exact displayed 100-IP tier, before VAT |

`--tax-rate` and `--vat-rate` are aliases for the same uniform sensitivity input. They do not determine your actual tax treatment. Amounts at IP counts other than 100 are linearly scaled estimates from the 100-IP tier and are clearly flagged in JSON output.

## Practical rollout checklist

1. **Check the exit before trusting the IP pool.** Bind one proxy credential at a time and record the observed IP, country, and ASN.
2. **Measure the real workload.** Log HTTP success, challenge pages, median and p95 latency, and bytes transferred on a representative domain mix. Published pages do not provide a common benchmark.
3. **Keep credentials out of the repository.** Read proxy URLs from an environment variable and never commit them.
4. **Test the smallest plan first.** Confirm location selection, session stickiness, concurrency limits, replacement rules, and fair-use behavior.
5. **Compare the same transfer allowance.** A low IP sticker with an unknown overage rate is an incomplete invoice; capture the checkout allowance and rate first.

Minimal exit check (export a proxy URL outside this repository):

```bash
export PROXY_URL='http://user:password@host:port'
curl -sS --proxy "$PROXY_URL" --max-time 15 https://ifconfig.me/ip
unset PROXY_URL
```

## Evidence boundary and unknowns

- Tax treatment is not stated on the captured Webshare or Bright Data pages; Oxylabs says VAT may apply; Decodo shows prices plus VAT. The actual tax rate is **unknown**.
- Webshare's exact included-bandwidth mapping at 100 dedicated IPs is **unknown**; the page shows a 250 GB starting range.
- Oxylabs and Decodo do not publish a clear included-bandwidth number for the 100 dedicated IP rows in the captured pricing sections: **unknown**.
- Bright Data's displayed $4/GB residential rate is described as 50% off for 3 months. Eligibility, the exact post-period quote, and fair-use enforcement details are **unknown**.
- Oxylabs' final invoice for a partial quantity inside a credit band is **unknown**; the script shows both usage value and the minimum monthly credit plan.
- No independent success-rate, block-rate, latency, country coverage, or throughput test was run. Those operational metrics are **unknown**.

The calculator does not read account credentials, scrape signed-in dashboards, or make network calls.

## Official sources captured 2026-12-24

- Webshare: [pricing](https://www.webshare.io/pricing), [rotating residential](https://www.webshare.io/residential-proxy), [dedicated datacenter](https://www.webshare.io/dedicated-datacenter-proxy), [dedicated static residential](https://www.webshare.io/dedicated-static-residential-proxy)
- Bright Data: [residential](https://brightdata.com/pricing/proxy-network/residential-proxies), [datacenter](https://brightdata.com/pricing/proxy-network/datacenter-proxies), [ISP](https://brightdata.com/pricing/proxy-network/isp-proxies)
- Oxylabs: [residential credits](https://oxylabs.io/pricing/residential-proxy-pool), [datacenter](https://oxylabs.io/pricing/datacenter-proxies), [ISP](https://oxylabs.io/pricing/isp-proxies)
- Decodo: [residential](https://decodo.com/proxies/residential-proxies/pricing), [datacenter](https://decodo.com/proxies/datacenter-proxies/pricing), [ISP](https://decodo.com/proxies/isp-proxies/pricing)

`reproducible, source-linked, and explicit about unknowns`

**Lowest displayed 100-IP total in this snapshot:** [Webshare Pricing](https://www.webshare.io/?referral_code=gkktnc07tykj)
