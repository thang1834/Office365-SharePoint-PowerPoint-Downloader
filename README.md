# Office 365 SharePoint PowerPoint Downloader

**English** | [Tiếng Việt](README-vi.md)

A Python CLI that captures every slide of a SharePoint-hosted PowerPoint presentation and assembles them into a single PDF — no SharePoint editing permissions required.

<!-- TODO(demo): add screenshot/GIF of a capture run (progress bar + resulting PDF) here -->

## Features

- **Automated capture** — drives Chrome via Selenium, opens the presentation, and screenshots each slide at high resolution.
- **Smart end detection** — perceptual image hashing detects the last slide and skips duplicate frames.
- **Animation aware** — waits for transitions and DOM stability instead of fixed sleeps.
- **Session reuse** — can attach to your existing Chrome profile, so no repeated Microsoft 365 login.
- **Resilient** — typed exceptions, retry with exponential backoff, debug logging, and page-source dumps on failure.
- **Configurable** — CLI flags, JSON config files, saved profiles, and environment variables.

## Tech Stack

Python 3.7+ · Selenium 4 · Pillow · imagehash · tqdm · ReportLab

## Getting Started

Requirements: Python 3.7+, Google Chrome (ChromeDriver is managed by Selenium).

```bash
git clone https://github.com/thang1834/Office365-SharePoint-PowerPoint-Downloader.git
cd Office365-SharePoint-PowerPoint-Downloader
pip install -r requirements.txt
python main.py "https://yourcompany.sharepoint.com/sites/team/presentation.pptx"
```

Slides are written to `slides/` as `slide_001.png`, `slide_002.png`, … plus a combined `presentation.pdf`.

Common options:

```bash
python main.py "<URL>" -o my_presentation          # custom output folder
python main.py "<URL>" --headless                  # no browser window
python main.py "<URL>" --window-width 2560 --window-height 1440 --pdf-resolution 150
python main.py "<URL>" -c config.json              # JSON config (see config.example.json)
python main.py "<URL>" --no-profile                # manual login instead of Chrome profile
python main.py "<URL>" --debug                     # verbose logs
```

> Using your Chrome profile requires Chrome to be fully closed first, otherwise the profile is locked.

## Architecture

```
main.py                  # CLI entry point
src/
├── browser.py           # Chrome/WebDriver setup and profile handling
├── capture.py           # Slide navigation and screenshot loop
├── config.py            # Configuration dataclasses (CLI / JSON / env)
├── image_utils.py       # Perceptual-hash and pixel comparison
├── image_cache.py       # LRU cache for captured frames
├── image_validator.py   # Frame validation
├── pdf_generator.py     # PDF assembly with ReportLab
├── exceptions.py        # Typed error hierarchy
└── utils.py             # Shared helpers
```

The capture loop advances the presentation, waits for the page to stabilize, hashes each frame to detect changes and the final slide, then hands the frames to the PDF generator. Memory use is bounded by an LRU image cache.

## Limitations

- Complex animations may not be captured perfectly.
- Best results at 1920×1080 or higher, on a stable connection.
- Some SharePoint tenants may require additional authentication steps.

## License

MITNC-1.0 (source-available, not OSI-approved; earlier releases keep old license) - see [`LICENSE`](LICENSE).

> For educational and personal use. Respect Microsoft's terms of service, your organization's policies, and the copyright of presentation content. Only capture presentations you are authorized to access.

## Author

**Thang Duc Nguyen** — [github.com/thang1834](https://github.com/thang1834)
