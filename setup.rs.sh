#!/usr/bin/env bash
set -euo pipefail

# Marks this machine as RevSpring: Brewfile loads brewfile.rs and bash/env sources bash/rs.sh
touch ~/.rs_hints

# RevSpring-specific non-Homebrew CLI tools (used by python-verify and ts-verify)
if ! command -v uv >/dev/null 2>&1; then
    echo "uv not found; run 'brew bundle --file=${HOME}/bin/nix_conf/Brewfile' first." >&2
    exit 1
fi

UV_TOOLS=(
    complexipy   # SonarSource cognitive complexity with --diff gating
    deptry       # Unused/missing/transitive Python dependency checks
    squawk-cli   # Postgres SQL migration safety linter
    jscpd        # Rust-powered diff-scoped copy/paste duplication detector
    diff-cover   # Changed-line coverage for pycheck --test --diff-cover
)

installed="$(uv tool list 2>/dev/null || true)"
for tool in "${UV_TOOLS[@]}"; do
    if printf '%s\n' "$installed" | grep -qE "^${tool} "; then
        echo "Already installed: ${tool}"
    else
        echo "Installing ${tool} via uv tool..."
        uv tool install "$tool"
    fi
done

# JS/TS dead-code and unused-dependency analysis (used by ts-verify)
if command -v npm >/dev/null 2>&1; then
    if command -v knip >/dev/null 2>&1; then
        echo "Already installed: knip"
    else
        echo "Installing knip via npm -g..."
        npm install -g knip
    fi
else
    echo "Warning: npm not found; skipping knip install." >&2
fi

# TypeScript 5 tsserver for the local typescript-lsp plugin (brew only ships TypeScript 7, which has no tsserver)
ts_fallback="${HOME}/.local/share/tsserver-fallback"
if [ -f "${ts_fallback}/node_modules/typescript/lib/tsserver.js" ]; then
    echo "Already installed: tsserver fallback"
elif command -v npm >/dev/null 2>&1; then
    echo "Installing TypeScript 5 tsserver fallback..."
    npm install --prefix "$ts_fallback" typescript@5
else
    echo "Warning: npm not found; skipping tsserver fallback install." >&2
fi
