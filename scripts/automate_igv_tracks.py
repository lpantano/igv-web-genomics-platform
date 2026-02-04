#!/usr/bin/env python3
"""IGV Track Automation Pipeline

This script automates the process of:
1. Scanning subdirectories for ATAC-seq (bed/bw) and RNA-seq (bed/txt) files
2. Converting DESeq2 txt files to BED format using create_igv_bed.py
3. Creating a CSV table with all tracks from all subfolders
4. Creating a JSON config that loads the CSV as a custom data modal
5. Updating trackRegistry.json to register the project

Usage:
    python scripts/automate_igv_tracks.py <project_name> <data_directory> [--genome hg38]
    
Examples:
    python scripts/automate_igv_tracks.py project2_epigenetics data/project2_epigenetics/ --dry-run
    python scripts/automate_igv_tracks.py project3_abcb5 data/project3_abcb5/ --dry-run
    python scripts/automate_igv_tracks.py project2_epigenetics data/project2_epigenetics/ --genome hg38 --dry-run
"""

import sys
import json
import csv
import io
import subprocess
import argparse
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import re

class IGVTrackAutomation:
    def __init__(self, project_name: str, data_dir: str, genome: str = "hg38", 
                 igv_root: Optional[str] = None, dry_run: bool = False):
        """
        Initialize the automation pipeline.
        
        Args:
            project_name: Name of the project (used for JSON/CSV naming)
            data_dir: Root directory containing subfolders with data files
            genome: Genome assembly (default: hg38)
            igv_root: Root directory of IGV web app (default: current working directory)
            dry_run: If True, show what would be done without making changes
        """
        self.project_name = project_name
        self.data_dir = Path(data_dir)
        self.genome = genome
        self.dry_run = dry_run
        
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
        self.project_csv = self.tracks_dir / f"{project_name}.csv"
        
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
        
        if self.dry_run:
            print("🔍 DRY RUN MODE - No changes will be made")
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
    
    def get_subfolders(self) -> List[Path]:
        """Get immediate subfolders of the data directory."""
        subfolders = [d for d in self.data_dir.iterdir() if d.is_dir() and not d.name.startswith('.')]
        return sorted(subfolders)
    
    def find_rna_files(self) -> Tuple[List[Path], List[Path]]:
        """Find RNA-seq BED files and DE results CSV files."""
        bed_files = []
        de_csv_files = []
        
        # Find existing BED files first
        for pattern in ["**/*.bed", "**/*.genes.bed"]:
            bed_files.extend(self.data_dir.glob(pattern))
        
        # Look for DE results CSV files
        for pattern in ["**/*.csv"]:
            csv_files = list(self.data_dir.glob(pattern))
            # Filter out .DS_Store and other hidden files
            de_csv_files.extend([f for f in csv_files if not f.name.startswith('.')])
        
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


    
    def convert_de_to_bed(self, csv_file: Path) -> Optional[Path]:
        """Convert DE results CSV to BED format using create_igv_bed.py."""
        # Generate output BED file path
        bed_file = csv_file.parent / f"{csv_file.stem}_genes.bed"
        
        # Skip if BED file already exists
        if bed_file.exists():
            print(f"✓ Skipping {csv_file.name} - {bed_file.name} already exists")
            return bed_file
        
        if self.dry_run:
            print(f"[DRY RUN] Would convert {csv_file.name} to {bed_file.name}")
            return bed_file
        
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
            
            subprocess.run(cmd, capture_output=True, text=True, check=True)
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
    

    
    def collect_all_tracks(self) -> List[Dict[str, str]]:
        """Collect all track files from all subfolders into a list of track records."""
        track_records = []
        subfolders = self.get_subfolders()
        
        if not subfolders:
            print(f"\n⚠️  No subfolders found in {self.data_dir}")
            return track_records
        
        print(f"\n📁 Found {len(subfolders)} subfolder(s) to scan:")
        for folder in subfolders:
            print(f"  - {folder.name}")
        
        for subfolder in subfolders:
            print(f"\n{'='*60}")
            print(f"📂 Processing: {subfolder.name}")
            print(f"{'='*60}")
            
            # Temporarily set data_dir to this subfolder
            original_data_dir = self.data_dir
            self.data_dir = subfolder
            
            try:
                folder_name = subfolder.name
                hbc_id = self._infer_hbc_id_from_path(subfolder)
                
                # Find ATAC-seq files
                print("\n📁 Scanning for ATAC-seq files...")
                atac_beds, atac_bws = self.find_atac_files()
                
                # Find RNA-seq files
                print("\n📁 Scanning for RNA-seq files...")
                rna_beds, de_csv_files = self.find_rna_files()
                
                # Convert CSV files to BED
                if de_csv_files:
                    print(f"\n🔄 Converting {len(de_csv_files)} CSV files to BED...")
                    for csv_file in de_csv_files:
                        bed_file = self.convert_de_to_bed(csv_file)
                        if bed_file:
                            rna_beds.append(bed_file)
                
                # Add ATAC-seq BED files to records
                for bed_file in atac_beds:
                    track_records.append(self.create_track_record(bed_file, "bed", folder_name, hbc_id))
                
                # Add ATAC-seq BigWig files to records
                for bw_file in atac_bws:
                    track_records.append(self.create_track_record(bw_file, "wig", folder_name, hbc_id))
                
                # Add RNA-seq BED files to records
                for bed_file in rna_beds:
                    track_records.append(self.create_track_record(bed_file, "annotation", folder_name, hbc_id))
                
            finally:
                # Restore original data_dir
                self.data_dir = original_data_dir
        
        print(f"\n✓ Total tracks collected: {len(track_records)}")
        return track_records
    
    def create_track_record(self, file_path: Path, track_type: str, folder_name: str, hbc_id: str) -> Dict[str, str]:
        """Create a track record dictionary for CSV export."""
        # Convert absolute path to relative path from IGV root
        try:
            rel_path = file_path.relative_to(self.igv_root)
        except ValueError:
            rel_path = file_path
        
        # Generate track name from file
        track_name = file_path.stem
        
        record = {
            "Subfolder": folder_name,
            "HBC_ID": hbc_id,
            "name": track_name,
            "type": track_type,
            "url": str(rel_path)
        }
        
        # Add type-specific properties
        if track_type == "annotation":
            record["displayMode"] = "EXPANDED"
            record["height"] = "120"
            record["description"] = "DE genes (Red=Up, Blue=Down, Orange=Significant, Gray=Not significant)"
        elif track_type == "wig":
            record["height"] = "100"
        
        return record
    
    def write_csv_table(self, track_records: List[Dict[str, str]]) -> None:
        """Write track records to CSV file."""
        if not track_records:
            print("\n⚠️  No tracks to write to CSV")
            return
        
        if self.dry_run:
            print(f"\n[DRY RUN] Would write {len(track_records)} tracks to {self.project_csv.name}")
            print("[DRY RUN] Sample rows:")
            for i, record in enumerate(track_records[:3]):
                print(f"  Row {i+1}: {record['name']} ({record['type']}) from {record['Subfolder']}")
            if len(track_records) > 3:
                print(f"  ... and {len(track_records) - 3} more rows")
            return
        
        # Determine all unique columns
        all_columns = []
        column_set = set()
        for record in track_records:
            for col in record.keys():
                if col not in column_set:
                    all_columns.append(col)
                    column_set.add(col)
        
        # Write CSV without trailing blank line
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=all_columns)
        writer.writeheader()
        writer.writerows(track_records)

        contents = output.getvalue().rstrip('\r\n')
        with open(self.project_csv, 'w', newline='') as f:
            f.write(contents)
        
        print(f"\n✓ Wrote {len(track_records)} tracks to {self.project_csv.name}")
    
    def create_project_json(self) -> None:
        """Create the project JSON config that references the CSV table."""
        csv_rel_path = f"resources/tracks/{self.project_csv.name}"
        
        json_config = {
            "label": f"{self.project_name.replace('_', ' ').title()}",
            "type": "custom-data-modal",
            "description": f"Tracks from {self.project_name} project",
            "columns": [
                "Subfolder",
                "HBC_ID",
                "name"
            ],
            "columnDefs": {
                "name": {
                    "title": "Track Name"
                },
                "Subfolder": {
                    "title": "Source Folder"
                },
                "HBC_ID": {
                    "title": "HBC ID"
                }
            },
            "delimiter": ",",
            "data": csv_rel_path
        }
        
        if self.dry_run:
            print(f"\n[DRY RUN] Would create {self.project_json.name} with config:")
            print(json.dumps(json_config, indent=2))
            return
        
        with open(self.project_json, 'w') as f:
            json.dump(json_config, f, indent=2)
        
        print(f"\n✓ Created {self.project_json.name}")
    
    def update_track_registry(self) -> None:
        """Update trackRegistry.json to include the project JSON."""
        if not self.track_registry.exists():
            raise FileNotFoundError(f"trackRegistry.json not found: {self.track_registry}")
        
        with open(self.track_registry, 'r') as f:
            registry = json.load(f)
        
        if self.genome not in registry:
            registry[self.genome] = []
        
        json_rel_path = f"resources/tracks/{self.project_json.name}"
        
        if json_rel_path not in registry[self.genome]:
            genome_tracks = registry[self.genome]
            insert_index = 0
            for i, track in enumerate(genome_tracks):
                if track == "---":
                    insert_index = i
                    break
                insert_index = i + 1
            
            genome_tracks.insert(insert_index, json_rel_path)
            registry[self.genome] = genome_tracks
            
            print(f"\n✓ Added {json_rel_path} to {self.genome} in trackRegistry.json")
            if self.dry_run:
                print(f"[DRY RUN] Would add to registry at position {insert_index}:")
                print(f"  '{json_rel_path}'")
        else:
            print(f"\n✓ {json_rel_path} already exists in {self.genome} registry")
        
        if not self.dry_run:
            with open(self.track_registry, 'w') as f:
                json.dump(registry, f, indent=2)
    
    def _infer_hbc_id_from_path(self, path: Path) -> str:
        """Infer hbc id from path segments."""
        for part in path.parts:
            m = re.match(r"(hbc\d+)", part, re.IGNORECASE)
            if m:
                return m.group(1)
        return path.name
    
    def convert_rnaseq_txt_to_bed(self, txt_file: Path, hbc_id: str) -> Optional[Path]:
        """Convert DESeq2 tab-delimited txt to BED named hbcXXX_<contrast>.bed."""
        contrast = self._extract_contrast(txt_file)
        if not contrast:
            print(f"✗ Could not parse contrast from {txt_file.name}")
            return None

        bed_name = f"{hbc_id}_{contrast}.bed"
        bed_file = txt_file.parent / bed_name

        if self.dry_run:
            print(f"[DRY RUN] Would convert {txt_file.name} -> {bed_name}")
            return bed_file
        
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
    
    def run_pipeline(self) -> None:
        """Run the complete automation pipeline."""
        print(f"\n🚀 Starting IGV Track Automation Pipeline for {self.project_name}")
        print("=" * 60)
        
        try:
            # Step 1: Collect all tracks from all subfolders
            print("\n📊 Step 1: Collecting tracks from all subfolders...")
            track_records = self.collect_all_tracks()
            
            if not track_records:
                print("\n⚠️  No tracks found to process")
                return
            
            # Step 2: Write CSV table
            print("\n📝 Step 2: Writing CSV table...")
            self.write_csv_table(track_records)
            
            # Step 3: Create project JSON config
            print("\n🔧 Step 3: Creating project JSON config...")
            self.create_project_json()
            
            # Step 4: Update track registry
            print("\n📋 Step 4: Updating track registry...")
            self.update_track_registry()
            
            print(f"\n{'='*60}")
            print("✅ Pipeline completed successfully!")
            print(f"✓ Project: {self.project_name}")
            print(f"✓ Total tracks: {len(track_records)}")
            print(f"✓ CSV file: {self.project_csv.name}")
            print(f"✓ JSON config: {self.project_json.name}")
            
        except Exception as e:
            print(f"\n❌ Pipeline failed: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

def main():
    parser = argparse.ArgumentParser(
        description="Automate IGV track creation with CSV table and custom data modal",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Scan all projects in data/ directory automatically
  python automate_igv_tracks.py
  
  # Process a specific project
  python automate_igv_tracks.py project3_abcb5 data/project3_abcb5/ --dry-run
  python automate_igv_tracks.py project2_epigenetics data/project2_epigenetics/ --genome hg38
  python automate_igv_tracks.py my_project /path/to/data --genome mm10 --igv-root /path/to/igv
        """
    )
    
    parser.add_argument("project_name", nargs='?', help="Name of the project (used for JSON/CSV naming). If omitted, scans all projects in data/")
    parser.add_argument("data_directory", nargs='?', help="Directory containing subfolders with ATAC-seq and RNA-seq data files")
    parser.add_argument("--genome", default="hg38", help="Genome assembly (default: hg38)")
    parser.add_argument("--igv-root", help="Root directory of IGV web app (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without making changes")
    
    args = parser.parse_args()
    
    try:
        # Determine IGV root
        igv_root = Path(args.igv_root) if args.igv_root else Path.cwd()
        
        # If no arguments provided, scan data/ directory for all projects
        if not args.project_name and not args.data_directory:
            data_root = igv_root / "data"
            if not data_root.exists():
                print(f"❌ Data directory not found: {data_root}")
                sys.exit(1)
            
            # Get all immediate subfolders in data/ as projects
            projects = [d for d in data_root.iterdir() if d.is_dir() and not d.name.startswith('.')]
            
            if not projects:
                print(f"❌ No project folders found in {data_root}")
                sys.exit(1)
            
            print(f"🔍 Found {len(projects)} project(s) in {data_root}")
            for project_dir in sorted(projects):
                project_name = project_dir.name
                print(f"\n{'='*80}")
                print(f"🚀 Processing project: {project_name}")
                print(f"{'='*80}")
                
                automation = IGVTrackAutomation(
                    project_name=project_name,
                    data_dir=str(project_dir),
                    genome=args.genome,
                    igv_root=str(igv_root),
                    dry_run=args.dry_run
                )
                automation.run_pipeline()
            
            print(f"\n{'='*80}")
            print(f"✅ All {len(projects)} project(s) processed successfully!")
            print(f"{'='*80}")
            
        else:
            # Process single project with provided arguments
            if not args.project_name or not args.data_directory:
                print("❌ Error: Both project_name and data_directory are required when specifying a project")
                sys.exit(1)
            
            automation = IGVTrackAutomation(
                project_name=args.project_name,
                data_dir=args.data_directory,
                genome=args.genome,
                igv_root=args.igv_root,
                dry_run=args.dry_run
            )
            automation.run_pipeline()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
