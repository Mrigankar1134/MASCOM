# Hosting quantmodel on AWS

A small always-on server that collects intraday bars every day, scans for
intraday setups during market hours, scores them on paper, publishes the
daily picks and re-tests the model every month. It never places orders.

## What to create (once)

| Resource | Setting |
|---|---|
| **EC2 instance** | Region **ap-south-1 (Mumbai)**; `t3.medium` (x86) or `t4g.medium` (ARM), 4 GB RAM; Ubuntu 24.04 LTS |
| **Disk** | 30 GB gp3 |
| **Elastic IP** | Attach one. It isn't needed for data. Brokers require a fixed IP for API orders, so you'll need it if you ever trade. |
| **S3 bucket** | Private, in ap-south-1, for nightly backups of the bar store and reports. |
| **IAM role** | Attach to the instance. Permissions: `AmazonSSMManagedInstanceCore` (to connect with Session Manager) plus `iam-policy.json` from this folder, with your bucket name and account ID filled in. |
| **Security group** | **No inbound rules** (connect with Session Manager), or SSH from your own IP only. Outbound HTTPS open. |

No AWS access keys are stored on the server; it uses its IAM role.

## Install

Connect to the instance (Session Manager or SSH), then:

```bash
curl -fsSLO https://raw.githubusercontent.com/<you>/<repo>/claude/busy-feynman-xagkfl/quant/deploy/aws/bootstrap.sh
sudo bash bootstrap.sh https://github.com/<you>/<repo>.git claude/busy-feynman-xagkfl <your-bucket>
```

The repository is private, so the instance needs read access to clone it. Use
a GitHub deploy key (read-only) or a fine-grained token with read access to
this repository only.

Then load history and build the track records. The first data load takes
about 2-3 hours and resumes if interrupted.

```bash
sudo -u quant quantmodel-run backfill        # Upstox 5-minute bars since 2022 (no login needed)
sudo -u quant quantmodel-run intraday-test
sudo -u quant quantmodel-run forecast-test   # daily horizons
```

## Schedule (IST, `quantmodel.cron`)

| When | Job |
|---|---|
| Every 5 minutes, 09:25-14:30, Mon-Fri | `scan`: intraday setups on completed bars, written to the paper ledger. Exits on NSE holidays. |
| 15:45 Mon-Fri | `collect`: add the day's bars to the store |
| 16:05 Mon-Fri | `paper`: how the day's paper setups turned out |
| 18:30 Mon-Fri | `picks`: daily-horizon calls |
| Saturday 10:00 | `review`: what the model said a month ago vs what happened |
| First Saturday of the month | `forecast-test`, `intraday-test`, `audit` |
| Sunday 09:00 | `update`: pull code changes |
| 23:30 daily | `backup`: copy the bar store and outputs to S3 |

**Logs:** `/var/log/quantmodel/<job>.log`. **Reports:** `/var/lib/quantmodel/output/`.

## Fyers (optional)

Upstox needs no login, so the server runs on Upstox. Fyers needs a browser login
every day, so it doesn't suit an unattended server. If you want it anyway:

1. Store your credentials as SecureString parameters:
   ```bash
   aws ssm put-parameter --type SecureString --name /quantmodel/fyers/APP_ID       --value 'XXXXXXXX-100'
   aws ssm put-parameter --type SecureString --name /quantmodel/fyers/SECRET_KEY   --value '...'
   aws ssm put-parameter --type SecureString --name /quantmodel/fyers/REDIRECT_URI --value 'https://127.0.0.1/'
   ```
2. On the server, write the local config from those parameters, then log in:
   ```bash
   sudo -u quant quantmodel-run fyers-env
   sudo -u quant -H bash -c 'cd /opt/quantmodel/repo/quant && /opt/quantmodel/venv/bin/python -m quantmodel fyers-login'
   ```

## Cost

At on-demand prices a `t3.medium` costs roughly US$30 a month in Mumbai
(check the current price for your account). The disk, Elastic IP and S3 add a
few dollars. Stopping the instance outside market hours is possible, but it
would miss the after-close jobs.

## If you later place orders

This kit only analyses and paper-trades. Before connecting real orders, check
your broker's and SEBI's current rules for retail API orders. These typically
cover:
- registering the static IP (hence the Elastic IP);
- a daily login;
- order-rate limits;
- price-protected orders;
- an independent square-off before the broker's own.
