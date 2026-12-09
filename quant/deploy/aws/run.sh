#!/usr/bin/env bash
# quantmodel-run <job>: run one scheduled job with the right environment,
# a lock so the same job never overlaps itself, and a timestamped log.
set -uo pipefail
set -a; . /etc/quantmodel.env; set +a
export PATH="/usr/local/bin:/usr/bin:/bin:/snap/bin:$PATH"

JOB="${1:?usage: quantmodel-run <job>}"
cd "$QUANTMODEL_APP/repo/quant"
PY="$QUANTMODEL_APP/venv/bin/python"
LOG="/var/log/quantmodel/$JOB.log"
export OMP_NUM_THREADS=2
# Upstox read-only analytics token (optional): loaded from SSM for this job only, never written to disk.
UT=$(aws ssm get-parameter --with-decryption --name /quantmodel/upstox/ACCESS_TOKEN \
     --query Parameter.Value --output text 2>/dev/null) && [ -n "$UT" ] && export UPSTOX_ACCESS_TOKEN="$UT"
unset UT
# Optional language-model key (fail-open helpers): only for the jobs that use it, never written to disk.
case "$JOB" in
  news-report|plan|sync-trades|llm-check)
    for k in API_KEY PROVIDER MODEL NOTE_PASSWORD; do
      v=$(aws ssm get-parameter --with-decryption --name "/quantmodel/llm/$k" --query Parameter.Value --output text 2>/dev/null) \
        && [ -n "$v" ] && [ "$v" != "None" ] && case $k in API_KEY) export QUANTMODEL_LLM_KEY="$v";;
                                       PROVIDER) export QUANTMODEL_LLM_PROVIDER="$v";; MODEL) export QUANTMODEL_LLM_MODEL="$v";;
                                       NOTE_PASSWORD) export QUANTMODEL_NOTE_PASSWORD="$v";; esac
    done; unset v ;;
esac
# Outputs (reports, ledgers, model files) live on the data disk, not in the repo checkout.
mkdir -p "$QUANTMODEL_DATA/output"
[ -L output ] || { rm -rf output; ln -s "$QUANTMODEL_DATA/output" output; }

# Fyers credentials, only if a job asks for them (stored in SSM Parameter Store).
fyers_env() {
  mkdir -p "$HOME/.quantmodel" && chmod 700 "$HOME/.quantmodel"
  {
    for k in APP_ID SECRET_KEY REDIRECT_URI; do
      v=$(aws ssm get-parameter --with-decryption --name "/quantmodel/fyers/$k" --query Parameter.Value --output text)
      echo "FYERS_$k=$v"
    done
  } > "$HOME/.quantmodel/fyers.env"
  chmod 600 "$HOME/.quantmodel/fyers.env"
}

run() {
  echo "=== $(date '+%F %T %Z') $JOB: $* ===" >> "$LOG"
  flock -n "/tmp/quantmodel-$JOB.lock" "$PY" -m quantmodel "$@" >> "$LOG" 2>&1
  echo "=== exit $? ===" >> "$LOG"
}

case "$JOB" in
  backfill)      run intraday-collect --source upstox --start 2022-01-01 ;;
  collect)       run intraday-collect --source upstox --start "$(date -d '-10 days' +%F)" ;;
  scan)          run intraday-scan --source upstox ;;
  paper)         run intraday-paper ;;
  intraday-test) run intraday-test ;;
  picks)         run picks --universe india ;;
  plan)          run plan ;;
  web)           QUANTMODEL_WEB_DATA=/var/www/quantmodel/data run web-export --daily ;;   # the site's daily data
  sync-trades)                     # tradebooks from s3://<bucket>/trades/ and from the website's drop zone
    inbox="$QUANTMODEL_DATA/trades"; mkdir -p "$inbox"; touch "$inbox/processed.txt"
    tlog="$QUANTMODEL_DATA/output/trades_log.jsonl"
    apply_one() {                    # $1 = local file, $2 = source label
      local f="$1" name; name=$(basename "$f")
      echo "=== $(date '+%F %T %Z') sync-trades $f ===" >> "$LOG"
      if out=$("$PY" -m quantmodel sync-trades "$f" 2>&1); then
        echo "$out" >> "$LOG"
        echo "{\"at\": \"$(date '+%F %T')\", \"file\": \"$name\", \"source\": \"$2\", \"ok\": true}" >> "$tlog"; return 0
      else
        echo "$out" >> "$LOG"
        msg=$(echo "$out" | tail -1 | tr -d '"\\' | cut -c1-200)
        echo "{\"at\": \"$(date '+%F %T')\", \"file\": \"$name\", \"source\": \"$2\", \"ok\": false, \"message\": \"$msg\"}" >> "$tlog"; return 1
      fi
    }
    changed=0
    for key in $(aws s3 ls "s3://${QUANTMODEL_S3_BUCKET}/trades/" | awk '{print $4}' | grep -iE '\.(csv|pdf|txt)$' | sort); do
      grep -qxF "$key" "$inbox/processed.txt" && continue
      aws s3 cp --only-show-errors "s3://${QUANTMODEL_S3_BUCKET}/trades/$key" "$inbox/$key" >> "$LOG" 2>&1 || continue
      apply_one "$inbox/$key" s3; echo "$key" >> "$inbox/processed.txt"; changed=1
    done
    drop=/var/lib/quantmodel/upload/trades
    for f in "$drop"/*.csv "$drop"/*.pdf; do
      [ -f "$f" ] || continue
      key="web-$(basename "$f")"; grep -qxF "$key" "$inbox/processed.txt" && continue
      cp "$f" "$inbox/$key" && apply_one "$inbox/$key" website; echo "$key" >> "$inbox/processed.txt"; changed=1
    done
    [ "$changed" = 1 ] && QUANTMODEL_WEB_DATA=/var/www/quantmodel/data run web-export --daily
    true ;;
  web-deploy)                                                    # new site build from S3, then fresh data
    tmp=$(mktemp -d)
    if aws s3 cp --only-show-errors "s3://${QUANTMODEL_S3_BUCKET}/code/web.tar.gz" "$tmp/web.tar.gz" >> "$LOG" 2>&1; then
      mkdir -p "$tmp/x" && tar -xzf "$tmp/web.tar.gz" -C "$tmp/x" && \
        rsync -a --delete "$tmp/x/" /var/www/quantmodel/ >> "$LOG" 2>&1
      QUANTMODEL_WEB_DATA=/var/www/quantmodel/data run web-export --daily
    fi
    rm -rf "$tmp" ;;                     # the rebalance sheet (uses output/upgrades/holdings.json)
  news)          run news-collect ;;
  news-report)   run news-report ;;
  llm-check)     run llm-check ;;
  review)        run review --universe india ;;
  forecast-test) run forecast-test --universe india ;;
  audit)         run audit --universe india ;;
  track-train)   run track-train ;;
  track-snapshot) run track-snapshot --source auto ;;       # Upstox (seconds); Fyers only as a fallback
  track-report)  run track-report --source combined && run track-report --all ;;   # full Upstox-vs-Fyers check
  update)
    if [ -n "${QUANTMODEL_CODE_S3:-}" ]; then      # code delivered as a tarball in S3
      tmp=$(mktemp -d)
      if aws s3 cp --only-show-errors "$QUANTMODEL_CODE_S3" "$tmp/code.tar.gz" >> "$LOG" 2>&1; then
        mkdir -p "$tmp/x" && tar -xzf "$tmp/code.tar.gz" -C "$tmp/x" && \
          rsync -a --delete --exclude output --exclude .cache "$tmp/x/" "$QUANTMODEL_APP/repo/" >> "$LOG" 2>&1
        chmod 755 "$QUANTMODEL_APP/repo/quant/deploy/aws/run.sh"
        "$QUANTMODEL_APP/venv/bin/pip" install -q -r "$QUANTMODEL_APP/repo/quant/requirements.txt" >> "$LOG" 2>&1
      fi
      rm -rf "$tmp"
    else
      git -C "$QUANTMODEL_APP/repo" pull --ff-only >> "$LOG" 2>&1
    fi ;;
  backup)
    if [ -n "${QUANTMODEL_S3_BUCKET:-}" ]; then
      aws s3 sync "$QUANTMODEL_INTRADAY_STORE" "s3://$QUANTMODEL_S3_BUCKET/intraday/" --only-show-errors >> "$LOG" 2>&1
      aws s3 sync "$QUANTMODEL_DATA/output" "s3://$QUANTMODEL_S3_BUCKET/output/" --only-show-errors >> "$LOG" 2>&1
    fi ;;
  fyers-env)     fyers_env ;;
  fyers-url)     fyers_env; "$PY" -m quantmodel fyers-login --print-url ;;
  fyers-code)    "$PY" -m quantmodel fyers-login --code "${2:?redirect address}" >> "$LOG" 2>&1 && echo "Fyers connected for today." ;;
  fyers-auto)
    # Picks up today's Fyers login: you save the redirect address in SSM as
    # /quantmodel/fyers/AUTH_REDIRECT (CloudShell, hidden input); cron runs this every minute.
    "$PY" -c "from quantmodel.fyers import access_token; access_token()" >/dev/null 2>&1 && exit 0
    P=$(aws ssm get-parameter --with-decryption --name /quantmodel/fyers/AUTH_REDIRECT \
        --query '[Parameter.Value,Parameter.LastModifiedDate,Parameter.Version]' --output text 2>/dev/null) || exit 0
    IFS=$'\t' read -r R MOD VER <<< "$P"
    [ -n "${R:-}" ] && [ "$(date -d "$MOD" +%F 2>/dev/null)" = "$(date +%F)" ] || exit 0
    DONE="$HOME/.quantmodel/fyers_auth_version"
    [ "$(cat "$DONE" 2>/dev/null)" = "$VER" ] && exit 0
    fyers_env
    echo "=== $(date '+%F %T %Z') fyers-auto: exchanging login version $VER ===" >> "$LOG"
    "$PY" -m quantmodel fyers-login --code "$R" >> "$LOG" 2>&1 && echo "Fyers connected for today." >> "$LOG"
    echo "$VER" > "$DONE"
    unset R ;;
  *) echo "unknown job $JOB" >&2; exit 2 ;;
esac
