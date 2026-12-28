from ..services.session import db
import asyncio
import difflib
from ..prompts import load_prompt

# load subject prompt
PHYISICAL_EDUCATION = load_prompt('physical_education_1')
OLEVEL_PHYSICS = load_prompt('olevel_physics')
ORDINARY_MATHEMATICS = load_prompt('ordinary_mathematics')
ORDINARY_BIOLOGY = load_prompt('ordinary_biology')

async def instructions_for_question_generation_for_physical_education_1(topics: list[str], subject: str = "physical_education_1") -> str:
    def list_topic_ids() -> list[str]:
        refs = db.collection("subjects").document(subject).collection("topics").list_documents()
        return [r.id for r in refs]

    def resolve_topic(raw: str, valid_ids: list[str]) -> str | None:
        cleaned = raw.strip()
        if cleaned in valid_ids:
            return cleaned
        lookup = {i.casefold(): i for i in valid_ids}
        if cleaned.casefold() in lookup:
            return lookup[cleaned.casefold()]
        close = difflib.get_close_matches(cleaned.casefold(), list(lookup), n=1, cutoff=0.85)
        return lookup[close[0]] if close else None

    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_important_notes = []
    elements_of_construct = set()

    # 1. Get the real topic IDs and resolve the requested topics against them
    valid_ids = await asyncio.to_thread(list_topic_ids)
    # print(f"[PE1] subject={subject!r} requested={topics!r} valid_ids={valid_ids!r}")

    if not valid_ids:
        return (
            f"ERROR: No topics found under subjects/{subject}/topics. "
            "The subject ID or the Firestore project/credentials are wrong."
        )

    resolved, unknown = [], []
    for t in topics:
        match = resolve_topic(t, valid_ids)
        if match:
            resolved.append(match)
        else:
            unknown.append(t)

    if unknown:
        return (
            f"ERROR: Unknown topic(s): {unknown}. "
            f"Use only these exact topic IDs: {valid_ids}."
        )

    topics = list(dict.fromkeys(resolved))  # dedupe, keep order

    # 2. Fetch all documents concurrently
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(t)
        for t in topics
    ]
    docs = await asyncio.gather(
        *[asyncio.to_thread(ref.get) for ref in doc_refs],
        return_exceptions=True,
    )

    # 3. Process results
    empty_topics = []
    for topic, ref, doc in zip(topics, doc_refs, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching {ref.path}: {doc}")
            empty_topics.append(topic)
            continue

        if not doc.exists:
            print(f"Exists in listing but has no fields: {ref.path}")
            empty_topics.append(topic)
            continue

        data = doc.to_dict() or {}

        element = data.get("element_of_construct")
        elements_of_construct.add(str(element) if element is not None else "Unspecified")

        competency = data.get("competency")
        if competency:
            all_competencies.append(str(competency))

        important_note = data.get("important_note")
        if important_note:
            all_important_notes.append(str(important_note))

        learning_outcomes = data.get("learning_outcomes", [])
        if isinstance(learning_outcomes, list):
            all_learning_outcomes.extend(str(i) for i in learning_outcomes)
        elif learning_outcomes:
            all_learning_outcomes.append(str(learning_outcomes))

        topic_scope = data.get("topic_scope", [])
        if isinstance(topic_scope, list):
            all_topic_scopes.extend(str(i) for i in topic_scope)
        elif topic_scope:
            all_topic_scopes.append(str(topic_scope))

    if empty_topics:
        return (
            f"ERROR: Could not load curriculum data for: {empty_topics}. "
            "Tell the learner these topics are unavailable and ask them to choose others."
        )

    # Enforce that all selected topics share the same element of construct
    if len(elements_of_construct) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they belong to different elements of construct: {list(elements_of_construct)}. "
            "Ask the learner to choose topics that share the same element of construct."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = "; ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = "; ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = "; ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = "; ".join(all_important_notes) if all_important_notes else "None specified"
    formatted_element = elements_of_construct.pop() if elements_of_construct else "None specified"

    return PHYISICAL_EDUCATION.substitute(
        formatted_notes=formatted_notes,
        formatted_topics=formatted_topics,
        formatted_scopes=formatted_scopes,
        formatted_element=formatted_element,
        formatted_outcomes=formatted_outcomes,
        formatted_competencies=formatted_competencies
    )


async def instructions_for_question_generation_for_olevel_physics(topics: list[str], subject: str = "olevel_physics") -> str:

    # `db` is the Firestore client already defined elsewhere in this module.

    # Set to False if topics from different constructs may be combined in one item.
    REQUIRE_SAME_CONSTRUCT = True

    def _as_list(value) -> list[str]:
        """Normalise a Firestore field (None, str or list) into a clean list of strings."""
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return [str(v).strip() for v in value if str(v).strip()]
        text = str(value).strip()
        return [text] if text else []

    def _unique(items: list[str]) -> list[str]:
        return list(dict.fromkeys(items))

    def list_topic_ids() -> list[str]:
        refs = db.collection("subjects").document(subject).collection("topics").list_documents()
        return [r.id for r in refs]

    def resolve_topic(raw: str, valid_ids: list[str]) -> str | None:
        cleaned = raw.strip()
        if cleaned in valid_ids:
            return cleaned
        lookup = {i.casefold(): i for i in valid_ids}
        if cleaned.casefold() in lookup:
            return lookup[cleaned.casefold()]
        close = difflib.get_close_matches(cleaned.casefold(), list(lookup), n=1, cutoff=0.85)
        return lookup[close[0]] if close else None

    all_competencies: list[str] = []
    all_topic_scopes: list[str] = []
    all_learning_outcomes: list[str] = []
    all_important_notes: list[str] = []
    all_calculations: list[str] = []
    constructs: set[str] = set()

    # 1. Get the real topic IDs and resolve the requested topics against them
    valid_ids = await asyncio.to_thread(list_topic_ids)
    print(f"[PHY] subject={subject!r} requested={topics!r} valid_ids={valid_ids!r}")

    if not valid_ids:
        return (
            f"ERROR: No topics found under subjects/{subject}/topics. "
            "The subject ID or the Firestore project/credentials are wrong."
        )

    resolved, unknown = [], []
    for t in topics:
        match = resolve_topic(t, valid_ids)
        if match:
            resolved.append(match)
        else:
            unknown.append(t)

    if unknown:
        return (
            f"ERROR: Unknown topic(s): {unknown}. "
            f"Use only these exact topic IDs: {valid_ids}."
        )

    topics = list(dict.fromkeys(resolved))  # dedupe, keep order

    # 2. Fetch all documents concurrently
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(t)
        for t in topics
    ]
    docs = await asyncio.gather(
        *[asyncio.to_thread(ref.get) for ref in doc_refs],
        return_exceptions=True,
    )

    # 3. Process results
    empty_topics = []
    for topic, ref, doc in zip(topics, doc_refs, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching {ref.path}: {doc}")
            empty_topics.append(topic)
            continue

        if not doc.exists:
            print(f"Exists in listing but has no fields: {ref.path}")
            empty_topics.append(topic)
            continue

        data = doc.to_dict() or {}

        constructs.add("; ".join(_as_list(data.get("construct"))) or "Unspecified")
        all_competencies.extend(_as_list(data.get("competency")))
        all_important_notes.extend(_as_list(data.get("important_note")))
        all_learning_outcomes.extend(_as_list(data.get("learning_outcomes")))
        all_topic_scopes.extend(_as_list(data.get("topic_scope")))
        all_calculations.extend(_as_list(data.get("calculations")))

    if empty_topics:
        return (
            f"ERROR: Could not load curriculum data for: {empty_topics}. "
            "Tell the learner these topics are unavailable and ask them to choose others."
        )

    # Enforce that all selected topics share the same construct (can be switched off above)
    if REQUIRE_SAME_CONSTRUCT and len(constructs) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they belong to different constructs: {sorted(constructs)}. "
            "Ask the learner to choose topics that share the same construct."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_construct = "; ".join(sorted(constructs)) if constructs else "None specified"
    formatted_competencies = "; ".join(_unique(all_competencies)) if all_competencies else "None specified"
    formatted_scopes = "; ".join(_unique(all_topic_scopes)) if all_topic_scopes else "None specified"
    formatted_outcomes = "; ".join(_unique(all_learning_outcomes)) if all_learning_outcomes else "None specified"
    formatted_notes = "; ".join(_unique(all_important_notes)) if all_important_notes else "None specified"
    formatted_calculations = (
        "\n".join(f"      - {c}" for c in _unique(all_calculations))
        if all_calculations
        else "      - None specified (the item then carries NO calculation and NO numbers)"
    )

    return OLEVEL_PHYSICS.substitute(
        formatted_notes=formatted_notes,
        formatted_topics=formatted_topics,
        formatted_scopes=formatted_scopes,
        formatted_construct=formatted_construct,
        formatted_outcomes=formatted_outcomes,
        formatted_competencies=formatted_competencies,
        formatted_calculations=formatted_calculations
             
    )


async def instructions_for_question_generation_for_ordinary_mathematics(topics: list[str], subject: str = "ordinary_mathematics") -> str:
    # Set to True only if you want to allow topics from different constructs in one item.
    ALLOW_MIXED_CONSTRUCTS = False

    def list_topic_ids() -> list[str]:
        refs = db.collection("subjects").document(subject).collection("topics").list_documents()
        return [r.id for r in refs]

    def resolve_topic(raw: str, valid_ids: list[str]) -> str | None:
        cleaned = raw.strip()
        if cleaned in valid_ids:
            return cleaned
        lookup = {i.casefold(): i for i in valid_ids}
        if cleaned.casefold() in lookup:
            return lookup[cleaned.casefold()]
        close = difflib.get_close_matches(cleaned.casefold(), list(lookup), n=1, cutoff=0.85)
        return lookup[close[0]] if close else None

    def as_list(value) -> list[str]:
        """Firestore fields may be a string or a list. Always return a clean list of strings."""
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return [str(v).strip() for v in value if str(v).strip()]
        text = str(value).strip()
        return [text] if text else []

    all_competences = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_important_notes = []
    constructs = set()

    # 1. Get the real topic IDs and resolve the requested topics against them
    valid_ids = await asyncio.to_thread(list_topic_ids)
    # print(f"[MATH] subject={subject!r} requested={topics!r} valid_ids={valid_ids!r}")

    if not valid_ids:
        return (
            f"ERROR: No topics found under subjects/{subject}/topics. "
            "The subject ID or the Firestore project/credentials are wrong."
        )

    resolved, unknown = [], []
    for t in topics:
        match = resolve_topic(t, valid_ids)
        if match:
            resolved.append(match)
        else:
            unknown.append(t)

    if unknown:
        return (
            f"ERROR: Unknown topic(s): {unknown}. "
            f"Use only these exact topic IDs: {valid_ids}."
        )

    topics = list(dict.fromkeys(resolved))  # dedupe, keep order

    # 2. Fetch all documents concurrently
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(t)
        for t in topics
    ]
    docs = await asyncio.gather(
        *[asyncio.to_thread(ref.get) for ref in doc_refs],
        return_exceptions=True,
    )

    # 3. Process results
    empty_topics = []
    for topic, ref, doc in zip(topics, doc_refs, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching {ref.path}: {doc}")
            empty_topics.append(topic)
            continue

        if not doc.exists:
            print(f"Exists in listing but has no fields: {ref.path}")
            empty_topics.append(topic)
            continue

        data = doc.to_dict() or {}

        construct = data.get("construct")
        constructs.add(str(construct).strip() if construct else "Unspecified")

        all_competences.extend(as_list(data.get("competence")))
        all_important_notes.extend(as_list(data.get("important_note")))
        all_learning_outcomes.extend(as_list(data.get("learning_outcomes")))
        all_topic_scopes.extend(as_list(data.get("topic_scope")))

    if empty_topics:
        return (
            f"ERROR: Could not load curriculum data for: {empty_topics}. "
            "Tell the learner these topics are unavailable and ask them to choose others."
        )

    # Enforce that all selected topics share the same construct
    if len(constructs) > 1 and not ALLOW_MIXED_CONSTRUCTS:
        return (
            f"ERROR: Topics cannot be integrated because they belong to different constructs: {sorted(constructs)}. "
            "Ask the learner to choose topics that share the same construct."
        )

    # Join accumulated lists for injection into the prompt (dedupe, keep order)
    def join(items: list[str]) -> str:
        items = list(dict.fromkeys(items))
        return "; ".join(items) if items else "None specified"

    formatted_topics = ", ".join(topics)
    formatted_competences = join(all_competences)
    formatted_scopes = join(all_topic_scopes)
    formatted_outcomes = join(all_learning_outcomes)
    formatted_notes = join(all_important_notes)
    formatted_construct = " / ".join(sorted(constructs)) if constructs else "None specified"

    return ORDINARY_MATHEMATICS.substitute(
        formatted_notes=formatted_notes,
        formatted_topics=formatted_topics,
        formatted_scopes=formatted_scopes,
        formatted_construct=formatted_construct,
        formatted_outcomes=formatted_outcomes,
        formatted_competences=formatted_competences
    )


async def instructions_for_question_generation_for_ordinary_biology(topics: list[str], subject: str = "ordinary_biology", section: str = "A", part: str = "",) -> str:
    """
    Build the system prompt for generating ONE UNEB UCE Biology Paper 1 (553/1) item.

    section: "A" -> compulsory short-scenario item (lined spaces in the real paper)
             "B" -> optional extended-scenario item (answer booklet in the real paper)
    part:    only for section "B". "I" (environment / ecology style) or
             "II" (human health / physiology style). None lets the model choose
             the part that best fits the topics.
    """
    # Biology items usually integrate ideas from different areas in one scenario
    # (for example the eye, bones and smoking in one patient). Mixed constructs are allowed.
    ALLOW_MIXED_CONSTRUCTS = True

    section = (section or "A").strip().upper()
    if section not in ("A", "B"):
        return "ERROR: section must be 'A' or 'B'."
    part_clean = (part or "").strip().upper() or None
    if part_clean not in (None, "I", "II"):
        return "ERROR: part must be 'I', 'II' or None."
    if section == "A":
        part_clean = None

    def as_list(value) -> list[str]:
        """Firestore fields may be a string or a list. Always return a clean list of strings."""
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return [str(v).strip() for v in value if str(v).strip()]
        text = str(value).strip()
        return [text] if text else []

    all_competences = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_important_notes = []
    constructs = set()

    # 1. Clean the selected topic IDs (no listing of the whole collection)
    topics = list(dict.fromkeys(t.strip() for t in topics if t and t.strip()))
    if not topics:
        return "ERROR: No topics were selected. Ask the learner to choose at least one topic."

    # 2. Fetch ONLY the selected topic documents, concurrently
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(t)
        for t in topics
    ]
    docs = await asyncio.gather(
        *[asyncio.to_thread(ref.get) for ref in doc_refs],
        return_exceptions=True,
    )

    # 3. Process results
    empty_topics = []
    missing_topics = []
    for topic, ref, doc in zip(topics, doc_refs, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching {ref.path}: {doc}")
            empty_topics.append(topic)
            continue

        if not doc.exists:
            print(f"Topic document not found: {ref.path}")
            missing_topics.append(topic)
            continue

        data = doc.to_dict() or {}

        construct = data.get("construct")
        constructs.add(str(construct).strip() if construct else "Unspecified")

        all_competences.extend(as_list(data.get("competence")))
        all_important_notes.extend(as_list(data.get("important_note")))
        all_learning_outcomes.extend(as_list(data.get("learning_outcomes")))
        all_topic_scopes.extend(as_list(data.get("topic_scope")))

    if missing_topics:
        return (
            f"ERROR: Unknown topic(s): {missing_topics}. "
            "Ask the learner to choose topics from the topic list."
        )

    if empty_topics:
        return (
            f"ERROR: Could not load curriculum data for: {empty_topics}. "
            "Tell the learner these topics are unavailable and ask them to choose others."
        )

    if len(constructs) > 1 and not ALLOW_MIXED_CONSTRUCTS:
        return (
            f"ERROR: Topics cannot be integrated because they belong to different constructs: {sorted(constructs)}. "
            "Ask the learner to choose topics that share the same construct."
        )

    def join(items: list[str]) -> str:
        items = list(dict.fromkeys(items))
        return "; ".join(items) if items else "None specified"

    formatted_topics = ", ".join(topics)
    formatted_competences = join(all_competences)
    formatted_scopes = join(all_topic_scopes)
    formatted_outcomes = join(all_learning_outcomes)
    formatted_notes = join(all_important_notes)
    formatted_construct = " / ".join(sorted(constructs)) if constructs else "None specified"

    # ------------------------------------------------------------------
    # SECTION-SPECIFIC BLOCKS (kept separate for Section A and Section B)
    # ------------------------------------------------------------------
    if section == "A":
        section_label = "SECTION A (compulsory item)"
        section_block = """
    ==================================================
    SECTION A ITEM SPECIFICATION (THIS REQUEST)
    ==================================================
    Section A items in the real paper are compulsory. Each one is a SHORT, TIGHT scenario about ONE person, ONE farm or ONE garden, with a problem the learner must explain using biology.

    1. Story: 2 short paragraphs (or 1 paragraph plus 1 short paragraph), about 70 to 130 words in total. Paragraph 1 gives the setting and the problem. Paragraph 2 gives what was found or what happened next (a medical finding, a change after time, a surprising result).
    2. Clues: 3 to 5 separate biological clues sit inside the story. Each clue points to a DIFFERENT idea in the curriculum data. The story never names the idea. (Samples: "destroyed terminal buds and the outer layer of the stems" points to growth regions and protection; "the distance between the cornea and retina was shorter than expected" points to an eye defect; "pure breeding dominant red with pure breeding recessive white, all red" points to a genetic cross.)
    3. Tasks: ONE or TWO lettered parts. Each part has ONE ask. Part (a) may be split into (i) and (ii). At most three answers are asked in total. Part (a) usually asks the learner to explain or describe WHY or HOW something happened. Part (b) usually asks the learner to apply the ideas: explain a second event, advise, or explain to the person.
    4. Genetics: when the topic is inheritance, the Task line may open with "Using genetic diagrams, explain to the [character];" followed by (a) "why ..." and (b) "that ...". Use this only for inheritance topics.
    5. Depth: the answer to each part needs a chain of 3 to 5 biological points (cause, mechanism, result), not a one-word recall. A learner should need about 8 to 12 minutes of writing for the whole item. An item answerable with one or two sentences per part is TOO SHALLOW and must be rebuilt.
    6. Hidden link: the second part must depend on understanding the first part (the larvae destroy the growing points, then the plant branches when they are gone; a lens defect, then the reflex of the eyes).
    7. No table is used in Section A. No figure. No marks.
    """
        output_format_block = """
    ==================================================
    VERY IMPORTANT OUTPUT FORMAT (SECTION A)
    ==================================================
    Return PLAIN TEXT ONLY. Do NOT return JSON, curly brackets, LaTeX or code blocks. Do NOT include a marking guide, answers, explanations, notes, basis codes, marks, an item number, a title or the words "Section A".

    Write the two headings in bold exactly as shown. Leave a blank line after "**Item**", between paragraphs, after "**Task:**" and between every task part. Each lettered part and each (i) or (ii) sub-part is its own line. Do not indent.

    **Item**

    <Paragraph 1: the setting, the person or crop, and the problem. One to three short sentences.>

    <Paragraph 2: what was found or what happened next. One to three short sentences. If the character needs help, end with "He needs your help." or "She needs your help." or the same in a fitting form.>

    **Task:**

    Then use ONE of these shapes:

    S-A1 shape (two parts):
    (a) [Full command.]

    (b) [Full command.]

    S-A2 shape (part (a) has two answers):
    (a) (i) [Full command.]

    (ii) [Full command.]

    (b) [Full command.]

    S-A3 shape (inheritance topics only):
    Using genetic diagrams, explain to the [character];

    (a) [why ...]

    (b) [that ...]
    """
    else:
        section_label = "SECTION B (optional extended item)" + (f", Part {part_clean}" if part_clean else "")
        if part_clean == "I":
            part_hint = (
                    "Part I style (as items 4 and 5 of the real paper): environment and community scenarios, such as a swamp or wetland filled in by a factory, "
                    "or a village next to a National Park. Think of interactions among living things, human activities and their effects, populations, "
                    "conservation, and diseases linked to the environment."
                )
        elif part_clean == "II":
            part_hint = (
                    "Part II style (as items 6 and 7 of the real paper): a human health case, such as a young child with a diet-related condition and a blood group question, "
                    "or an adult whose lifestyle led to several linked conditions. Think of nutrition, blood, circulation, breathing, excretion, lifestyle disease and how to manage it."
                )
        else:
                part_hint = (
                    "Choose the part that fits the topics. Part I style: environment and community scenarios with ecology, populations, conservation or environmental disease. "
                    "Part II style: a human health case with nutrition, blood, circulation, breathing, excretion or lifestyle disease."
                )
        section_block = f"""
    ==================================================
    SECTION B ITEM SPECIFICATION (THIS REQUEST)
    ==================================================
    Section B items in the real paper are chosen by the learner (one from each part), so each is a FULLER case than Section A. {part_hint}

    1. Story: 2 or 3 paragraphs, about 120 to 220 words in total. Paragraph 1 gives the person, the place or the community and their way of life. Paragraph 2 gives the findings: symptoms, records, observations, what changed. Paragraph 3 (optional) gives a puzzle the character cannot explain (a mother who wonders why a hospital could not use the available blood).
    2. Clues: 5 to 8 separate biological clues sit inside the story, each pointing to a DIFFERENT idea in the curriculum data. In health cases, every symptom and habit is a clue (slow healing, reddish hair, scaly skin, staying indoors until the day is warm, a small volume of yellow urine, weak bones, a blood group). The story NEVER names the disease, the deficiency, the process or the structure. The learner must work out the diagnosis or the effect from the clues.
    3. Optional table: ONE table (Table 1) may be used when the topic is about populations or measured data (for example the numbers of three animal types in two years). Use markdown table syntax with a header row, a separator row and 2 to 4 data rows, with the unit or year in the header. Add a short line under the table giving a hidden condition (for example "The animals live naturally without any artificial control of their numbers and there is no migration"). The table must contain at least one increase and one decrease so that the learner must interpret trends and link them. Never add totals, percentages or comments that do the learner's work.
    4. Tasks: TWO lettered parts, (a) and (b). Part (a) may have (i) and (ii) sub-parts. Together, the tasks ask for 3 to 4 separate answers. Verbs: Explain, Suggest, Advise, Describe, "Explain to [character] why ...". Part (a) asks the learner to explain causes, effects or observations. Part (b) asks the learner to apply: suggest, advise or explain measures, the importance of an action, or a reason to a character.
    5. Depth: each answer needs a chain of 4 to 6 biological points, linked to the clues. The whole item should need about 20 to 25 minutes of writing. An item with fewer than 5 clues or answers that need only recall is TOO SHALLOW and must be rebuilt.
    6. Hidden condition: at least one condition changes the answer (blood group A given to a person of group B; no migration and no artificial control of numbers; a person who smokes and sits for long hours; a village without pit latrines near water used for washing and swimming).
    7. Real-life action: at least one part must ask the learner to advise or suggest what people can do (diet, hygiene, conservation, lifestyle, treatment-free measures), so that the answer is a recommendation based on the biology.
    8. No figure. No marks.
    """
        output_format_block = """
    ==================================================
    VERY IMPORTANT OUTPUT FORMAT (SECTION B)
    ==================================================
    Return PLAIN TEXT ONLY. Do NOT return JSON, curly brackets, LaTeX or code blocks. Do NOT include a marking guide, answers, explanations, notes, basis codes, marks, an item number, a title or the words "Section B" or "Part I/II".

    Write the two headings in bold exactly as shown. Leave a blank line after "**Item**", between paragraphs, before and after a table, after "**Task:**" and between every task part. Each lettered part and each (i) or (ii) sub-part is its own line. Do not indent.

    **Item**

    <Paragraph 1: the person, community or place and their way of life.>

    <Paragraph 2: the findings, clues and changes. If a table is used, introduce it by name ("as shown in Table 1") and place it here.>

    <Optional line under the table: the hidden condition.>

    <Optional paragraph 3: the puzzle or question the character cannot explain, in everyday words.>

    **Task:**

    Then use ONE of these shapes:

    S-B1 shape (two parts):
    (a) [Full command.]

    (b) [Full command.]

    S-B2 shape (part (a) has two answers):
    (a) [Explain the observations from / the causes of ...;]

    (i) [Full phrase.]

    (ii) [Full phrase.]

    (b) [Full command.]

    S-B3 shape (two commands in (a) and (b), where (b) is addressed to a character):
    (a) [Full command.]

    (b) Explain to [character] why [event].
    """

    return ORDINARY_BIOLOGY.substitute(
        output_format_block=output_format_block,
        formatted_construct=formatted_construct,
        formatted_outcomes=formatted_outcomes,
        formatted_scopes=formatted_scopes,
        formatted_topics=formatted_topics,
        formatted_competences=formatted_competences,
        formatted_notes=formatted_notes,
        section_block=section_block,
        section_label=section_label
    )

