#!/usr/bin/env bash

set -euo pipefail

# macOS-friendly agent registration helper (no docker compose)
# - Uses direct HTTP to the server (SERVER_URL)
# - Uses docker exec to set agent registration token
# - Requires the server API to be reachable from host

# Defaults
REGISTRATION_TOKEN=${REGISTRATION_TOKEN:-registrationtoken}
# URL used to call the management server API
SERVER_URL=${SERVER_URL:-http://localhost:5000}
# Hostname of the server saved with the agent (request field)
SERVER_HOSTNAME=${SERVER_HOSTNAME:-http://server}
IMAGE_NAME=${1:-guard-mode} # expects agent image as "${IMAGE_NAME}-agent"

# Admin credentials for /login
ADMIN_USERNAME=${GM_User__Admin__Username:-${ADMIN_USERNAME:-admin}}
ADMIN_PASSWORD=${GM_User__Admin__Password:-${ADMIN_PASSWORD:-admin}}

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
  # Find running containers by ancestor image (no compose labels required)
  CONTAINER_NAMES=$(docker ps --filter "ancestor=${IMAGE_NAME}-agent" --format '{{.Names}}' || true)
  if [ -z "${CONTAINER_NAMES}" ]; then
    echo "No running agent containers found (image ancestor '${IMAGE_NAME}-agent')."
  else
    echo "Found containers:"; echo "${CONTAINER_NAMES}" | sed 's/^/  - /'
  fi
}

login_to_server() {
  log_step "Logging into server (${SERVER_URL})"
  # Perform login against the server URL, save cookies locally
  curl -sS -f -X POST \
    "${SERVER_URL}/login" \
    -H "accept: */*" \
    -H "api-version: 1.0" \
    -H "Content-Type: application/json" \
    -d "{\"username\":\"${ADMIN_USERNAME}\",\"password\":\"${ADMIN_PASSWORD}\"}" \
    -c cookies.txt >/dev/null
  fail_if_nonzero $? "Logging in to server"
  echo "Logged in as ${ADMIN_USERNAME}"
}

create_api_key() {
  log_step "Creating API key"
  local response
  response=$(curl -sS -f -X POST \
    "${SERVER_URL}/api-keys" \
    -H "accept: application/json" \
    -H "api-version: 1.0" \
    -b cookies.txt)
  fail_if_nonzero $? "Creating API key"

  # Extract "id" value from {"id":"GUID"} using sed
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
  # Capture HTTP status to handle 409 conflicts gracefully
  local status
  status=$(curl -sS -o /dev/null -w "%{http_code}" -X POST \
    "${SERVER_URL}/agents" \
    -H "accept: application/json" \
    -H "api-version: 1.0" \
    -H "Content-Type: application/json" \
    -d "{\"hostname\":\"http://${name}:5000\",\"api_key_id\":\"${API_KEY_ID}\",\"server_hostname\":\"${SERVER_HOSTNAME}\",\"registration_token\":\"${REGISTRATION_TOKEN}\"}" \
    -b cookies.txt | tr -d '\r')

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
    echo "Nothing to do. Start the agent containers first."
    exit 0
  fi

  login_to_server
  create_api_key

  echo "Registering agents..."
  for name in ${CONTAINER_NAMES}; do
    [ -z "${name}" ] && continue
    set_agent_registration_token "${name}"
    register_agent_in_server "${name}"
  done

  echo
  echo "Done. You can list agents with:"
  echo "  curl -s -H 'api-version: 1.0' '${SERVER_URL}/agents'"
}

main "$@"


