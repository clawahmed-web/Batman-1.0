"""Live smoke check for the Microsoft Edge voice service catalogue and audio path.

Run only in CI/integration environments with internet access.
"""
import asyncio

from providers.tts_edge import DEFAULT_VOICE, EdgeTTS, british_voice, catalog


async def verify_speech(voice: str) -> int:
    engine = EdgeTTS({"voice": voice})
    chunks = [chunk async for chunk in engine.speak(
        "Good evening, Batman. I am Alfred, at your service.",
        voice=voice,
        language="en-GB",
    )]
    pcm_bytes = sum(len(chunk) for chunk in chunks)
    assert pcm_bytes > 12_000, f"British voice produced too little audio: {pcm_bytes} bytes"
    return pcm_bytes


rows = catalog(refresh=True)
ids = {row["id"] for row in rows}
locales = {row["locale"] for row in rows if row["locale"]}
assert len(rows) >= 100, f"Expected 100+ live voices, received {len(rows)}"
assert any(locale.startswith("ar-") for locale in locales), "No Arabic voice locale found"
assert any(locale.startswith("en-GB") for locale in locales), "No British English locale found"
selected_british_voice = british_voice(rows)
assert selected_british_voice in ids, (
    f"Resolved British voice {selected_british_voice} is not in the live catalogue"
)
pcm_bytes = asyncio.run(verify_speech(selected_british_voice))
print(f"Microsoft Edge voice catalogue: {len(rows)} voices across {len(locales)} locales")
print(f"British voice verified: {selected_british_voice}; decoded {pcm_bytes} PCM bytes.")
