"""Run the Group 29 Track B final from the project root."""
from analysis.config import RAW, SOURCES
from analysis.download_data import download
from analysis.pipeline import run
from analysis.website import build_website


if __name__ == "__main__":
    if any(not (RAW / name).exists() for name in SOURCES):
        download()
    run(make_report=False)
    build_website()
