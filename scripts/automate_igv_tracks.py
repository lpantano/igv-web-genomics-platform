#!/usr/bin/env python3
"""IGV Track Automation Pipeline

This script automates the process of:
1. Scanning S3 bucket or local subdirectories for ATAC-seq (bed/bw) and RNA-seq (bed/txt) files
2. Converting DESeq2 txt/csv files to BED format using create_igv_bed.py
3. Creating a CSV table with all tracks from all subfolders
4. Creating a JSON config that loads the CSV as a custom data modal
5. Updating trackRegistry.json to register the project

Usage:
    python scripts/automate_igv_tracks.py <project_name> <data_directory> [--genome hg38]
    python scripts/automate_igv_tracks.py <project_name> --s3-bucket <bucket_name> --s3-prefix <prefix> [--genome hg38]
    
Examples:
    # Local mode
    python scripts/automate_igv_tracks.py project1_example data/project1_example/ --dry-run

    # S3 mode
    python scripts/automate_igv_tracks.py project1_example --s3-bucket my-igv-bucket --s3-prefix data/project1_example --dry-run
"""

import sys
import json
import csv
import io
import subprocess
import argparse
import tempfile
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import re

try:
    import boto3
    from botocore.exceptions import ClientError
    S3_AVAILABLE = True
except ImportError:
    S3_AVAILABLE = False
    boto3 = None

class IGVTrackAutomation:
    def __init__(self, project_name: str, data_dir: Optional[str] = None, genome: str = "hg38", 
                 igv_root: Optional[str] = None, dry_run: bool = False,
                 s3_bucket: Optional[str] = None, s3_prefix: Optional[str] = None,
                 s3_base_url: Optional[str] = None):
        """
        Initialize the automation pipeline.
        
        Args:
            project_name: Name of the project (used for JSON/CSV naming)
            data_dir: Root directory containing subfolders with data files (local mode)
            genome: Genome assembly (default: hg38)
            igv_root: Root directory of IGV web app (default: current working directory)
            dry_run: If True, show what would be done without making changes
            s3_bucket: S3 bucket name (S3 mode)
            s3_prefix: S3 prefix/path (S3 mode)
            s3_base_url: Base URL for S3 files (e.g., https://bucket.s3.region.amazonaws.com)
        """
        self.project_name = project_name
        self.genome = genome
        self.dry_run = dry_run
        
        # S3 mode or local mode
        self.s3_mode = s3_bucket is not None
        self.s3_bucket = s3_bucket
        self.s3_prefix = s3_prefix.rstrip('/') if s3_prefix else ''
        self.s3_base_url = s3_base_url
        self.s3_client = None
        self.temp_dir = None
        
        if self.s3_mode:
            if not S3_AVAILABLE:
                raise ImportError("boto3 is required for S3 mode. Install with: pip install boto3")
            self.s3_client = boto3.client('s3')
            self.temp_dir = Path(tempfile.mkdtemp(prefix=f"igv_{project_name}_"))
            self.data_dir = None
            
            # Determine base URL if not provided
            if not self.s3_base_url:
                region = self.s3_client.get_bucket_location(Bucket=s3_bucket).get('LocationConstraint', 'us-east-1')
                if region == 'us-east-1' or region is None:
                    self.s3_base_url = f"https://{s3_bucket}.s3.amazonaws.com"
                else:
                    self.s3_base_url = f"https://{s3_bucket}.s3.{region}.amazonaws.com"
        else:
            if not data_dir:
                raise ValueError("data_dir is required for local mode")
            self.data_dir = Path(data_dir)
        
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
        if not self.s3_mode:
            if not self.data_dir.exists():
                raise FileNotFoundError(f"Data directory not found: {self.data_dir}")
        
        if not self.create_bed_script.exists():
            raise FileNotFoundError(f"create_igv_bed.py script not found: {self.create_bed_script}")
        if not self.tracks_dir.exists():
            raise FileNotFoundError(f"Tracks directory not found: {self.tracks_dir}")
        
        if self.dry_run:
            print("🔍 DRY RUN MODE - No changes will be made")
        print(f"✓ Project: {project_name}")
        if self.s3_mode:
            print(f"✓ S3 Bucket: {self.s3_bucket}")
            print(f"✓ S3 Prefix: {self.s3_prefix}")
            print(f"✓ S3 Base URL: {self.s3_base_url}")
            print(f"✓ Temp directory: {self.temp_dir}")
        else:
            print(f"✓ Data directory: {self.data_dir}")
        print(f"✓ Genome: {genome}")
        print(f"✓ IGV root: {self.igv_root}")
    
    def list_s3_files(self, extensions: List[str]) -> List[str]:
        """List files in S3 bucket with given extensions."""
        if not self.s3_mode:
            raise ValueError("S3 mode not enabled")
        
        files = []
        paginator = self.s3_client.get_paginator('list_objects_v2')
        
        try:
            for page in paginator.paginate(Bucket=self.s3_bucket, Prefix=self.s3_prefix):
                if 'Contents' not in page:
                    continue
                
                for obj in page['Contents']:
                    key = obj['Key']
                    if any(key.endswith(ext) for ext in extensions):
                        files.append(key)
        except ClientError as e:
            print(f"✗ Error listing S3 files: {e}")
        
        return files
    
    def download_s3_file(self, s3_key: str, local_path: Path) -> bool:
        """Download a file from S3."""
        if self.dry_run:
            print(f"[DRY RUN] Would download s3://{self.s3_bucket}/{s3_key} to {local_path}")
            return True
        
        try:
            local_path.parent.mkdir(parents=True, exist_ok=True)
            self.s3_client.download_file(self.s3_bucket, s3_key, str(local_path))
            return True
        except ClientError as e:
            print(f"✗ Error downloading {s3_key}: {e}")
            return False
    
    def upload_s3_file(self, local_path: Path, s3_key: str) -> bool:
        """Upload a file to S3."""
        if self.dry_run:
            print(f"[DRY RUN] Would upload {local_path} to s3://{self.s3_bucket}/{s3_key}")
            return True
        
        try:
            self.s3_client.upload_file(str(local_path), self.s3_bucket, s3_key)
            print(f"✓ Uploaded to s3://{self.s3_bucket}/{s3_key}")
            return True
        except ClientError as e:
            print(f"✗ Error uploading to {s3_key}: {e}")
            return False
    
    def find_atac_files(self) -> Tuple[List[Path], List[Path]]:
        """Find ATAC-seq BED and BigWig files (local or S3)."""
        if self.s3_mode:
            bed_exts = ['.bed', '.narrowPeak', '.broadPeak', '.peak']
            bw_exts = ['.bw', '.bigwig']
            
            bed_keys = self.list_s3_files(bed_exts)
            bw_keys = self.list_s3_files(bw_exts)
            
            print(f"✓ Found {len(bed_keys)} BED files in S3")
            print(f"✓ Found {len(bw_keys)} BigWig files in S3")
            
            # Return S3 keys as Path representations
            return [Path(k) for k in bed_keys], [Path(k) for k in bw_keys]
        else:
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
        """Get immediate subfolders of the data directory (local or S3)."""
        if self.s3_mode:
            # Find unique first-level subdirectories in S3
            subfolders = set()
            prefix = self.s3_prefix + '/' if self.s3_prefix else ''
            
            paginator = self.s3_client.get_paginator('list_objects_v2')
            for page in paginator.paginate(Bucket=self.s3_bucket, Prefix=prefix, Delimiter='/'):
                if 'CommonPrefixes' in page:
                    for prefix_obj in page['CommonPrefixes']:
                        folder = prefix_obj['Prefix'].rstrip('/')
                        subfolders.add(folder)
            
            return sorted([Path(f) for f in subfolders])
        else:
            subfolders = [d for d in self.data_dir.iterdir() if d.is_dir() and not d.name.startswith('.')]
            return sorted(subfolders)
    
    def find_rna_files(self) -> Tuple[List[Path], List[Path]]:
        """Find RNA-seq BED files and DE results CSV files (local or S3)."""
        if self.s3_mode:
            bed_exts = ['.bed', '.genes.bed']
            csv_exts = ['.csv']
            
            bed_keys = self.list_s3_files(bed_exts)
            csv_keys = [k for k in self.list_s3_files(csv_exts) if not Path(k).name.startswith('.')]
            
            print(f"✓ Found {len(bed_keys)} existing RNA-seq BED files in S3")
            print(f"✓ Found {len(csv_keys)} DE results CSV files in S3")
            
            return [Path(k) for k in bed_keys], [Path(k) for k in csv_keys]
        else:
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
        """Find RNA-seq DESeq2 txt files matching the nonzero_*.txt pattern (local or S3)."""
        if self.s3_mode:
            txt_exts = ['.txt']
            all_txt_keys = self.list_s3_files(txt_exts)
            
            # Filter for nonzero pattern
            txt_keys = [k for k in all_txt_keys if 'nonzero_' in Path(k).name]
            
            print(f"✓ Found {len(txt_keys)} DESeq2 .txt result files in S3")
            return [Path(k) for k in txt_keys]
        else:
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


    
    def convert_de_to_bed(self, csv_file: Path, is_s3_key: bool = False) -> Optional[Path]:
        """Convert DE results CSV to BED format using create_igv_bed.py (works with S3 or local)."""
        if self.s3_mode and is_s3_key:
            # S3 mode: check if BED already exists
            bed_key = str(csv_file).replace('.csv', '_genes.bed')
            
            # Check if BED file exists in S3
            try:
                self.s3_client.head_object(Bucket=self.s3_bucket, Key=bed_key)
                print(f"✓ Skipping {csv_file.name} - {Path(bed_key).name} already exists in S3")
                return Path(bed_key)
            except ClientError:
                # BED doesn't exist, need to convert
                pass
            
            if self.dry_run:
                print(f"[DRY RUN] Would download, convert, and upload {csv_file.name}")
                return Path(bed_key)
            
            # Download CSV from S3
            local_csv = self.temp_dir / csv_file.name
            print(f"Downloading {csv_file} from S3...")
            if not self.download_s3_file(str(csv_file), local_csv):
                return None
            
            # Convert locally
            local_bed = self.temp_dir / f"{csv_file.stem}_genes.bed"
            print(f"Converting {csv_file.name} to {local_bed.name}...")
            
            try:
                cmd = [
                    sys.executable,
                    str(self.create_bed_script),
                    str(local_csv),
                    str(local_bed),
                    "--pval-threshold", "0.05",
                    "--fc-threshold", "1.5"
                ]
                if self.default_ortholog and self.default_ortholog.exists():
                    cmd.extend(["--ortholog-map", str(self.default_ortholog)])
                if self.default_annotation and self.default_annotation.exists():
                    cmd.extend(["--human-annotation", str(self.default_annotation)])
                
                subprocess.run(cmd, capture_output=True, text=True, check=True)
                print(f"✓ Successfully converted {csv_file.name}")
                
                # Upload BED to S3
                print(f"Uploading {local_bed.name} to S3...")
                if self.upload_s3_file(local_bed, bed_key):
                    # Clean up local files
                    local_csv.unlink()
                    local_bed.unlink()
                    return Path(bed_key)
                else:
                    return None
                    
            except subprocess.CalledProcessError as e:
                print(f"✗ Error converting {csv_file.name}: {e}")
                print(f"  stdout: {e.stdout}")
                print(f"  stderr: {e.stderr}")
                return None
        else:
            # Local mode (original logic)
            bed_file = csv_file.parent / f"{csv_file.stem}_genes.bed"
            
            if bed_file.exists():
                print(f"✓ Skipping {csv_file.name} - {bed_file.name} already exists")
                return bed_file
            
            if self.dry_run:
                print(f"[DRY RUN] Would convert {csv_file.name} to {bed_file.name}")
                return bed_file
            
            print(f"Converting {csv_file.name} to {bed_file.name}...")
            
            try:
                cmd = [
                    sys.executable,
                    str(self.create_bed_script),
                    str(csv_file),
                    str(bed_file),
                    "--pval-threshold", "0.05",
                    "--fc-threshold", "1.5"
                ]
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
        """Create a track entry for the JSON file (handles S3 URLs)."""
        # Determine URL based on mode
        if self.s3_mode:
            # Use S3 URL
            url = f"{self.s3_base_url}/{file_path}"
        else:
            # Convert absolute path to relative path from IGV root
            try:
                rel_path = file_path.relative_to(self.igv_root)
            except ValueError:
                # If file is not under IGV root, use it as-is
                rel_path = file_path
            url = str(rel_path)
        
        # Generate track name from file path
        name = file_path.stem.replace("_", " ").replace("-", " ").title()
        
        if track_type == "bed":
            return {
                "type": "bed",
                "url": url,
                "name": name
            }
        elif track_type == "annotation":
            return {
                "type": "annotation",
                "url": url,
                "name": name,
                "displayMode": "EXPANDED",
                "height": 100
            }
        elif track_type == "wig":
            return {
                "type": "wig",
                "url": url,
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
            print(f"📂 Processing: {subfolder.name if not self.s3_mode else subfolder}")
            print(f"{'='*60}")
            
            # Temporarily set data_dir/prefix to this subfolder
            if self.s3_mode:
                original_prefix = self.s3_prefix
                self.s3_prefix = str(subfolder)
            else:
                original_data_dir = self.data_dir
                self.data_dir = subfolder
            
            try:
                folder_name = subfolder.name if not self.s3_mode else Path(subfolder).name
                experiment_id = self._infer_hbc_id_from_path(subfolder)
                
                # Find ATAC-seq files
                print("\n📁 Scanning for ATAC-seq files...")
                atac_beds, atac_bws = self.find_atac_files()
                
                # Find RNA-seq files
                print("\n📁 Scanning for RNA-seq files...")
                rna_beds, de_csv_files = self.find_rna_files()
                
                # Convert CSV files to BED and track new BEDs
                converted_beds = []
                if de_csv_files:
                    print(f"\n🔄 Converting {len(de_csv_files)} CSV files to BED...")
                    for csv_file in de_csv_files:
                        bed_file = self.convert_de_to_bed(csv_file, is_s3_key=self.s3_mode)
                        if bed_file:
                            converted_beds.append(bed_file)
                
                # Combine all BED files and remove duplicates
                # Use string representation to compare paths (handles both Path objects and S3 keys)
                all_rna_beds = list(rna_beds) + converted_beds
                unique_rna_beds = []
                seen_paths = set()
                for bed_file in all_rna_beds:
                    bed_str = str(bed_file)
                    if bed_str not in seen_paths:
                        seen_paths.add(bed_str)
                        unique_rna_beds.append(bed_file)
                
                # Track all added files to prevent duplicates across track types
                added_files = set()
                
                # Add ATAC-seq BED files to records
                for bed_file in atac_beds:
                    file_str = str(bed_file)
                    if file_str not in added_files:
                        added_files.add(file_str)
                        track_records.append(self.create_track_record(bed_file, "bed", folder_name, experiment_id))
                
                # Add ATAC-seq BigWig files to records
                for bw_file in atac_bws:
                    file_str = str(bw_file)
                    if file_str not in added_files:
                        added_files.add(file_str)
                        track_records.append(self.create_track_record(bw_file, "wig", folder_name, experiment_id))
                
                # Add RNA-seq BED files to records (using deduplicated list)
                for bed_file in unique_rna_beds:
                    file_str = str(bed_file)
                    if file_str not in added_files:
                        added_files.add(file_str)
                        track_records.append(self.create_track_record(bed_file, "annotation", folder_name, experiment_id))
                
            finally:
                # Restore original data_dir/prefix
                if self.s3_mode:
                    self.s3_prefix = original_prefix
                else:
                    self.data_dir = original_data_dir
        
        print(f"\n✓ Total tracks collected: {len(track_records)}")
        return track_records
    
    def create_track_record(self, file_path: Path, track_type: str, folder_name: str, experiment_id: str) -> Dict[str, str]:
        """Create a track record dictionary for CSV export (handles S3 URLs)."""
        # Determine URL based on mode
        if self.s3_mode:
            # Use relative path from IGV root for CSV (data is synced locally)
            url = f"./{file_path}"
        else:
            # Convert absolute path to relative path from IGV root
            try:
                rel_path = file_path.relative_to(self.igv_root)
            except ValueError:
                rel_path = file_path
            url = str(rel_path)
        
        # Generate track name from file
        track_name = file_path.stem
        
        record = {
            "Subfolder": folder_name,
            "Experiment_ID": experiment_id,
            "name": track_name,
            "type": track_type,
            "url": url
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
                "Experiment_ID",
                "name"
            ],
            "columnDefs": {
                "name": {
                    "title": "Track Name"
                },
                "Subfolder": {
                    "title": "Source Folder"
                },
                "Experiment_ID": {
                    "title": "Experiment ID"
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
        """Infer experiment ID from path segments.

        Supports common naming conventions:
        - Prefix before first underscore: 'exp001_atacseq' -> 'exp001'
        - Legacy HBC format: 'hbc04693_atacseq' -> 'hbc04693'
        Falls back to the full folder name if no pattern matches.
        """
        for part in path.parts:
            # Extract prefix before the first underscore (generic convention)
            m = re.match(r"^([^_]+)_", part)
            if m:
                return m.group(1)
        return path.name
    
    def convert_rnaseq_txt_to_bed(self, txt_file: Path, experiment_id: str) -> Optional[Path]:
        """Convert DESeq2 tab-delimited txt to BED named <experiment_id>_<contrast>.bed."""
        contrast = self._extract_contrast(txt_file)
        if not contrast:
            print(f"✗ Could not parse contrast from {txt_file.name}")
            return None

        bed_name = f"{experiment_id}_{contrast}.bed"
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
        finally:
            # Clean up temp directory in S3 mode
            if self.s3_mode and self.temp_dir and self.temp_dir.exists():
                import shutil
                shutil.rmtree(self.temp_dir)
                print(f"\n🧹 Cleaned up temp directory: {self.temp_dir}")

def main():
    parser = argparse.ArgumentParser(
        description="Automate IGV track creation with CSV table and custom data modal",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Local mode: Scan all projects in data/ directory automatically
  python automate_igv_tracks.py
  
  # Local mode: Process a specific project
  python automate_igv_tracks.py project1_example data/project1_example/ --dry-run
  python automate_igv_tracks.py project1_example data/project1_example/ --genome hg38

  # S3 mode: Process project from S3 bucket
  python automate_igv_tracks.py project1_example --s3-bucket my-igv-bucket --s3-prefix data/project1_example --dry-run
  python automate_igv_tracks.py project2_mouse --s3-bucket my-bucket --s3-prefix projects/project2_mouse --genome mm10
        """
    )
    
    parser.add_argument("project_name", nargs='?', help="Name of the project (used for JSON/CSV naming). If omitted, scans all projects in data/")
    parser.add_argument("data_directory", nargs='?', help="Directory containing subfolders with ATAC-seq and RNA-seq data files (local mode)")
    parser.add_argument("--genome", default="hg38", help="Genome assembly (default: hg38)")
    parser.add_argument("--igv-root", help="Root directory of IGV web app (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without making changes")
    parser.add_argument("--s3-bucket", help="S3 bucket name (enables S3 mode)")
    parser.add_argument("--s3-prefix", help="S3 prefix/path within bucket")
    parser.add_argument("--s3-base-url", help="Base URL for S3 files (auto-detected if not provided)")
    
    args = parser.parse_args()
    
    try:
        # Determine IGV root
        igv_root = Path(args.igv_root) if args.igv_root else Path.cwd()
        
        # Check for S3 mode
        s3_mode = args.s3_bucket is not None
        
        if s3_mode:
            # S3 mode requires project name
            if not args.project_name:
                print("❌ Error: project_name is required in S3 mode")
                sys.exit(1)
            
            automation = IGVTrackAutomation(
                project_name=args.project_name,
                genome=args.genome,
                igv_root=str(igv_root),
                dry_run=args.dry_run,
                s3_bucket=args.s3_bucket,
                s3_prefix=args.s3_prefix,
                s3_base_url=args.s3_base_url
            )
            automation.run_pipeline()
            
        elif not args.project_name and not args.data_directory:
            # Local mode: scan data/ directory for all projects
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
                    dry_run=args.dry_run,
                    s3_bucket=None
                )
                automation.run_pipeline()
            
            print(f"\n{'='*80}")
            print(f"✅ All {len(projects)} project(s) processed successfully!")
            print(f"{'='*80}")
            
        else:
            # Local mode: process single project with provided arguments
            if not args.project_name or not args.data_directory:
                print("❌ Error: Both project_name and data_directory are required in local mode")
                sys.exit(1)
            
            automation = IGVTrackAutomation(
                project_name=args.project_name,
                data_dir=args.data_directory,
                genome=args.genome,
                igv_root=args.igv_root,
                dry_run=args.dry_run,
                s3_bucket=None
            )
            automation.run_pipeline()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
