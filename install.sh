#!/usr/bin/env bash
# Run from INSIDE the repo you want to protect:  bash /path/to/whack-tools/install.sh
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
HOOKS="$(git rev-parse --git-path hooks)"
mkdir -p "$HOOKS"
printf '#!/usr/bin/env bash\nexec python3 "%s/whack/hook.py" "$@"\n' "$ROOT" > "$HOOKS/prepare-commit-msg"
printf '#!/usr/bin/env bash\nexec python3 "%s/whack/validate.py" "$@"\n' "$ROOT" > "$HOOKS/commit-msg"
chmod +x "$HOOKS/prepare-commit-msg" "$HOOKS/commit-msg"
echo "wHACKiest hooks installed in $HOOKS"
