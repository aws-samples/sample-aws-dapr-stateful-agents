#!/bin/bash
set -e

echo '=== Installing Dapr CLI ==='

# Check if Dapr CLI is already installed
if command -v dapr &> /dev/null; then
    echo 'Dapr CLI already installed'
    dapr version
    exit 0
fi

# Install Dapr CLI
echo 'Downloading and installing Dapr CLI...'
if command -v brew &> /dev/null; then
    brew install dapr/tap/dapr-cli
elif command -v wget &> /dev/null; then
    wget -q https://raw.githubusercontent.com/dapr/cli/master/install/install.sh -O - | /bin/bash
elif command -v curl &> /dev/null; then
    curl -fsSL https://raw.githubusercontent.com/dapr/cli/master/install/install.sh | /bin/bash
else
    echo '✗ No supported package manager or download tool found (brew, wget, curl)'
    exit 1
fi

# Verify installation
if command -v dapr &> /dev/null; then
    echo '✓ Dapr CLI installed successfully'
    dapr version
else
    echo '✗ Dapr CLI installation failed'
    exit 1
fi
