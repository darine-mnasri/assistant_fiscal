"""Lit et affiche des pages du PDF directement avec PyMuPDF.

Usage :
    python scripts/lire_pages_pdf.py 73 106 107 16 52 18 45 46 108 54 55
"""
import sys
import fitz

PDF = "data/raw/code_irpp_is/2026/code_irpp_is_2026.pdf"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    doc = fitz.open(PDF)
    for arg in sys.argv[1:]:
        n = int(arg)
        print(f"===== PAGE PDF {n} =====")
        print(doc[n - 1].get_text())


if __name__ == "__main__":
    main()
