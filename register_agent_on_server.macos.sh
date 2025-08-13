#!/usr/bin/env bash

set -euo pipefail

# macOS-friendly agent registration helper
# - No GNU grep -P; uses POSIX sed for JSON parsing
# - Uses docker compose exec inside the server container to avoid host CORS
# - Requires the UI compose up and healthy

# Defaults
REGISTRATION_TOKEN=${REGISTRATION_TOKEN:-registrationtoken}
SERVER_HOSTNAME=${SERVER_HOSTNAME:-http://server}
IMAGE_NAME=${1:-guard-mode} # expects agent image as "${IMAGE_NAME}-agent"

STEP=0

log_step() {
  STEP=$((STEP + 1))
  echo
  echo "STEP ${STEP}: $*"
}

fail_if_nonzero() {
  local rc=$1; shift
  local msg=$*
  if [ "$rc" -ne 0 ]; then
    echo
    echo "  ${msg} failed with code ${rc}."
    echo
    exit 255
  fi
}

warn_if_nonzero() {
  local rc=$1; shift
  local msg=$*
  if [ "$rc" -ne 0 ]; then
    echo "  WARNING: ${msg} failed with code ${rc}. Continuing..."
  fi
}

get_container_names() {
  log_step "Retrieving agent container names"
  # Prefer compose label to find all agent containers in any image/tag
  # Fallback to ancestor image match if label returns nothing
  CONTAINER_NAMES=$(docker ps --filter "label=com.docker.compose.service=agent" --format '{{.Names}}' || true)
  if [ -z "${CONTAINER_NAMES}" ]; then
    CONTAINER_NAMES=$(docker ps --filter "ancestor=${IMAGE_NAME}-agent" --format '{{.Names}}' || true)
  fi
  if [ -z "${CONTAINER_NAMES}" ]; then
    echo "No running agent containers found (service label 'agent' or image ancestor '${IMAGE_NAME}-agent')."
  else
    echo "Found containers:"; echo "${CONTAINER_NAMES}" | sed 's/^/  - /'
  fi
}

login_to_server() {
  log_step "Logging into server"
  # Execute curl inside server container; use server env GM_User__Admin__Password
  docker compose exec -T server bash -lc '
    set -euo pipefail
    PASS="$GM_User__Admin__Password"
    curl -sS -f -X POST \
      http://localhost/login \
      -H "accept: */*" \
      -H "api-version: 1.0" \
      -H "Content-Type: application/json" \
      -d "{\"username\":\"admin\",\"password\":\"${PASS}\"}" \
      -c cookies.txt >/dev/null
  '
  fail_if_nonzero $? "Logging in to server"
  echo "Logged in as admin"
}

create_api_key() {
  log_step "Creating API key"
  local response
  response=$(docker compose exec -T server bash -lc '
    set -euo pipefail
    curl -sS -f -X POST \
      http://localhost/api-keys \
      -H "accept: application/json" \
      -H "api-version: 1.0" \
      -b cookies.txt
  ')
  fail_if_nonzero $? "Creating API key"

  # Extract "id" value from {"id":"GUID"}
  API_KEY_ID=$(printf '%s' "${response}" | sed -n 's/.*"id":"\([^"]*\)".*/\1/p')
  if [ -z "${API_KEY_ID:-}" ]; then
    echo "Failed to parse API key id from response: ${response}"
    exit 1
  fi
  echo "API key created: ${API_KEY_ID}"
}

set_agent_registration_token() {
  local name=$1
  log_step "Setting registration token on agent ${name}"
  docker exec "${name}" ./Catalogic.GuardMode.Agent registration-token set -t "${REGISTRATION_TOKEN}" >/dev/null 2>&1
  warn_if_nonzero $? "Setting registration token for ${name}"
}

register_agent_in_server() {
  local name=$1
  log_step "Registering agent ${name} in server"
  # Pass arguments to bash -lc so we can safely interpolate JSON inside container
  # Capture HTTP status to handle 409 conflicts gracefully
  local status
  status=$(docker compose exec -T server bash -lc '
    set -euo pipefail
    HOST="$1"; KEY="$2"; SHOST="$3"; RTOK="$4"
    curl -sS -o /dev/null -w "%{http_code}" -X POST \
      http://localhost/agents \
      -H "accept: application/json" \
      -H "api-version: 1.0" \
      -H "Content-Type: application/json" \
      -d "{\"hostname\":\"${HOST}\",\"api_key_id\":\"${KEY}\",\"server_hostname\":\"${SHOST}\",\"registration_token\":\"${RTOK}\"}" \
      -b cookies.txt
  ' -- "http://${name}:5000" "${API_KEY_ID}" "${SERVER_HOSTNAME}" "${REGISTRATION_TOKEN}" | tr -d '\r')

  case "${status}" in
    200)
      echo "Registered ${name} (200)"
      ;;
    409)
      echo "Already registered: ${name} (409). Continuing..."
      ;;
    *)
      echo "WARNING: Failed to register ${name}. HTTP ${status}. Continuing..."
      ;;
  esac
}

main() {
  get_container_names
  if [ -z "${CONTAINER_NAMES}" ]; then
    echo "Nothing to do. Start the UI compose first, which brings up agents."
    exit 0
  fi

  login_to_server
  create_api_key

  # Iterate over all found container names (newline/space delimited)
  echo "Registering agents..."
  for name in ${CONTAINER_NAMES}; do
    [ -z "${name}" ] && continue
    set_agent_registration_token "${name}"
    register_agent_in_server "${name}"
  done

  echo
  echo "Done. You can list agents with:"
  echo "  docker compose exec -T server bash -lc 'curl -s -H \"api-version: 1.0\" http://localhost/agents'"
}

main "$@"


