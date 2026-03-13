#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=== Running Unit Tests ==='
echo ''

cd agent

# Activate virtual environment
if [ -d '.venv' ]; then
    source .venv/bin/activate
else
    echo '✗ Virtual environment not found. Run: python3 -m venv .venv && pip install -r requirements.txt'
    exit 1
fi

# Run pytest with coverage
echo 'Running pytest with coverage...'
pytest tests/ -v \
    --cov=src \
    --cov-report=html \
    --cov-report=term \
    --cov-report=term-missing

# Check coverage threshold
COVERAGE=$(pytest tests/ --cov=src --cov-report=term | grep TOTAL | awk '{print $4}' | sed 's/%//')
echo ''
echo "Coverage: ${COVERAGE}%"

if [ "${COVERAGE%.*}" -lt 80 ]; then
    echo '✗ Coverage below 80% threshold'
    exit 1
fi

echo '✓ All unit tests passed with >80% coverage'
echo ''
echo 'Coverage report: agent/htmlcov/index.html'

deactivate
