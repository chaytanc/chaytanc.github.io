#!/usr/bin/env bash
# Builds the portal into the site's homepage (../../index.html): bundles three.js
# and portal_src.js with esbuild and inlines the bundle into portal_shell.html
# (fonts are already embedded there), so the page is one self-contained file.
set -euo pipefail
cd "$(dirname "$0")"
[ -d node_modules ] || npm ci --silent
npx esbuild portal_src.js --bundle --minify --format=iife --outfile=/tmp/portal_bundle.js --log-level=warning
python3 - <<'PY'
shell = open("portal_shell.html").read()
bundle = open("/tmp/portal_bundle.js").read().replace("</script", "<\\/script")
open("../../index.html", "w").write(shell.replace("<!--BUNDLE-->", "<script>" + bundle + "</script>"))
PY
echo "wrote index.html"
