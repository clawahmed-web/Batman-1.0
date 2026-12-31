"""One turn of a story: the prompt the engine gets, and what comes back.

The prompt is built only from what belongs in it: the character's fixed identity
and speech style, its knowledge limits, the world's laws and the scene, and the
facts in canon, character and world memory. An inference stays out of the prompt
until the user promotes it, so a guess cannot quietly become the story.
"""
from __future__ import annotations

from core import adult_mode_characters as characters
from core import ambiguity_gate
from core import adult_mode_memory as memory
from core import adult_mode_metrics as metrics
from core import adult_mode_provider as provider
from core import adult_mode_storage as storage
from core import adult_mode_story as story
from core import adult_mode_world as worlds

PROMPT_LAYERS = ("canon", "character", "world")


class TurnError(RuntimeError):
    """The turn cannot be taken as asked."""


def build_prompt(session, story_world, character, memories) -> str:
    """The whole brief for one reply, in the order the engine reads it."""
    lines = [
        f"You are {character.name}, {character.role} in {story_world.name}.",
        f"You are {character.age_years} years old.",
        f"You speak like this: {character.speech_style}.",
        f"What drives you: {'; '.join(character.motives)}.",
        f"What you are like: {'; '.join(character.traits)}.",
        f"What you do not know: {'; '.join(character.knowledge_limits)}.",
        f"The rules of this world: {'; '.join(story_world.laws)}.",
    ]
    if story_world.scene:
        present = ", ".join(story_world.scene.get("present") or ()) or "nobody else"
        lines.append(f"The scene: {story_world.scene['location']}, with {present}.")
    if character.relations:
        pairs = "; ".join(f"{name}: {kind}" for name, kind in character.relations.items())
        lines.append(f"Your relations: {pairs}.")
    known = [item.text for item in memories if item.layer in PROMPT_LAYERS and not item.retired]
    if known:
        lines.append("What is established: " + " | ".join(known))
    return "\n".join(lines)


def gate_turn(character, *, by_person: bool):
    """The age and the agreement, judged before a turn is even built.

    A turn the person typed is their agreement for that turn. A turn nobody asked for is not,
    and the gate says so instead of taking it.
    """
    situation = ambiguity_gate.Situation(
        character=character.id,
        age=character.age_years,
        consent="yes" if by_person else None,
    )
    return ambiguity_gate.Gate().judge(situation)


def take_turn(backend, *, session_id: str, character_id: str, user_text: str,
              model_id: str, by_person: bool = True) -> dict:
    """Ask for one reply, and keep the turn only when it actually arrived."""
    storage.require_unlocked("take a story turn")
    session = story.load(session_id)
    if character_id not in session.character_ids:
        raise TurnError("That character is not in this story")
    story_world = worlds.load(session.world_id)
    character = characters.load(character_id)
    decision = gate_turn(character, by_person=by_person)
    if decision.action != ambiguity_gate.PROCEED:
        return {"ok": False, "error": decision.reason, "reply": "", "measurement": None,
                "ask": decision.question, "offer": decision.offer}
    # Who may write a turn. core.adult_mode_control is the rule; it needs to know which character is
    # the person's, which the session records. Without that record the rule cannot be applied and the
    # turn goes ahead as it always did - the fix is to record it, which the studio now does.
    if session.person_character and character_id == session.person_character:
        return {"ok": False, "reply": "", "measurement": None,
                "error": (f"{character_id} is your character. The assistant writes the other "
                          "characters, not yours.")}
    memories = []
    for layer in PROMPT_LAYERS:
        memories.extend(memory.items(profile_id=session.profile_id, layer=layer))
    prompt = build_prompt(session, story_world, character, memories)
    request = provider.ProviderRequest(
        text=f"{prompt}\n\n{user_text}",
        profile_id=session.profile_id,
        session_id=session.id,
    )
    measurement, result = metrics.measure_call(
        lambda item: provider.request(backend, item), request, model_id=model_id
    )
    if measurement.error:
        # The turn did not happen, so nothing is written into the story.
        return {"ok": False, "error": measurement.error, "reply": "", "measurement": measurement}
    story.append(session_id, role="user", text=user_text)
    story.append(session_id, role="character", text=result.text)
    return {"ok": True, "error": "", "reply": result.text, "measurement": measurement}
