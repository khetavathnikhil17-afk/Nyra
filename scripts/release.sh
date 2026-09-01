#!/usr/bin/env bash
# =============================================================================
# Nyra — Version Bump Script
# =============================================================================
# Usage: ./scripts/release.sh bump [major|minor|patch]
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
PYPROJECT="$ROOT_DIR/pyproject.toml"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}[release]${NC} $*"; }
warn() { echo -e "${YELLOW}[warn]${NC} $*"; }
err() { echo -e "${RED}[error]${NC} $*" >&2; exit 1; }

# Get current version from pyproject.toml
get_current_version() {
    grep -m1 '^version' "$PYPROJECT" | sed 's/.*"\(.*\)".*/\1/'
}

# Bump version
bump_version() {
    local current="$1"
    local bump_type="$2"

    IFS='.' read -r major minor patch <<< "$current"

    case "$bump_type" in
        major)
            echo "$((major + 1)).0.0"
            ;;
        minor)
            echo "${major}.$((minor + 1)).0"
            ;;
        patch)
            echo "${major}.${minor}.$((patch + 1))"
            ;;
        *)
            err "Invalid bump type: $bump_type (use major, minor, or patch)"
            ;;
    esac
}

# Update version in pyproject.toml
update_version() {
    local new_version="$1"
    sed -i "s/^version = \".*\"/version = \"$new_version\"/" "$PYPROJECT"
    log "Updated pyproject.toml to v$new_version"
}

# Generate changelog entry
generate_changelog_entry() {
    local new_version="$1"
    local date
    date=$(date +%Y-%m-%d)

    echo "## [$new_version] - $date" >> "$ROOT_DIR/CHANGELOG.md"
    echo "" >> "$ROOT_DIR/CHANGELOG.md"
    echo "### Changed" >> "$ROOT_DIR/CHANGELOG.md"

    # Get commits since last tag
    local last_tag
    last_tag=$(git describe --tags --abbrev=0 2>/dev/null || echo "")
    if [ -n "$last_tag" ]; then
        git log "$last_tag..HEAD" --pretty=format:"- %s (%h)" --no-merges >> "$ROOT_DIR/CHANGELOG.md"
    else
        git log --pretty=format:"- %s (%h)" --no-merges >> "$ROOT_DIR/CHANGELOG.md"
    fi

    echo "" >> "$ROOT_DIR/CHANGELOG.md"
    echo "" >> "$ROOT_DIR/CHANGELOG.md"
    log "Updated CHANGELOG.md"
}

# Create git tag
create_tag() {
    local new_version="$1"
    local tag="v$new_version"

    git add "$PYPROJECT" "$ROOT_DIR/CHANGELOG.md"
    git commit -m "release: bump version to $tag"
    git tag -a "$tag" -m "Release $tag"

    log "Created tag: $tag"
    log "Push with: git push origin main --tags"
}

# Main
main() {
    local bump_type="${1:-patch}"

    if [ "$bump_type" = "--help" ] || [ "$bump_type" = "-h" ]; then
        echo "Usage: $0 [major|minor|patch]"
        echo ""
        echo "Bumps the project version and creates a release commit."
        exit 0
    fi

    local current
    current=$(get_current_version)
    log "Current version: v$current"

    local new_version
    new_version=$(bump_version "$current" "$bump_type")
    log "New version: v$new_version"

    update_version "$new_version"
    generate_changelog_entry "$new_version"
    create_tag "$new_version"

    log ""
    log "Release v$new_version prepared!"
    log "Next steps:"
    log "  1. Review changes: git log --oneline -5"
    log "  2. Push: git push origin main --tags"
    log "  3. CD pipeline will build and deploy automatically"
}

main "$@"
