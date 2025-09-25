# IGV-Web Application

This repository contains an IGV-Web application with custom genomic data tracks and configurations.

## Getting Started

### Prerequisites

- Node.js and npm installed on your system
- A modern web browser

### Installation

1. Clone this repository to your local machine:
   ```bash
   git clone <repository-url>
   cd app-igv-skinpo1
   ```

2. Install http-server globally (if not already installed):
   ```bash
   npm install -g http-server
   ```

### Running the Application

Start the http-server and pass it the path to this repository folder:

```bash
http-server -a localhost .
```

Or using npx (no global installation required):

```bash
npx http-server -a localhost .
```

### Accessing the Application

Open a web browser and navigate to:
- `http://localhost:8080`
- or `http://localhost:8080/index.html`

The IGV-Web application will load with the custom tracks and configurations included in this repository.

## Repository Structure

- `ATACseq/` - Contains ATAC-seq data files (bed, bigwig, and narrowPeak files)
- `resources/` - Contains session configurations and track definitions
- `css/` - Custom styling and FontAwesome icons
- `img/` - Application images and logos
- `index.html` - Main application entry point
- `igvwebConfig.js` - IGV-Web configuration file

## Adding Custom Tracks

To add custom tracks to your IGV-Web application, you can use the existing track configuration files:

### Track Configuration Files

The following track configuration files are available in the `resources/tracks/` directory:

- **`trackRegistry.json`** - Main registry file that defines available track collections
- **`project1_bed.json`** - Configuration for BED format tracks
- **`project1_bigwig.json`** - Configuration for BigWig format tracks

### How to Add Tracks

1. **Place your data files** in the appropriate directory:
   - For BED files: Place `.bed` files in `ATACseq/bed_files/` or create a new directory
   - For BigWig files: Place `.bw` files in `ATACseq/bw_files/` or create a new directory
   - For narrowPeak files: Place `.narrowPeak` files in `ATACseq/bed_files/` or create a new directory

2. **Update track configurations**:
   - Edit `project1_bed.json` to add BED track definitions
   - Edit `project1_bigwig.json` to add BigWig track definitions
   - Update `trackRegistry.json` to register your new track collections

3. **Example track configuration**:
   ```json
   {
     "name": "My Custom Track",
     "url": "ATACseq/bed_files/my_track.bed",
     "type": "annotation",
     "displayMode": "EXPANDED"
   }
   ```

4. **Restart the application** after making changes to track configurations.

## Additional Resources

For more information about hosting and running IGV-Web applications, see the official IGV documentation:
- [Hosting Your Own IGV-Web](https://igv.org/doc/webapp/#Hosting/#serving-and-running-the-app)

## Notes

- Large genomic data files (*.bed, *.bw, *.narrowPeak) are excluded from git tracking via .gitignore
- The application is configured to work with the included genomic datasets and custom tracks
