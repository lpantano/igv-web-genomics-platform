#!/bin/bash
# IGV Track Automation Wrapper Script
# 
# This script provides an easy way to add new projects to IGV tracks
# 
# Usage:
#   ./add_project_tracks.sh <project_name> <data_directory> [genome]
# 
# Examples:
#   ./add_project_tracks.sh project3_abcb5 data/project3_abcb5/
#   ./add_project_tracks.sh hbc04693_epigenetics data/project2_epigenetics/ hg38
#   ./add_project_tracks.sh my_project /path/to/data mm10

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Default genome
DEFAULT_GENOME="hg38"

# Check arguments
if [ $# -lt 2 ]; then
    echo "Usage: $0 <project_name> <data_directory> [genome]"
    echo ""
    echo "Arguments:"
    echo "  project_name    Name of the project (used for JSON file naming)"
    echo "  data_directory  Directory containing ATAC-seq and RNA-seq data files"
    echo "  genome          Genome assembly (default: $DEFAULT_GENOME)"
    echo ""
    echo "Examples:"
    echo "  $0 project3_abcb5 data/project3_abcb5/"
    echo "  $0 hbc04693_epigenetics data/project2_epigenetics/ hg38"
    echo "  $0 my_project /path/to/data mm10"
    exit 1
fi

PROJECT_NAME="$1"
DATA_DIR="$2"
GENOME="${3:-$DEFAULT_GENOME}"

echo "🚀 IGV Track Automation Pipeline"
echo "================================="
echo "Project: $PROJECT_NAME"
echo "Data Directory: $DATA_DIR"
echo "Genome: $GENOME"
echo ""

# Check if data directory exists
if [ ! -d "$DATA_DIR" ]; then
    echo "❌ Error: Data directory '$DATA_DIR' does not exist"
    exit 1
fi

# Check if Python script exists
PYTHON_SCRIPT="$SCRIPT_DIR/scripts/automate_igv_tracks.py"
if [ ! -f "$PYTHON_SCRIPT" ]; then
    echo "❌ Error: Python automation script not found at $PYTHON_SCRIPT"
    exit 1
fi

# Run the Python automation script
echo "Running automation pipeline..."
python3 "$PYTHON_SCRIPT" "$PROJECT_NAME" "$DATA_DIR" --genome "$GENOME"

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ Success! Your project tracks have been added to IGV."
    echo "📁 Project JSON: resources/tracks/${PROJECT_NAME}.json"
    echo "📋 Registry updated: resources/tracks/trackRegistry.json"
    echo ""
    echo "You can now load your tracks in IGV by selecting genome '$GENOME'."
else
    echo ""
    echo "❌ Automation pipeline failed. Please check the error messages above."
    exit 1
fi
