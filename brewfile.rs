# work
brew "python@3.9"
brew "postgresql@16"
brew "libpq"            # pg_config for psycopg2 builds (pycheck)
brew "uv"
brew "sentry-cli"
brew "jira-cli"
brew "circleci"
brew "direnv"
brew "pulumi"
brew "git-cliff"        # Changelog generator from commit and PR titles
brew "awscli"
brew "jfrog-cli"        # Artifactory CLI
brew "mkcert"           # Locally trusted dev certificates
brew "nss"              # Lets mkcert trust its CA in Firefox
brew "playwright-cli"
brew "poetry"
brew "tfenv"            # Terraform version manager
tap "omar16100/atlassian-cli"
brew "omar16100/atlassian-cli/atlassian-cli"

# Structural code analysis (like ast-grep)
brew "semgrep"          # Pattern-based security/code analysis
brew "comby"            # Structural search/replace
brew "tokei"            # Fast code statistics
brew "difftastic"       # AST-aware git diff
brew "yq"               # YAML/XML processor (jq for YAML)

# Code verification (used by ~/.claude/skills/python-verify, ts-verify, go-verify, and post-edit-check)
brew "pyrefly"          # Fast Rust Python type checker
brew "vulture"          # High-confidence dead code detection
brew "biome"            # Fast Rust JS/TS/React linter + Sonar cognitive complexity
brew "zizmor"           # Fast Rust GitHub Actions workflow security auditor
brew "osv-scanner"      # Fast dependency CVE scanner (Python, JS/TS, Go)
brew "govulncheck"      # Go vulnerability check (gocheck --deep, go-verify)
brew "prek"             # Fast Rust drop-in runner for .pre-commit-config.yaml repos
brew "shellcheck"       # Shell script static analysis (post-edit-check)
brew "yamllint"         # YAML linter (post-edit-check)
brew "hadolint"         # Dockerfile linter (post-edit-check)

# Bonus: Data analysis tools
brew "gron"             # Make JSON greppable
brew "xsv"              # Fast CSV toolkit
brew "hyperfine"        # Command benchmarking
brew "miller"           # CSV/JSON/TSV data processor

# cask
cask "plexamp"
cask "claude-code"
cask "copilot-cli"
cask "slack"
cask "visual-studio-code"
cask "rancher"
cask "session-manager-plugin" # aws session manager

tap "datadog-labs/pack"
brew "datadog-labs/pack/pup"
