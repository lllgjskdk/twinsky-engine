"""Create the public example using the fictional Singapore birth from the golden tests."""
from pathlib import Path

from twinsky_engine import birth, report_pdf, vedic_chart


def main():
    zone = "Asia/Singapore"
    value = birth("1994-05-12T09:30", lat=1.29, lng=103.85, gender="female", timezone=zone)
    result = report_pdf(vedic_chart(value, timezone=zone), fictional=True)
    target = Path(__file__).resolve().parent / "fictional-jyotish.pdf"
    target.write_bytes(result)
    print(target)


if __name__ == "__main__":
    main()
