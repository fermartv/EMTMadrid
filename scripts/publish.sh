#!/bin/bash
# Publish manually to TestPyPI or PyPI
# Usage: ./scripts/publish.sh [testpypi|pypi]
# Default: testpypi

set -e

REPO=${1:-testpypi}

case "$REPO" in
    testpypi)
        REPO_URL="https://test.pypi.org/legacy/"
        echo "Publishing to TestPyPI..."
        ;;
    pypi)
        REPO_URL="https://upload.pypi.org/legacy/"
        echo "Publishing to PyPI (production)..."
        ;;
    *)
        echo "Usage: $0 [testpypi|pypi]"
        echo "Example: $0 testpypi"
        exit 1
        ;;
esac

# Build
echo "Building the package..."
hatch build

# Publish
echo "Uploading to $REPO..."
twine upload --repository-url "$REPO_URL" dist/*

echo "✅ Published to $REPO"
