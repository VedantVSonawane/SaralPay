# Hosting

**Suggested on 1 January 2027: Hostinger KVM 2 in Mumbai.** 2 CPUs, 8 GB of memory and a 100 GB disk, with a free weekly
copy of the server. Prices from Hostinger's own catalogue, before tax:

| Paid | First period | Each renewal |
| --- | --- | --- |
| Monthly | $11.99 | $24.49 |
| Yearly | $119.88 | $203.88 |

A `.in` name is $6.99 for the first year, then $9.99. A `.com` is $9.99, then $19.99.
Hostinger's shared "web hosting" plans cannot run SaralPay: it needs a VPS, because it runs in Docker.

"10 times more firms" is not only a bigger server. SaralPay holds one firm, so each firm needs its own copy.

## Putting it online

1. Buy the server, with the template **Ubuntu 24.04 with Docker**, and a domain.
2. Use SSH keys, and a firewall that opens only ports 22, 80 and 443.
3. Point the domain at the server's address.
4. On the server: `git clone https://github.com/VedantVSonawane/SaralPay`, then `sudo SaralPay/deploy/setup.sh`.
   It asks for the domain and a mailbox, sends a test email, makes random passwords and starts everything.
5. Sign in as `Administrator`, and invite the owner from the People page.
6. Keep copies of the backups on a second machine, test a restore, and point an uptime monitor at
   `/api/method/saralpay.api.health`.

To update: `git pull`, then run `setup.sh` again. It backs up first, and changes nothing if the backup fails.

## How it works

[Caddy](https://caddyserver.com/docs/automatic-https) gets and renews a free HTTPS certificate, and is the only part the
internet can reach. We tried the whole setup on our own computer with a self-made certificate: `http://` is sent to
`https://`, the sign-in cookie is marked Secure, and a visitor cannot dodge the sign-in limits by faking an address.
Not tried yet: a real server, and a real certificate.

## Other hosts we compared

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

### Earlier suggestion

**DigitalOcean in Bangalore, about $31 a month with daily copies**, to begin with. The tested setup runs there unchanged
and the data stays in India. Choose Frappe Cloud instead if nobody in the team wants to look after a Linux server:
payroll data on a server nobody updates is a real risk.
