#!/usr/bin/env bash
set -Eeuo pipefail

INPUT_FILE="${1:-data/sample_daily_demand.csv}"
CAPACITY_FILE="${2:-data/sample_capacity.csv}"
OUTPUT_DIR="${3:-artifacts}"
HORIZON="${4:-14}"
METHOD="${5:-auto}"
HEART_FORECAST_BIN="${HEART_FORECAST_BIN:-heart-forecast}"

if ! command -v "$HEART_FORECAST_BIN" >/dev/null 2>&1; then
  printf 'error: heart-forecast executable not found: %s\\n' "$HEART_FORECAST_BIN" >&2
  exit 127
fi
if [[ ! -f "$INPUT_FILE" ]]; then
  printf 'error: demand input file not found: %s\\n' "$INPUT_FILE" >&2
  exit 2
fi
if [[ -n "$CAPACITY_FILE" && ! -f "$CAPACITY_FILE" ]]; then
  printf 'error: capacity input file not found: %s\\n' "$CAPACITY_FILE" >&2
  exit 2
fi
if ! [[ "$HORIZON" =~ ^[0-9]+$ ]] || (( HORIZON < 1 || HORIZON > 365 )); then
  printf 'error: horizon must be an integer from 1 through 365\\n' >&2
  exit 2
fi
case "$METHOD" in
  auto|naive|moving_average|linear_trend|seasonal_naive) ;;
  *)
    printf 'error: unsupported method: %s\\n' "$METHOD" >&2
    exit 2
    ;;
esac

mkdir -p "$OUTPUT_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
VALIDATION_PATH="$OUTPUT_DIR/validation-$STAMP.json"
FORECAST_PATH="$OUTPUT_DIR/forecast-$STAMP.json"

VALIDATE_ARGS=(validate --input "$INPUT_FILE")
FORECAST_ARGS=(forecast --input "$INPUT_FILE" --horizon "$HORIZON" --method "$METHOD")
if [[ -n "$CAPACITY_FILE" ]]; then
  VALIDATE_ARGS+=(--capacity-file "$CAPACITY_FILE" --strict-capacity)
  FORECAST_ARGS+=(--capacity-file "$CAPACITY_FILE")
fi

"$HEART_FORECAST_BIN" "${VALIDATE_ARGS[@]}" --output "$VALIDATION_PATH"
"$HEART_FORECAST_BIN" "${FORECAST_ARGS[@]}" --output "$FORECAST_PATH"

printf 'validation: %s\\nforecast: %s\\n' "$VALIDATION_PATH" "$FORECAST_PATH"
