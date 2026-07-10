#!/bin/bash
# Installs all Python drivers needed for Phase 0 verification.
set -e

echo "Creating virtualenv..."
python3 -m venv venv

echo "Installing packages..."
venv/bin/pip install -r requirements.txt -q

echo ""
echo "Done. Now run:"
echo "  venv/bin/python3 verify_phase0.py"
