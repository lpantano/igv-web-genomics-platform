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

## Notes

- Large genomic data files (*.bed, *.bw, *.narrowPeak) are excluded from git tracking via .gitignore
- The application is configured to work with the included genomic datasets and custom tracks
