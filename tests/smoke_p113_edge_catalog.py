"""Live smoke check for the Microsoft Edge voice service catalogue.

Run only in CI/integration environments with internet access.
"""
from providers.tts_edge import DEFAULT_VOICE, catalog

rows = catalog(refresh=True)
ids = {row["id"] for row in rows}
locales = {row["locale"] for row in rows if row["locale"]}
assert len(rows) >= 100, f"Expected 100+ live voices, received {len(rows)}"
assert DEFAULT_VOICE in ids, f"British default {DEFAULT_VOICE} is not in the live catalogue"
assert any(locale.startswith("ar-") for locale in locales), "No Arabic voice locale found"
assert any(locale.startswith("en-GB") for locale in locales), "No British English locale found"
print(f"Microsoft Edge voice catalogue: {len(rows)} voices across {len(locales)} locales")
print(f"British voice verified: {DEFAULT_VOICE}; Arabic locale verified.")
