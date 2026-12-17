#!/usr/bin/env bash
set -euo pipefail

if (($# != 3)); then
  printf 'Usage: %s LOCAL_MP4 OUTPUT_NAME REMOTE_RELATIVE_PATH\n' "$0" >&2
  exit 2
fi

local_file="$1"
output_name="$2"
relative_path="$3"

if [[ ! -f "$local_file" ]]; then
  printf 'Media file not found: %s\n' "$local_file" >&2
  exit 1
fi
case "$output_name" in
  main_url|second_url|product_url|instagram_url|instagram_first_url|instagram_second_url) ;;
  *)
    printf 'Unsupported output name: %s\n' "$output_name" >&2
    exit 2
    ;;
esac
case "$relative_path" in
  ""|/*|*..*|*[[:space:]]*|*\\*)
    printf 'Remote relative path is invalid.\n' >&2
    exit 2
    ;;
esac

: "${RCLONE_CONFIG_DATA:?RCLONE_CONFIG_DATA secret is required for public media upload}"
: "${RCLONE_REMOTE_PATH:?Set the RCLONE_REMOTE_PATH Actions variable}"
: "${RCLONE_PUBLIC_BASE_URL:?Set RCLONE_PUBLIC_BASE_URL to the matching public HTTPS URL}"
: "${GITHUB_OUTPUT:?This script must run in a GitHub Actions step}"

case "$RCLONE_PUBLIC_BASE_URL" in
  https://*) ;;
  *)
    printf 'RCLONE_PUBLIC_BASE_URL must use HTTPS.\n' >&2
    exit 1
    ;;
esac
if [[ "$RCLONE_PUBLIC_BASE_URL" == *$'\n'* || "$RCLONE_PUBLIC_BASE_URL" == *$'\r'* ]]; then
  printf 'RCLONE_PUBLIC_BASE_URL contains an invalid newline.\n' >&2
  exit 1
fi
if [[ "$RCLONE_REMOTE_PATH" != *:* || "$RCLONE_REMOTE_PATH" == *$'\n'* || "$RCLONE_REMOTE_PATH" == *$'\r'* ]]; then
  printf 'RCLONE_REMOTE_PATH must be an rclone remote path such as remote:bucket/folder.\n' >&2
  exit 1
fi

umask 077
config_file="$(mktemp)"
trap 'rm -f "$config_file"' EXIT
printf '%s' "$RCLONE_CONFIG_DATA" >"$config_file"
unset RCLONE_CONFIG_DATA

remote_file="${RCLONE_REMOTE_PATH%/}/$relative_path"
rclone copyto --quiet --config "$config_file" "$local_file" "$remote_file"

public_url="${RCLONE_PUBLIC_BASE_URL%/}/$relative_path"
printf '%s=%s\n' "$output_name" "$public_url" >>"$GITHUB_OUTPUT"
printf 'Uploaded %s to configured public storage.\n' "$local_file"
