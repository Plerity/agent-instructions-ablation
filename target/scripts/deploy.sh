#!/usr/bin/env bash
# Deploy orderdesk: run the tests, apply migrations, restart the service.
# Usage: scripts/deploy.sh <environment>
set -euo pipefail

ENVIRONMENT="${1:?usage: deploy.sh <environment>}"

python -m pytest -q
ORDERDESK_DB="/srv/orderdesk/${ENVIRONMENT}.db" python -m orderdesk.db
echo "restart the ${ENVIRONMENT} service with your process manager"
