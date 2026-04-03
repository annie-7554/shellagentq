#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TAI_DIR="$HOME/.tai"
BIN_DIR="$HOME/.local/bin"

echo "Installing TerminalAI (tai)..."

# Find Python 3.11+
PYTHON=""
for candidate in python3.11 python3.12 python3 python; do
    if command -v "$candidate" &>/dev/null; then
        version=$("$candidate" -c 'import sys; print(sys.version_info >= (3,11))' 2>/dev/null)
        if [[ "$version" == "True" ]]; then
            PYTHON="$candidate"
            break
        fi
    fi
done

if [[ -z "$PYTHON" ]]; then
    echo "Error: Python 3.11+ is required but not found."
    echo "Install it with: brew install python@3.11"
    exit 1
fi

echo "Using Python: $($PYTHON --version)"

# Create venv
echo "Creating virtual environment at $TAI_DIR/venv..."
"$PYTHON" -m venv "$TAI_DIR/venv"

# Upgrade pip silently
"$TAI_DIR/venv/bin/pip" install --quiet --upgrade pip

# Install the package
echo "Installing terminal-ai package..."
"$TAI_DIR/venv/bin/pip" install --quiet -e "$SCRIPT_DIR"

# Create wrapper script
mkdir -p "$BIN_DIR"
cat > "$BIN_DIR/tai" << 'EOF'
#!/usr/bin/env bash
exec "$HOME/.tai/venv/bin/tai" "$@"
EOF
chmod +x "$BIN_DIR/tai"

echo ""
echo "✓ TerminalAI installed successfully!"
echo ""

# Check if ~/.local/bin is in PATH
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    echo "Add this to your shell config (~/.zshrc or ~/.bashrc):"
    echo '  export PATH="$HOME/.local/bin:$PATH"'
    echo ""
fi

echo "Install shell integration (adds error detection hooks)?"
read -r -p "  [y/N] " response
if [[ "$response" =~ ^[Yy]$ ]]; then
    "$TAI_DIR/venv/bin/tai" install-shell
fi

echo ""
echo "Get started:"
echo "  export ANTHROPIC_API_KEY='sk-ant-your-key-here'"
echo "  saq --help"
echo "  echo 'some error' | saq explain"
