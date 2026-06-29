#!/bin/bash
# HappyCapy iMessage — Setup Script
# Installs Python dependencies and creates required directories

set -e

echo "=== HappyCapy iMessage Setup ==="

# Create data directories
mkdir -p ~/.happycapy-imessage/history
echo "Created ~/.happycapy-imessage/history"

# Install Python dependencies
echo "Installing aiohttp and httpx..."
pip install aiohttp httpx --quiet

# Verify installations
python3 -c "import aiohttp; print(f'aiohttp {aiohttp.__version__} installed OK')"
python3 -c "import httpx; print(f'httpx {httpx.__version__} installed OK')"

echo ""
echo "Setup complete. Run the skill again to configure your iMessage bot."
