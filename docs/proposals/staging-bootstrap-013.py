"""Render a disposable-only 013 review copy. Does not connect to any database."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys


SOURCE = Path(__file__).resolve().parents[2] / "supabase/migrations/013_optional_class_approval.sql"
SOURCE_SHA256 = "2910492b1ef7a236bfb8c337615f4f899e78f4d90fd83f35c40360289c4f427a"
FIXTURE_ORIGIN = "https://staging-fixture.invalid"
ORIGIN_INSERT = re.compile(
    r"^INSERT INTO ulex_approval_private\.storage_origin\(origin\) VALUES \('(https://[a-z0-9]{20}\.supabase\.co)'\);$",
    re.MULTILINE,
)
ADMISSION = """-- NONDEPLOYABLE. Generated 013 review copy for a verified disposable cluster only.
BEGIN;
DO $staging_013_admission$
BEGIN
  IF current_setting('ulex.staging_bootstrap_disposable', true) IS DISTINCT FROM 'reviewed'
     OR current_user <> 'ulex_offline' OR current_database() <> 'postgres'
     OR inet_server_addr() IS DISTINCT FROM '127.0.0.1'::inet
     OR current_setting('server_version_num')::integer / 10000 <> 17 THEN
    RAISE EXCEPTION 'Staging 013 is restricted to the verified disposable review';
  END IF;
END
$staging_013_admission$;
"""


def render(origin):
    source = SOURCE.read_text(encoding="utf-8")
    if sha256(source.encode("utf-8")).hexdigest() != SOURCE_SHA256:
        raise ValueError("013 source fingerprint differs. Review the historical file first.")
    matches = list(ORIGIN_INSERT.finditer(source))
    if len(matches) != 1 or source.count("\nBEGIN;\n") != 1:
        raise ValueError("Expected one origin pin and one top-level 013 transaction.")
    match = matches[0]
    if origin == match.group(1):
        raise ValueError("The existing project origin cannot be used for staging.")
    if origin != FIXTURE_ORIGIN and not re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", origin):
        raise ValueError("Use the exact HTTPS origin of the new hosted project.")

    start, end = match.span(1)
    review = source[:start] + origin + source[end:]
    return review.replace("\nBEGIN;\n", "\n" + ADMISSION, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", action="store_true", help="Use a synthetic origin for offline rehearsal.")
    mode.add_argument("--project-ref", help="New project ref verified independently in the Dashboard.")
    args = parser.parse_args()
    if not args.fixture and not re.fullmatch(r"[a-z0-9]{20}", args.project_ref):
        parser.error("Expected a lowercase hosted project ref.")
    origin = FIXTURE_ORIGIN if args.fixture else f"https://{args.project_ref}.supabase.co"
    try:
        review = render(origin)
    except ValueError as error:
        parser.exit(2, f"{error}\n")
    sys.stdout.buffer.write(review.encode("utf-8"))


if __name__ == "__main__":
    main()
