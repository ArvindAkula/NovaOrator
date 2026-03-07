#!/bin/bash
# Pre-commit hook: scan staged files for potential secrets
# Install: cp scripts/check-secrets.sh .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit

RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

PATTERNS=(
  'AKIA[0-9A-Z]{16}'                    # AWS Access Key ID
  '[0-9a-zA-Z/+]{40}'                   # AWS Secret Key (40 char base64)
  'aws_secret_access_key\s*='           # AWS secret in config
  'aws_access_key_id\s*='               # AWS key in config
  'password\s*=\s*["\x27][^"\x27]+'     # Hardcoded passwords
  'secret\s*=\s*["\x27][^"\x27]+'       # Hardcoded secrets
  'api[_-]?key\s*=\s*["\x27][^"\x27]+'  # API keys
  'BEGIN (RSA |DSA |EC )?PRIVATE KEY'    # Private keys
)

# Files that legitimately contain long base64/hash strings (not secrets)
SAFE_FILES_REGEX='(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|\.yaml|\.yml)$'

FOUND=0

for pattern in "${PATTERNS[@]}"; do
  MATCHES=$(git diff --cached --diff-filter=ACM -G "$pattern" --name-only 2>/dev/null)
  if [ -n "$MATCHES" ]; then
    # For the broad base64 pattern, filter out known safe files
    if [ "$pattern" = '[0-9a-zA-Z/+]{40}' ]; then
      MATCHES=$(echo "$MATCHES" | grep -vE "$SAFE_FILES_REGEX")
    fi
    if [ -n "$MATCHES" ]; then
      if [ $FOUND -eq 0 ]; then
        echo -e "${RED}🚨 Potential secrets detected in staged files:${NC}"
        FOUND=1
      fi
      echo -e "${YELLOW}  Pattern: ${pattern}${NC}"
      echo "$MATCHES" | while read -r file; do
        echo -e "    → $file"
      done
    fi
  fi
done

if [ $FOUND -eq 1 ]; then
  echo ""
  echo -e "${RED}Commit blocked. Please remove secrets before committing.${NC}"
  echo -e "Use ${YELLOW}git diff --cached${NC} to review staged changes."
  echo -e "To bypass (use with caution): ${YELLOW}git commit --no-verify${NC}"
  exit 1
fi

exit 0
