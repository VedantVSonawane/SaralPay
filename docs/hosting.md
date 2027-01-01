# Hosting plan

Compared on 1 January 2027. Nobody has signed up for anything. Prices are from each provider's own pages, before tax, and
change often, so check them again before choosing.

SaralPay used about 0.6 GB of memory when idle. We suggest 4 GB, because building and busy days need more.

| | DigitalOcean, Bangalore | AWS Lightsail, Mumbai | Frappe Cloud |
| --- | --- | --- | --- |
| What you get | A Linux server, 4 GB and 2 CPUs | A Linux server, 4 GB and 2 CPUs | Frappe run for you |
| Price a month | [$24](https://www.digitalocean.com/pricing/droplets) | [$24](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html) | [From ₹820 for a site, or ₹3,600 for a server](https://frappe.io/cloud/pricing) |
| Daily copies of the server | [30% more](https://docs.digitalocean.com/products/backups/details/pricing/), so about $7 | [$0.05 per GB a month](https://aws.amazon.com/lightsail/faq/) | Included, and kept elsewhere |
| If use grows a lot | $48 for 8 GB and 4 CPUs | $44 for 8 GB and 2 CPUs | A larger plan |
| HTTPS | You add it, free with Caddy | You add it, free with Caddy | Included |
| Our Docker setup | Runs as it is | Runs as it is | Not used. The app must be repackaged first |
| Updates and repairs | You | You | Mostly them |

Not confirmed: which Frappe Cloud site plan allows our own app. Its page lists custom apps, but the cheapest plan may not
include them. Ask before paying. Lightsail's price page does not show Mumbai separately.

## Suggestion

**DigitalOcean in Bangalore, about $31 a month with daily copies**, to begin with. The tested setup runs there unchanged
and the data stays in India. Choose Frappe Cloud instead if nobody in the team wants to look after a Linux server:
payroll data on a server nobody updates is a real risk.

"10 times more firms" is not only a bigger server. SaralPay holds one firm, so each firm needs its own copy.

## HTTPS

You need a domain name, a yearly cost. Then either:

- **Caddy on the same server (suggested).** It [gets and renews a free certificate by itself](https://caddyserver.com/docs/automatic-https).
  It passes requests to SaralPay on port 8200, which stays closed to the internet.
- **Cloudflare in front.** It adds protection against floods of traffic, but Cloudflare can then read the payroll pages.

## Steps, once your team has chosen

1. Create the server and point the domain at it. Open only ports 80, 443 and SSH, with SSH keys and no password.
2. Keep `SAMPLE_DATA=0`, and set `SITE_URL=https://your-domain` and real mail settings in `deploy/.env`.
3. Start SaralPay and Caddy, and check that the sign-in cookie is marked Secure.
4. Sign in as `Administrator`, and invite the owner from the People page.
5. Send backups to a second place, test a restore, and point an uptime monitor at the health address.
6. Keep a second small copy with made-up data, and try each update there first.

`setup.ps1` is for Windows, so a Linux version of it is needed. Steps 1 to 6 have not been tried.
