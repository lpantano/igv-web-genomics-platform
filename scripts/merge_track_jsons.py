#!/usr/bin/env python3
"""
Merge IGV track JSON files, deduplicating tracks by URL.

This script merges multiple track JSON files into one, removing duplicates
based on the track URL. Useful when you have overlapping track collections
like project-level and RNA-seq-specific JSONs.

Usage:
    python merge_track_jsons.py <output.json> <input1.json> [input2.json ...]
    
Example:
    python merge_track_jsons.py merged.json hbc04967_epigenetics.json hbc04967_epigenetics_rnaseq.json
"""

import json
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Set


def load_json(file_path: Path) -> Dict:
    """Load JSON file."""
    with open(file_path, 'r') as f:
        return json.load(f)


def merge_track_jsons(input_files: List[Path], output_file: Path, 
                     prefer_label: str = None) -> None:
    """
    Merge multiple track JSON files, deduplicating by URL.
    
    Args:
        input_files: List of input JSON file paths
        output_file: Output JSON file path
        prefer_label: If specified, prefer tracks from JSON with this label
    """
    all_tracks = []
    seen_urls: Set[str] = set()
    merged_label = None
    merged_description = None
    
    # Collect all unique tracks
    for json_file in input_files:
        print(f"Reading {json_file.name}...")
        data = load_json(json_file)
        
        # Use first file's label/description, or prefer specified one
        if merged_label is None or (prefer_label and prefer_label in data.get("label", "")):
            merged_label = data.get("label", "Merged Tracks")
            merged_description = data.get("description", "Merged track collection")
        
        # Add tracks, skipping duplicates by URL
        for track in data.get("tracks", []):
            track_url = track.get("url", "")
            if track_url and track_url not in seen_urls:
                seen_urls.add(track_url)
                all_tracks.append(track)
                print(f"  ✓ Added track: {track.get('name', 'unnamed')}")
            elif track_url:
                print(f"  ⊘ Skipped duplicate: {track.get('name', 'unnamed')} (URL already exists)")
    
    # Create merged JSON
    merged_data = {
        "label": merged_label,
        "description": merged_description,
        "tracks": all_tracks
    }
    
    # Write output
    with open(output_file, 'w') as f:
        json.dump(merged_data, f, indent=2)
    
    print(f"\n✓ Merged {len(input_files)} JSON files into {output_file.name}")
    print(f"✓ Total unique tracks: {len(all_tracks)}")


def main():
    parser = argparse.ArgumentParser(
        description="Merge IGV track JSON files, deduplicating by URL",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Merge two files into one
  python merge_track_jsons.py merged.json file1.json file2.json
  
  # Merge and prefer label from RNA-seq file
  python merge_track_jsons.py merged.json project.json rnaseq.json --prefer-label "RNA-seq"
        """
    )
    
    parser.add_argument("output", help="Output JSON file path")
    parser.add_argument("inputs", nargs="+", help="Input JSON file paths to merge")
    parser.add_argument("--prefer-label", help="Prefer label from JSON containing this string")
    
    args = parser.parse_args()
    
    # Validate input files exist
    input_files = [Path(f) for f in args.inputs]
    for f in input_files:
        if not f.exists():
            print(f"✗ Error: Input file not found: {f}")
            sys.exit(1)
    
    output_file = Path(args.output)
    
    # Merge
    try:
        merge_track_jsons(input_files, output_file, args.prefer_label)
    except Exception as e:
        print(f"✗ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

