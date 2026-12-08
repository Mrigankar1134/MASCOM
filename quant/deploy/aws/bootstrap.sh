#!/usr/bin/env bash
# One-time setup of the quantmodel server on an Ubuntu 24.04 EC2 instance.
#
#   curl -O <raw URL of this file>   (or copy it over)
#   sudo bash bootstrap.sh <git repo URL> [branch] [s3 bucket]
#
# Installs Python, clones the repo into /opt/quantmodel, creates a virtualenv,
# sets the clock to IST, creates the data folders and installs the schedule.
# It never stores credentials: Fyers secrets are read at run time from SSM
# Parameter Store (/quantmodel/fyers/*) through the instance's IAM role.
set -euo pipefail

REPO="${1:?usage: bootstrap.sh <git repo URL> [branch] [s3 bucket]}"
BRANCH="${2:-claude/busy-feynman-xagkfl}"
BUCKET="${3:-}"
APP=/opt/quantmodel
DATA=/var/lib/quantmodel
USER_NAME=quant

apt-get update -y
apt-get install -y python3 python3-venv python3-pip git util-linux
command -v aws >/dev/null || snap install aws-cli --classic   # Ubuntu 24.04 has no apt awscli
timedatectl set-timezone Asia/Kolkata

id -u "$USER_NAME" >/dev/null 2>&1 || useradd --system --create-home --shell /bin/bash "$USER_NAME"
mkdir -p "$APP" "$DATA/intraday" "$DATA/output" "$DATA/cache" /var/log/quantmodel
chown -R "$USER_NAME":"$USER_NAME" "$APP" "$DATA" /var/log/quantmodel

if [ ! -d "$APP/repo/.git" ]; then
  sudo -u "$USER_NAME" git clone --branch "$BRANCH" "$REPO" "$APP/repo"
else
  sudo -u "$USER_NAME" git -C "$APP/repo" pull --ff-only
fi
sudo -u "$USER_NAME" python3 -m venv "$APP/venv"
sudo -u "$USER_NAME" "$APP/venv/bin/pip" install --upgrade pip
sudo -u "$USER_NAME" "$APP/venv/bin/pip" install -r "$APP/repo/quant/requirements.txt"

cat > /etc/quantmodel.env <<EOF
QUANTMODEL_APP=$APP
QUANTMODEL_DATA=$DATA
QUANTMODEL_INTRADAY_STORE=$DATA/intraday
QUANTMODEL_CACHE=$DATA/cache
QUANTMODEL_S3_BUCKET=$BUCKET
EOF
chmod 644 /etc/quantmodel.env

install -m 755 "$APP/repo/quant/deploy/aws/run.sh" /usr/local/bin/quantmodel-run
install -m 644 "$APP/repo/quant/deploy/aws/quantmodel.cron" /etc/cron.d/quantmodel
systemctl restart cron

echo
echo "Installed. Next:"
echo "  1. First data load (about 2-3 hours, resumable):"
echo "       sudo -u $USER_NAME quantmodel-run backfill"
echo "  2. Track record for the daily horizons (about 1 hour):"
echo "       sudo -u $USER_NAME quantmodel-run forecast-test"
echo "  3. Logs: /var/log/quantmodel/   Schedule: /etc/cron.d/quantmodel"
