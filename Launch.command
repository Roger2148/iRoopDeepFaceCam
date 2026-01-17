#!/bin/bash

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Change to that directory
cd "$SCRIPT_DIR"

# Initialize conda for bash
eval "$(/Users/heng/miniconda3/bin/conda shell.bash hook)"

# Activate the conda environment
conda activate "$SCRIPT_DIR/env"

# Run the application
python run.py --execution-provider coreml

# Keep terminal open if there's an error
if [ $? -ne 0 ]; then
    echo ""
    echo "❌ Application exited with an error"
    echo "Press Enter to close..."
    read
fi

