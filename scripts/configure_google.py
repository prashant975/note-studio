"""Import this computer's app registration; never imports a user's saved login.

Operators do this from the app (Settings -> Sign-in, "Use this file"); this is the
same step for an administrator at a terminal, with the same checks
(note_studio/google_registration.py).
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registration", type=Path)
    args = parser.parse_args()
    from note_studio import google_registration

    try:
        google_registration.save(args.registration.expanduser().read_bytes())
    except (OSError, google_registration.RegistrationError) as problem:
        parser.error(str(problem))
    print("Google registration saved with native credential protection. Restart the app.")


if __name__ == "__main__":
    main()
