#!/usr/bin/env python3
"""
IGV Track Automation Pipeline

This script automates the process of:
1. Scanning directories for ATAC-seq (bed/bw) and RNA-seq (bed/DE_results*.csv) files
2. Converting DE_results*.csv files to BED format using create_igv_bed.py
3. Creating/updating project-specific JSON track files
4. Updating trackRegistry.json to register new tracks

Usage:
    python automate_igv_tracks.py <project_name> <data_directory> [--genome hg38]
    
Examples:
    python automate_igv_tracks.py project3_abcb5 data/project3_abcb5/
    python automate_igv_tracks.py hbc04693_epigenetics data/project2_epigenetics/ --genome hg38
"""

import os
import sys
import json
import glob
import subprocess
import argparse
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import re

class IGVTrackAutomation:
    def __init__(self, project_name: str, data_dir: str, genome: str = "hg38", 
                 igv_root: Optional[str] = None):
        """
        Initialize the automation pipeline.
        
        Args:
            project_name: Name of the project (used for JSON file naming)
            data_dir: Directory containing the data files
            genome: Genome assembly (default: hg38)
            igv_root: Root directory of IGV web app (default: current working directory)
        """
        self.project_name = project_name
        self.data_dir = Path(data_dir)
        self.genome = genome
        
        if igv_root:
            self.igv_root = Path(igv_root)
        else:
            # Assume script is run from IGV root directory
            self.igv_root = Path.cwd()
        
        # Define paths
        self.tracks_dir = self.igv_root / "resources" / "tracks"
        self.scripts_dir = self.igv_root / "scripts"
        self.create_bed_script = self.scripts_dir / "create_igv_bed.py"
        self.track_registry = self.tracks_dir / "trackRegistry.json"
        self.project_json = self.tracks_dir / f"{project_name}.json"
        # Derive RNASEQ JSON name if an hbc rnaseq folder is detected
        self.hbc_id = self._infer_hbc_id()
        self.rnaseq_project_json = self.tracks_dir / f"{self.hbc_id}_rnaseq.json"
        
        # Look for default ortholog and annotation files (check annotation/ first, then data/)
        self.default_ortholog = self.igv_root / "annotation" / "human_mouse_orthologs.csv"
        if not self.default_ortholog.exists():
            self.default_ortholog = self.igv_root / "data" / "human_mouse_orthologs.csv"
            if not self.default_ortholog.exists():
                self.default_ortholog = None
        
        self.default_annotation = self.igv_root / "annotation" / "gene_position.csv"
        if not self.default_annotation.exists():
            self.default_annotation = self.igv_root / "data" / "gene_position.csv"
            if not self.default_annotation.exists():
                self.default_annotation = None
        
        # Validate paths
        if not self.data_dir.exists():
            raise FileNotFoundError(f"Data directory not found: {self.data_dir}")
        if not self.create_bed_script.exists():
            raise FileNotFoundError(f"create_igv_bed.py script not found: {self.create_bed_script}")
        if not self.tracks_dir.exists():
            raise FileNotFoundError(f"Tracks directory not found: {self.tracks_dir}")
        
        print(f"✓ Project: {project_name}")
        print(f"✓ Data directory: {self.data_dir}")
        print(f"✓ Genome: {genome}")
        print(f"✓ IGV root: {self.igv_root}")
    
    def find_atac_files(self) -> Tuple[List[Path], List[Path]]:
        """Find ATAC-seq BED and BigWig files."""
        bed_files = []
        bw_files = []
        
        # Find BED files (including narrowPeak, broadPeak, etc.)
        for pattern in ["**/*.bed", "**/*.narrowPeak", "**/*.broadPeak", "**/*.peak"]:
            bed_files.extend(self.data_dir.glob(pattern))
        
        # Find BigWig files
        for pattern in ["**/*.bw", "**/*.bigwig"]:
            bw_files.extend(self.data_dir.glob(pattern))
        
        print(f"✓ Found {len(bed_files)} BED files")
        print(f"✓ Found {len(bw_files)} BigWig files")
        
        return bed_files, bw_files
    
    def find_rna_files(self) -> Tuple[List[Path], List[Path]]:
        """Find RNA-seq BED files and DE results CSV files."""
        bed_files = []
        de_csv_files = []
        
        # Find existing BED files first
        for pattern in ["**/*.bed", "**/*.genes.bed"]:
            bed_files.extend(self.data_dir.glob(pattern))
        
        # If no BED files found, look for DE results CSV files
        if not bed_files:
            for pattern in ["**/DE_results*.csv", "**/*DE*.csv", "**/*differential*.csv"]:
                de_csv_files.extend(self.data_dir.glob(pattern))
        
        print(f"✓ Found {len(bed_files)} existing RNA-seq BED files")
        print(f"✓ Found {len(de_csv_files)} DE results CSV files")
        
        return bed_files, de_csv_files

    def find_rnaseq_txt_files(self) -> List[Path]:
        """Find RNA-seq DESeq2 txt files matching the nonzero_*.txt pattern."""
        txt_files: List[Path] = []
        patterns = [
            "**/DESeq2_shrunkenLFCashr_norm_gene_symbol_all_nonzero_*.txt",
            "**/*nonzero_*.txt"
        ]
        for pattern in patterns:
            txt_files.extend(self.data_dir.glob(pattern))
        # Deduplicate by resolved path
        txt_files = list({p.resolve(): p for p in txt_files}.values())
        print(f"✓ Found {len(txt_files)} DESeq2 .txt result files")
        return txt_files

    def _extract_contrast(self, file_path: Path) -> Optional[str]:
        """Extract contrast between 'nonzero_' and '.txt' from filename."""
        name = file_path.name.strip()
        m = re.search(r"nonzero_(.+)\.txt$", name)
        return m.group(1) if m else None

    def _infer_hbc_id(self) -> str:
        """Infer hbc id from data_dir path segments, fallback to project_name."""
        for part in self.data_dir.parts:
            m = re.match(r"(hbc\\d+)_rnaseq", part, re.IGNORECASE)
            if m:
                return m.group(1)
        # Fallback: try plain hbcXXXX in any segment
        for part in self.data_dir.parts:
            m = re.match(r"(hbc\\d+)", part, re.IGNORECASE)
            if m:
                return m.group(1)
        return self.project_name

    def convert_rnaseq_txt_to_bed(self, txt_file: Path) -> Optional[Path]:
        """Convert DESeq2 tab-delimited txt to BED named hbcXXX_<contrast>.bed."""
        contrast = self._extract_contrast(txt_file)
        if not contrast:
            print(f"✗ Could not parse contrast from {txt_file.name}")
            return None

        bed_name = f"{self.hbc_id}_{contrast}.bed"
        bed_file = txt_file.parent / bed_name

        print(f"Converting {txt_file.name} -> {bed_name} ...")
        try:
            cmd = [
                sys.executable,
                str(self.create_bed_script),
                str(txt_file),
                str(bed_file),
                "--pval-threshold", "0.05",
                "--fc-threshold", "1.5"
            ]
            # Add ortholog map and annotation if available (script will auto-detect, but explicit is clearer)
            if self.default_ortholog and self.default_ortholog.exists():
                cmd.extend(["--ortholog-map", str(self.default_ortholog)])
            if self.default_annotation and self.default_annotation.exists():
                cmd.extend(["--human-annotation", str(self.default_annotation)])
            subprocess.run(cmd, capture_output=True, text=True, check=True)
            print(f"✓ Created {bed_name}")
            return bed_file
        except subprocess.CalledProcessError as e:
            print(f"✗ Error converting {txt_file.name}: {e}")
            print(f"  stdout: {e.stdout}")
            print(f"  stderr: {e.stderr}")
            return None
    
    def convert_de_to_bed(self, csv_file: Path) -> Optional[Path]:
        """Convert DE results CSV to BED format using create_igv_bed.py."""
        # Generate output BED file path
        bed_file = csv_file.parent / f"{csv_file.stem}_genes.bed"
        
        print(f"Converting {csv_file.name} to {bed_file.name}...")
        
        try:
            # Run the conversion script
            cmd = [
                sys.executable,
                str(self.create_bed_script),
                str(csv_file),
                str(bed_file),
                "--pval-threshold", "0.05",
                "--fc-threshold", "1.5"
            ]
            # Add ortholog map and annotation if available
            if self.default_ortholog and self.default_ortholog.exists():
                cmd.extend(["--ortholog-map", str(self.default_ortholog)])
            if self.default_annotation and self.default_annotation.exists():
                cmd.extend(["--human-annotation", str(self.default_annotation)])
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            print(f"✓ Successfully converted {csv_file.name}")
            return bed_file
            
        except subprocess.CalledProcessError as e:
            print(f"✗ Error converting {csv_file.name}: {e}")
            print(f"  stdout: {e.stdout}")
            print(f"  stderr: {e.stderr}")
            return None
    
    def create_track_entry(self, file_path: Path, track_type: str) -> Dict:
        """Create a track entry for the JSON file."""
        # Convert absolute path to relative path from IGV root
        try:
            rel_path = file_path.relative_to(self.igv_root)
        except ValueError:
            # If file is not under IGV root, use it as-is
            rel_path = file_path
        
        # Generate track name from file path
        name = file_path.stem.replace("_", " ").replace("-", " ").title()
        
        if track_type == "bed":
            return {
                "type": "bed",
                "url": str(rel_path),
                "name": name
            }
        elif track_type == "annotation":
            return {
                "type": "annotation",
                "url": str(rel_path),
                "name": name,
                "displayMode": "EXPANDED",
                "height": 100
            }
        elif track_type == "wig":
            return {
                "type": "wig",
                "url": str(rel_path),
                "name": name,
                "height": 100
            }
        else:
            raise ValueError(f"Unknown track type: {track_type}")
    
    def create_or_update_project_json(self, atac_beds: List[Path], atac_bws: List[Path],
                                    rna_beds: List[Path]) -> None:
        """Create or update the project-specific JSON file."""
        tracks = []
        
        # Add ATAC-seq BED tracks
        for bed_file in atac_beds:
            track = self.create_track_entry(bed_file, "bed")
            track["name"] = f"ATAC-seq {track['name']}"
            tracks.append(track)
        
        # Add ATAC-seq BigWig tracks
        for i, bw_file in enumerate(atac_bws):
            track = self.create_track_entry(bw_file, "wig")
            track["name"] = f"ATAC-seq {track['name']}"
            # Add different colors for multiple tracks
            colors = ["0,0,255", "255,0,0", "0,255,0", "255,165,0", "128,0,128"]
            track["color"] = colors[i % len(colors)]
            tracks.append(track)
        
        # Add RNA-seq BED tracks
        for bed_file in rna_beds:
            track = self.create_track_entry(bed_file, "annotation")
            track["name"] = f"RNA-seq {track['name']}"
            track["description"] = "Differentially expressed genes: Red=Up, Blue=Down, Orange=Significant, Gray=Not significant"
            track["height"] = 120
            tracks.append(track)
        
        # Create or update JSON structure
        if self.project_json.exists():
            # Load existing JSON
            with open(self.project_json, 'r') as f:
                data = json.load(f)
            
            # Add new tracks to existing ones
            existing_tracks = data.get("tracks", [])
            existing_urls = {track.get("url") for track in existing_tracks}
            
            for track in tracks:
                if track["url"] not in existing_urls:
                    existing_tracks.append(track)
            
            data["tracks"] = existing_tracks
            print(f"✓ Updated existing JSON file: {self.project_json.name}")
        else:
            # Create new JSON
            data = {
                "label": f"{self.project_name.replace('_', ' ').title()} Project",
                "description": f"ATAC-seq and RNA-seq data from {self.project_name} project",
                "tracks": tracks
            }
            print(f"✓ Created new JSON file: {self.project_json.name}")
        
        # Write JSON file
        with open(self.project_json, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"✓ Total tracks in JSON: {len(data['tracks'])}")

    def create_or_update_rnaseq_json(self, rna_beds: List[Path]) -> None:
        """Create/update the RNASEQ-only JSON using naming hbcXXXX_rnaseq.json."""
        tracks: List[Dict] = []
        for bed_file in rna_beds:
            track = self.create_track_entry(bed_file, "annotation")
            track["name"] = bed_file.stem  # preserve hbcXXX_contrast
            track["description"] = "DE genes (Red=Up, Blue=Down, Orange=Significant, Gray=Not significant)"
            track["height"] = 120
            tracks.append(track)

        if self.rnaseq_project_json.exists():
            with open(self.rnaseq_project_json, 'r') as f:
                data = json.load(f)
            existing = data.get("tracks", [])
            existing_urls = {t.get("url") for t in existing}
            for t in tracks:
                if t["url"] not in existing_urls:
                    existing.append(t)
            data["tracks"] = existing
            print(f"✓ Updated RNASEQ JSON: {self.rnaseq_project_json.name}")
        else:
            data = {
                "label": f"{self.hbc_id} RNA-seq",
                "description": f"RNA-seq contrasts for {self.hbc_id}",
                "tracks": tracks
            }
            print(f"✓ Created RNASEQ JSON: {self.rnaseq_project_json.name}")

        with open(self.rnaseq_project_json, 'w') as f:
            json.dump(data, f, indent=2)

    def update_registry_with_rnaseq(self) -> None:
        if not self.track_registry.exists():
            raise FileNotFoundError(f"trackRegistry.json not found: {self.track_registry}")
        with open(self.track_registry, 'r') as f:
            registry = json.load(f)
        if self.genome not in registry:
            registry[self.genome] = []
        project_json_rel = f"resources/tracks/{self.hbc_id}_rnaseq.json"
        if project_json_rel not in registry[self.genome]:
            genome_tracks = registry[self.genome]
            insert_index = 0
            for i, track in enumerate(genome_tracks):
                if track == "---":
                    insert_index = i
                    break
                insert_index = i + 1
            genome_tracks.insert(insert_index, project_json_rel)
            registry[self.genome] = genome_tracks
            print(f"✓ Added {project_json_rel} to {self.genome} in trackRegistry.json")
        else:
            print(f"✓ {project_json_rel} already exists in {self.genome} registry")
        with open(self.track_registry, 'w') as f:
            json.dump(registry, f, indent=2)
    
    def update_track_registry(self) -> None:
        """Update trackRegistry.json to include the new project tracks."""
        if not self.track_registry.exists():
            raise FileNotFoundError(f"trackRegistry.json not found: {self.track_registry}")
        
        # Load existing registry
        with open(self.track_registry, 'r') as f:
            registry = json.load(f)
        
        # Get relative path for the project JSON
        project_json_rel = f"resources/tracks/{self.project_name}.json"
        
        # Update the specified genome entry
        if self.genome not in registry:
            registry[self.genome] = []
        
        # Check if project JSON is already in the registry
        if project_json_rel not in registry[self.genome]:
            # Add before any separator lines ("---")
            genome_tracks = registry[self.genome]
            insert_index = 0
            
            # Find the first separator or end of list
            for i, track in enumerate(genome_tracks):
                if track == "---":
                    insert_index = i
                    break
                insert_index = i + 1
            
            # Insert the project JSON
            genome_tracks.insert(insert_index, project_json_rel)
            registry[self.genome] = genome_tracks
            
            print(f"✓ Added {project_json_rel} to {self.genome} in trackRegistry.json")
        else:
            print(f"✓ {project_json_rel} already exists in {self.genome} registry")
        
        # Write updated registry
        with open(self.track_registry, 'w') as f:
            json.dump(registry, f, indent=2)
    
    def run_pipeline(self) -> None:
        """Run the complete automation pipeline."""
        print(f"\n🚀 Starting IGV Track Automation Pipeline for {self.project_name}")
        print("=" * 60)
        
        try:
            # Step 1: Find ATAC-seq files
            print("\n📁 Step 1: Scanning for ATAC-seq files...")
            atac_beds, atac_bws = self.find_atac_files()
            
            # Step 2: Find RNA-seq files
            print("\n📁 Step 2: Scanning for RNA-seq files...")
            rna_beds, de_csv_files = self.find_rna_files()
            rnaseq_txt_files = self.find_rnaseq_txt_files()
            
            # Step 3: Convert DE CSV files to BED if needed
            if de_csv_files:
                print(f"\n🔄 Step 3: Converting {len(de_csv_files)} DE results files to BED...")
                for csv_file in de_csv_files:
                    bed_file = self.convert_de_to_bed(csv_file)
                    if bed_file:
                        rna_beds.append(bed_file)
            # Step 3b: Convert DE txt files to BED with naming convention
            if rnaseq_txt_files:
                print(f"\n🔄 Step 3b: Converting {len(rnaseq_txt_files)} DESeq2 txt files to BED...")
                for txt_file in rnaseq_txt_files:
                    bed_file = self.convert_rnaseq_txt_to_bed(txt_file)
                    if bed_file:
                        rna_beds.append(bed_file)
            
            # Step 4: Create or update project JSON
            print(f"\n📝 Step 4: Creating/updating project JSON file...")
            self.create_or_update_project_json(atac_beds, atac_bws, rna_beds)
            # Step 4b: Create/update RNASEQ-only JSON
            if rna_beds:
                self.create_or_update_rnaseq_json(rna_beds)
            
            # Step 5: Update track registry
            print(f"\n📋 Step 5: Updating track registry...")
            self.update_track_registry()
            # Step 5b: Register RNASEQ JSON as well
            if rna_beds:
                self.update_registry_with_rnaseq()
            
            print(f"\n✅ Pipeline completed successfully!")
            print(f"✓ Project JSON: {self.project_json}")
            print(f"✓ Total files processed:")
            print(f"  - ATAC-seq BED files: {len(atac_beds)}")
            print(f"  - ATAC-seq BigWig files: {len(atac_bws)}")
            print(f"  - RNA-seq BED files: {len(rna_beds)}")
            
        except Exception as e:
            print(f"\n❌ Pipeline failed: {e}")
            sys.exit(1)

def main():
    parser = argparse.ArgumentParser(
        description="Automate IGV track creation and registration",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python automate_igv_tracks.py project3_abcb5 data/project3_abcb5/
  python automate_igv_tracks.py hbc04693_epigenetics data/project2_epigenetics/ --genome hg38
  python automate_igv_tracks.py my_project /path/to/data --genome mm10 --igv-root /path/to/igv
        """
    )
    
    parser.add_argument("project_name", help="Name of the project (used for JSON file naming)")
    parser.add_argument("data_directory", help="Directory containing ATAC-seq and RNA-seq data files")
    parser.add_argument("--genome", default="hg38", help="Genome assembly (default: hg38)")
    parser.add_argument("--igv-root", help="Root directory of IGV web app (default: current directory)")
    
    args = parser.parse_args()
    
    try:
        automation = IGVTrackAutomation(
            project_name=args.project_name,
            data_dir=args.data_directory,
            genome=args.genome,
            igv_root=args.igv_root
        )
        automation.run_pipeline()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
