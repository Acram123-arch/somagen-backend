from ..services.session import db
import asyncio
import textwrap
import math
from ..prompts import load_prompt
# Load prompts
PHYSICS_PROMPT = load_prompt('physics')
BIOLOGY_PROMPT = load_prompt('biology')
MATHEMATICS_PROMPT = load_prompt('mathematics')
CHEMISTRY_PROMPT = load_prompt('chemistry')
MATHEMATICS_TWO_PROMPT = load_prompt('mathematics_2')
ECONOMICS_ONE = load_prompt('economics_1')
ECONOMICS_TWO = load_prompt('economics_2')

# agent/generate_item_tool.py
def show_generate_item_tool() -> dict:
    """Shows the Generate Item panel so the learner can pick topics and a focus area.

    Call this whenever the learner asks for questions, a quiz, a test or practice
    items. Never write the questions yourself. Takes no arguments: the panel
    collects the topics and focus from the learner itself.
    """
    return {"status": "panel_shown"}

# PHYSICS TOOL
async def instructions_for_question_generation_for_physics(topics: list[str], subject: str = "physics") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()

    # 1. Create document references first
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(topic)
        for topic in topics
    ]

    # 2. Wrap the synchronous .get methods in async threads
    tasks = [
        asyncio.to_thread(doc_ref.get)
        for doc_ref in doc_refs
    ]

    # 3. Execute all database calls simultaneously
    docs = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Process the resolved documents alongside their original topic names
    for topic, doc in zip(topics, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching document for topic '{topic}': {doc}")
            continue

        if doc.exists:
            data = doc.to_dict()

            # Validate and collect assessment objective
            objective = data.get("assessment_objective")
            if objective is not None:
                assessment_objectives.add(str(objective))
            else:
                assessment_objectives.add("Unspecified")

            def extract_field(field_name, accumulator):
                field_data = data.get(field_name, [])
                if isinstance(field_data, list):
                    accumulator.extend([str(item) for item in field_data])
                elif field_data:
                    accumulator.append(str(field_data))

            extract_field("competencies", all_competencies)
            extract_field("topic_scope", all_topic_scopes)
            extract_field("learning_outcomes", all_learning_outcomes)
            extract_field("import_note", all_import_notes)

        else:
            print(f"Document does not exist for topic: {topic}")

    # Enforce that all selected topics share the same assessment objective
    if len(assessment_objectives) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they have differing assessment objectives: {list(assessment_objectives)}. "
            "Ask the learner to choose topics that share the same assessment objective."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"

    return PHYSICS_PROMPT.substitute(
        formatted_competencies=formatted_competencies,
        formatted_notes=formatted_notes,
        formatted_objective=formatted_objective,
        formatted_outcomes=formatted_outcomes,
        formatted_scopes=formatted_scopes,
        formatted_topics=formatted_topics
    )

async def instructions_for_question_generation_for_biology(topics: list[str], subject: str = "biology") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()

    # 1. Create document references
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(topic)
        for topic in topics
    ]

    # 2. Wrap the synchronous .get methods in async threads
    tasks = [
        asyncio.to_thread(doc_ref.get)
        for doc_ref in doc_refs
    ]

    # 3. Execute all database calls simultaneously
    docs = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Process the resolved documents alongside their original topic names
    for topic, doc in zip(topics, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching document for topic '{topic}': {doc}")
            continue

        if doc.exists:
            data = doc.to_dict()

            # Validate and collect assessment objective
            objective = data.get("assessment_objective")
            if objective is not None:
                assessment_objectives.add(str(objective))
            else:
                assessment_objectives.add("Unspecified")

            def extract_field(field_name, accumulator):
                field_data = data.get(field_name, [])
                if isinstance(field_data, list):
                    accumulator.extend([str(item) for item in field_data])
                elif field_data:
                    accumulator.append(str(field_data))

            extract_field("competencies", all_competencies)
            extract_field("topic_scope", all_topic_scopes)
            extract_field("learning_outcomes", all_learning_outcomes)
            extract_field("import_note", all_import_notes)

        else:
            print(f"Document does not exist for topic: {topic}")

    # Enforce that all selected topics share the same assessment objective
    if len(assessment_objectives) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they have differing assessment objectives: {list(assessment_objectives)}. "
            "Ask the learner to choose topics that share the same assessment objective."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"

    return BIOLOGY_PROMPT.substitute(
        formatted_competencies=formatted_competencies,
        formatted_notes=formatted_notes,
        formatted_objective=formatted_objective,
        formatted_outcomes=formatted_outcomes,
        formatted_scopes=formatted_scopes,
        formatted_topics=formatted_topics
    )
#---------------------A'LEVEL MATHEMATICS QUESTION GENERATION TOOL ----------------------------------------


async def instructions_for_question_generation_for_mathematics(topics: list[str], subject: str = "mathematics", allow_place_names: bool = True,) -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()
    loaded_topics = []

    # 1. Create document references
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(topic)
        for topic in topics
    ]

    # 2. Wrap the synchronous .get methods in async threads
    tasks = [asyncio.to_thread(doc_ref.get) for doc_ref in doc_refs]

    # 3. Execute all database calls simultaneously
    docs = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Process the resolved documents alongside their original topic names
    for topic, doc in zip(topics, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching document for topic '{topic}': {doc}")
            continue

        if doc.exists:
            data = doc.to_dict()
            loaded_topics.append(topic)

            objective = data.get("assessment_objective")
            if objective is not None:
                assessment_objectives.add(str(objective))
            else:
                assessment_objectives.add("Unspecified")

            def extract_field(field_name, accumulator):
                field_data = data.get(field_name, [])
                if isinstance(field_data, list):
                    accumulator.extend([str(item) for item in field_data])
                elif field_data:
                    accumulator.append(str(field_data))

            extract_field("competencies", all_competencies)
            extract_field("topic_scope", all_topic_scopes)
            extract_field("learning_outcomes", all_learning_outcomes)
            extract_field("import_note", all_import_notes)
        else:
            print(f"Document does not exist for topic: {topic}")

    if not loaded_topics:
        return (
            "ERROR: None of the selected topics could be found. "
            "Ask the learner to choose at least one valid topic."
        )

    if len(assessment_objectives) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they have differing assessment objectives: {list(assessment_objectives)}. "
            "Ask the learner to choose topics that share the same assessment objective."
        )

    # Topic coverage: one topic -> exactly 3 paragraphs of 2 demands each inside it;
    # several topics -> about two thirds of them, minimum 2, maximum 4.
    n_topics = len(loaded_topics)
    if n_topics == 1:
        topics_to_assess = 1
    else:
        topics_to_assess = min(4, max(2, math.ceil(n_topics * 2 / 3)))

    if topics_to_assess == 1:
        topic_mode_instruction = (
            "**SINGLE-TOPIC MODE:** Only ONE topic was selected. Build the item entirely inside that topic. "
            "After the introduction, write EXACTLY THREE body paragraphs with EXACTLY TWO linked demands each "
            "(this overrides the 'two or three demands' of the DEPTH RULE). "
            "Before writing, silently list at least SIX different sub-skills from the Learning Outcomes, Topic Scope and "
            "Competencies above and assign two to each paragraph. Never use a sub-skill twice. "
            "If the data holds fewer than six sub-skills, you may reuse an outcome ONLY in a clearly different form "
            "(a different technique, a different type of constraint or a different kind of answer), never as the same "
            "calculation with new numbers. "
            "Give each paragraph a DIFFERENT real-world sub-context inside the introduction's setting (for example a path, "
            "a roof and a pipeline) so that the three paragraphs do not feel alike. "
            "Never leave the topic and never import a skill from outside the curriculum data."
        )
    else:
        topic_mode_instruction = (
            f"**MULTI-TOPIC MODE:** {n_topics} topics were selected. Choose exactly {topics_to_assess} DIFFERENT topics "
            f"from the selection (about two thirds of the selected topics). After the introduction, write exactly "
            f"{topics_to_assess} paragraphs, ONE paragraph per chosen topic, each assessing a different concept. "
            "NEVER assess more than 4 topics in one item, even if more topics were selected. "
            "Stay inside the curriculum data. Do not cross-cut into topics that were not selected."
        )

    if allow_place_names:
        naming_rule = (
            "Do NOT use personal names. Do NOT name companies, schools, hospitals, markets or other institutions. "
            "You MAY name ONE real Ugandan district or town (for example Masaka, Mityana, Wakiso, Mukono, Luwero, Kampala) "
            "in the introduction only, and use it purely as a setting. Never attach tribe, religion, politics or a "
            "prominent person to it. Refer to actors by role (a farmer, an engineer, a cooperative, a town council)."
        )
    else:
        naming_rule = (
            "Do NOT use personal names, and do NOT name institutions, companies, towns, districts or prominent people. "
            "Refer to actors by role and use generic locations only (a trading centre, a district, a town)."
        )

    formatted_topics = ", ".join(loaded_topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"

    
    return MATHEMATICS_PROMPT.substitute(
        formatted_topics=formatted_topics,
        formatted_competencies=formatted_competencies,
        formatted_scopes=formatted_scopes,
        formatted_outcomes=formatted_outcomes,
        formatted_notes=formatted_notes,
        formatted_objective=formatted_objective,
        topic_mode_instruction=topic_mode_instruction,
        naming_rule=naming_rule,
    )
        
        
    
#---------------------A'LEVEL CHEMISTRY QUESTION GENERATION TOOL ----------------------------------------

async def instructions_for_question_generation_for_chemistry(topics: list[str], subject: str = "chemistry") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()

    # 1. Create document references
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(topic)
        for topic in topics
    ]

    # 2. Wrap the synchronous .get methods in async threads
    tasks = [
        asyncio.to_thread(doc_ref.get)
        for doc_ref in doc_refs
    ]

    # 3. Execute all database calls simultaneously
    docs = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Process the resolved documents alongside their original topic names
    for topic, doc in zip(topics, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching document for topic '{topic}': {doc}")
            continue

        if doc.exists:
            data = doc.to_dict()

            # Validate and collect assessment objective
            objective = data.get("assessment_objective")
            if objective is not None:
                assessment_objectives.add(str(objective))
            else:
                assessment_objectives.add("Unspecified")

            def extract_field(field_name, accumulator):
                field_data = data.get(field_name, [])
                if isinstance(field_data, list):
                    accumulator.extend([str(item) for item in field_data])
                elif field_data:
                    accumulator.append(str(field_data))

            extract_field("competencies", all_competencies)
            extract_field("topic_scope", all_topic_scopes)
            extract_field("learning_outcomes", all_learning_outcomes)
            extract_field("import_note", all_import_notes)

        else:
            print(f"Document does not exist for topic: {topic}")

    # Enforce that all selected topics share the same assessment objective
    if len(assessment_objectives) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they have differing assessment objectives: {list(assessment_objectives)}. "
            "Ask the learner to choose topics that share the same assessment objective."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"

    return CHEMISTRY_PROMPT.substitute(
        formatted_topics=formatted_topics,
        formatted_competencies=formatted_competencies,
        formatted_scopes=formatted_scopes,
        formatted_outcomes=formatted_outcomes,
        formatted_notes=formatted_notes,
        formatted_objective=formatted_objective
    )


# ---------------------------- A LEVEL MATHEMATICS 2 QUESTION GENERATION TOOL ----------------------------------------


async def instructions_for_question_generation_for_mathematics_2(topics: list[str], subject: str = "mathematics_2") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()

    # 1. Create document references
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(topic)
        for topic in topics
    ]

    # 2. Wrap the synchronous .get methods in async threads
    tasks = [
        asyncio.to_thread(doc_ref.get)
        for doc_ref in doc_refs
    ]

    # 3. Execute all database calls simultaneously
    docs = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Process the resolved documents alongside their original topic names
    for topic, doc in zip(topics, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching document for topic '{topic}': {doc}")
            continue

        if doc.exists:
            data = doc.to_dict()

            # Validate and collect assessment objective
            objective = data.get("assessment_objective")
            if objective is not None:
                assessment_objectives.add(str(objective))
            else:
                assessment_objectives.add("Unspecified")

            def extract_field(field_name, accumulator):
                field_data = data.get(field_name, [])
                if isinstance(field_data, list):
                    accumulator.extend([str(item) for item in field_data])
                elif field_data:
                    accumulator.append(str(field_data))

            extract_field("competencies", all_competencies)
            extract_field("topic_scope", all_topic_scopes)
            extract_field("learning_outcomes", all_learning_outcomes)
            extract_field("import_note", all_import_notes)

        else:
            print(f"Document does not exist for topic: {topic}")

    # Enforce that all selected topics share the same assessment objective
    if len(assessment_objectives) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they have differing assessment objectives: {list(assessment_objectives)}. "
            "Ask the learner to choose topics that share the same assessment objective."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"

    return MATHEMATICS_TWO_PROMPT.substitute(
        formatted_topics=formatted_topics,
        formatted_competencies=formatted_competencies,
        formatted_scopes=formatted_scopes,
        formatted_outcomes=formatted_outcomes,
        formatted_notes=formatted_notes,
        formatted_objective=formatted_objective
    )




async def instructions_for_question_generation_for_economics_p1(topics: list[str], subject: str = "economics_p1") -> str:
    # ---------------------------------------------------------------------------
    # SECTION CONFIGURATION
    # Plain strings (not f-strings) so curly brackets are safe.
    # ---------------------------------------------------------------------------

    SECTION_CONFIG = {
        "A": {
            "task_layout": """\
    Task layout (SECTION A): write "Task:" followed directly by (a) and (b). Do NOT write a lead-in line. Each task is a complete sentence that starts with a capital letter (for example "(a) Evaluate the business and propose ...").""",
            "task_a_templates": """\
    Task (a) must follow ONE of these templates (fill in the brackets only; vary your choice):
        1. Evaluate the [business / sector / situation] and propose to the [authority / characters] the strategies for addressing their [concerns].
        2. Examine [character]'s [plan / situation] and advise [him / her / them] on measures [he / she / they] should take to achieve [his / her / their] goal.
        3. Examine the situation in [setting] to formulate strategies that can be taken to address the [concerns].
        4. Formulate strategies to reduce the [challenges] experienced in [setting].
        5. Assess the [characters'] concerns and propose measures that can be adopted to solve their [challenges].
        6. Analyse the [conditions / trend] in [setting] and recommend [policy measures / actions] to [the characters].""",
            "task_b_templates": """\
    Task (b) must follow ONE of these templates (fill in the brackets only; vary your choice, and always anchor it to the SECOND scenario or the second part of the topic scope):
        1. Assess the trend of [character]'s [business / activity] and advise [him / her] on the measures [he / she] can adopt to solve [his / her] challenge.
        2. Based on the market structure in the scenario, use illustrations to guide the firms how to determine output, price and profits. (Use only where the curriculum data covers market structures and the scenario describes a market condition without naming it.)
        3. Assess the situation in [organisation / firm] and guide the [workers / managers / characters] how to respond to the [plan / decision / development].
        4. Assess the [characters'] concerns and propose measures that can be adopted to solve their challenges.
        5. Use the knowledge acquired in economics to guide [characters] on how to [achieve their goal / respond to the change] in [setting].
        6. Evaluate the likely effects of the [development / decision] on the [characters] and recommend how they should respond.""",
            "task_format": """\
    **Task:**

    (a) <Exactly one Section A task (a) template, filled in with the same character labels used in the narrative. Starts with a capital letter.>

    (b) <Exactly one Section A task (b) template, filled in with the same character labels used in the narrative. Starts with a capital letter.>""",
        },
        "B": {
            "task_layout": """\
    Task layout (SECTION B): write "Task:" followed by the lead-in line exactly as "Use the knowledge acquired from your economics study to;" and then (a) and (b). The lead-in line is MANDATORY in Section B. Each task continues that sentence, so it starts with a lower-case verb (for example "(a) formulate strategies to ..."). Do not capitalise the first word of (a) or (b).""",
            "task_a_templates": """\
    Task (a) must follow ONE of these templates (fill in the brackets only; vary your choice; every template starts in lower case because it continues the lead-in line):
        1. formulate strategies to reduce the [challenges] experienced in [setting].
        2. examine the situation in [setting] to formulate strategies that can be taken to address the [concerns].
        3. assess the [characters'] concerns and propose measures that can be adopted to solve their [challenges].
        4. analyse the [conditions / trend] in [setting] and recommend [policy measures / actions] that can be taken to address the [concerns].""",
            "task_b_templates": """\
    Task (b) must follow ONE of these templates (fill in the brackets only; vary your choice, and always anchor it to the SECOND scenario or the second part of the topic scope; every template starts in lower case because it continues the lead-in line):
        1. assess the situation in [organisation / firm] and guide [workers / managers / characters] how to respond to the [plan / decision / development].
        2. assess the [characters'] concerns and propose measures that can be adopted to solve their [challenges].
        3. evaluate the likely effects of the [development / decision] on the [characters] and recommend how they should respond.
        4. guide [characters] on how to [achieve their goal / respond to the change] in [setting].""",
            "task_format": """\
    **Task:**

    Use the knowledge acquired from your economics study to;

    (a) <Exactly one Section B task (a) template, filled in with the same character labels used in the narrative. Starts with a lower-case verb.>

    (b) <Exactly one Section B task (b) template, filled in with the same character labels used in the narrative. Starts with a lower-case verb.>""",
        },
    }


    SECTION_CONFIG = {
        key: {k: textwrap.dedent(v) for k, v in cfg.items()}
        for key, cfg in SECTION_CONFIG.items()
    }

    SAMPLE_ITEMS = """\
    --- SAMPLE ITEM A (Section A style: two scenarios, two topics) ---

    **Item**
    Motor cycle (boda-boda) industry is the primary mode of transport for both rural and urban communities in Uganda. The industry employs about 1.2 million youth in Uganda. Many youth have joined the boda-boda business because it operates freely with minimal restrictions from government. The Local Authority in your district is concerned that if the boda-boda business is not controlled, it will negatively affect the people.

    Meanwhile, Jja who owns a medium size wheat mill, produces and sells wheat flour to neighbouring households and shops in the area. The demand for the wheat flour has overtime increased from 3 to 5 tonnes per day due to its high quality. This has made it easy for him to increase the price per kilogram from shillings 4500 to shillings 6800. Despite the increase in price, the demand for the wheat flour is also increasing. Jja is concerned about meeting the increasing demand for his product.

    **Task:**

    (a) Evaluate the business and propose to the Local Authorities the strategies for addressing their concerns.

    (b) Assess the trend of Jja's business and advise him on the measures he can adopt to solve his challenge.

    Hidden work: the first scenario points to the need for government regulation and its tools; the second shows a rise in both price and quantity demanded, which the student must interpret and then link to expansion of production capacity.

    --- SAMPLE ITEM B (Section A style: two scenarios, two topics) ---

    **Item**
    Bega, a farmer in Kayunda District, grows maize and beans for home consumption on two acres of land. Most of the work on Bega's farm is done by his family members using simple tools like pangas and hoes. However, due to the increasing cost of living, Bega is planning to expand his production and sell part of his output to meet his family needs but is uncertain of how to achieve it.

    In the same district, demand for essential commodities has increased and consequently led to establishment of highly competing firms. The firms persuasively attract customers through branding, product differentiation and promotional strategies. However, the firms speculate that this competition is likely to have an impact on price and their profit levels. Some of the firms are uncertain of the quantity of output to produce, and the price at which to sell their products in order to maximise profits in the long run.

    **Task:**

    (a) Examine Bega's plan and advise him on measures he should take to achieve his goal.

    (b) Based on the market structure in the scenario, use illustrations to guide the firms how to determine output, price and profits.

    Hidden work: the first scenario points to the shift from subsistence to commercial farming and the factors of production and measures that support it; the second describes a market structure without naming it, and the student must identify it and illustrate output, price and profit determination.

    --- SAMPLE ITEM C (Section B style: two scenarios, tasks introduced by a lead-in line) ---

    **Item**
    Mpala City is experiencing rapid population growth due to high birth rates and increased rural urban migration. The Mpala City Authority (MCA) has expressed concern about the impact of this population trend on the social infrastructure especially inadequate water, electricity supply, housing, and high cost of food. MCA is seeking for interventions to reduce these challenges.

    The high cost of living in Mpala City has forced workers of the Mercy Textile factory to constantly demand for higher wages. Due to the rising labour costs, management of the textile is planning to instal modern factory machinery to reduce on the number of workers it currently employs. This has got workers worried and are seeking guidance to respond to the management's plan.

    **Task:**

    Use the knowledge acquired from your economics study to;

    (a) formulate strategies to reduce the challenges experienced in Mpala City.

    (b) assess the situation in Mercy Textiles factory and guide workers how to respond to the management's plan.

    Hidden work: the first scenario calls for population and urban planning policies; the second describes wage pressure and a switch to capital-intensive production, whose effects on employment the student must assess and respond to."""
    SAMPLE_ITEMS = textwrap.dedent(SAMPLE_ITEMS)

    def _normalise_section(raw) -> str:
        """Return 'A', 'B' or 'Unspecified' from values like 'A', 'Section B', 'section a'."""
        if raw is None:
            return "Unspecified"
        value = str(raw).strip().upper().replace("SECTION", "").strip(" :-_.")
        return value if value in SECTION_CONFIG else "Unspecified"


    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()
    sections = set()

    # 1. Create document references first
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(topic)
        for topic in topics
    ]

    # 2. Wrap the synchronous .get methods in async threads
    tasks = [
        asyncio.to_thread(doc_ref.get)
        for doc_ref in doc_refs
    ]

    # 3. Execute all database calls simultaneously
    docs = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Process the resolved documents alongside their original topic names
    for topic, doc in zip(topics, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching document for topic '{topic}': {doc}")
            continue

        if doc.exists:
            data = doc.to_dict()

            # Validate and collect assessment objective
            objective = data.get("assessment_objective")
            if objective is not None:
                assessment_objectives.add(str(objective))
            else:
                assessment_objectives.add("Unspecified")

            # Validate and collect section
            sections.add(_normalise_section(data.get("section")))

            def extract_field(field_name, accumulator):
                field_data = data.get(field_name, [])
                if isinstance(field_data, list):
                    accumulator.extend([str(item) for item in field_data])
                elif field_data:
                    accumulator.append(str(field_data))

            extract_field("competencies", all_competencies)
            extract_field("topic_scope", all_topic_scopes)
            extract_field("learning_outcomes", all_learning_outcomes)
            extract_field("import_note", all_import_notes)

        else:
            print(f"Document does not exist for topic: {topic}")

    # Enforce that all selected topics share the same assessment objective
    if len(assessment_objectives) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they have differing assessment objectives: {list(assessment_objectives)}. "
            "Ask the learner to choose topics that share the same assessment objective."
        )

    # Enforce that all selected topics belong to the same section
    if len(sections) > 1:
        readable = sorted("Section " + s if s != "Unspecified" else s for s in sections)
        return (
            f"ERROR: Topics cannot be integrated because they belong to different sections: {readable}. "
            "Ask the learner to choose topics that are in the same section."
        )

    # Resolve the section (fall back to Section A if no section is set on the topic documents)
    section_key = sections.pop() if sections else "Unspecified"
    if section_key == "Unspecified":
        print(f"No valid 'section' field found for topics {topics}; defaulting to Section A.")
        section_key = "A"
    section = SECTION_CONFIG[section_key]

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"

    return ECONOMICS_ONE.substitute(
        formatted_topics=formatted_topics,
        formatted_competencies=formatted_competencies,
        formatted_scopes=formatted_scopes,
        formatted_outcomes=formatted_outcomes,
        formatted_notes=formatted_notes,
        formatted_objective=formatted_objective,
        section=section,
        SAMPLE_ITEMS=SAMPLE_ITEMS
    )



async def instructions_for_question_generation_for_economics_p2(topics: list[str], subject: str = "economics_p2") -> str:
    # ---------------------------------------------------------------------------
    # SECTION CONFIGURATION (only the item shape and task instructions vary)
    # Plain strings (not f-strings) so curly brackets are safe.
    # ---------------------------------------------------------------------------
    SECTION_CONFIG = {
        "A": {
            "shape_rule": """\
            ITEM SHAPE FOR THIS SECTION (SECTION A): either shape is allowed. Use the single-scenario shape (one task) or the two-scenario shape (tasks (a) and (b)), whichever fits the topics and the curriculum data. One numerical task is allowed only where the curriculum data supports it.""",
            "task_layout": """\
            Task layout (SECTION A): write "**Task:**" followed by the task(s). A single-scenario item has one unlabelled task. A two-scenario item has (a) and (b). Optionally, introduce a two-task item with "Use the knowledge acquired from your economics study to;" and continue each task in lower case. Do not mix both styles within one item.""",
            "single_templates": """\
            Single task (single-scenario item) must follow ONE of these templates:
                1. Analyse the trend of [the sector / the economy / the activity] in the scenario and advise on the strategies that can be adopted to [achieve the stated purpose].
                2. Evaluate the [situation / performance] of [the sector / institution] in the scenario and recommend the measures that can be adopted to [achieve the stated purpose].
                3. Assess the [challenges] faced by [the characters] in the scenario and propose the measures that can be adopted to address them.""",
            "task_a_templates": """\
            Task (a) in a two-scenario item must follow ONE of these templates (fill in the brackets only; vary your choice):
                1. Propose measures that can help [the institution] to address the concerns of [the other institution / characters].
                2. Examine the situation of [the groups / sectors] in the scenario and suggest the measures that can be adopted to solve the challenges.
                3. Recommend the measures that can be adopted to enable [the institution] to achieve its goal.
                4. Analyse the [trend / situation] in the scenario and advise [the characters] on the strategies that can be adopted to [achieve the stated purpose].
                5. Formulate strategies that [the characters / institution] can adopt to address the [challenges] in the scenario.""",
            "task_b_templates": """\
            Task (b) in a two-scenario item must follow ONE of these templates (fill in the brackets only; vary your choice; it must be anchored to the SECOND scenario and must not repeat (a)):
                1. Evaluate and advise the [policy makers / characters] on the strategies that can be adopted to address the concerns of [the stated problem in the second scenario].
                2. Recommend to [the institution] the measures it can adopt to solve the challenges.
                3. Assess the [situation / concerns] of [the characters] and propose the measures that can be adopted to solve their challenges.
                4. Calculate the amount of [taxes / the aggregate or value] [the character] should [pay / obtain] for [the stated purpose]. (ONLY where the curriculum data supports a numerical task, with all rates and rules embedded in the narrative.)
                5. Advise [the characters / institution] on the policy options that can be adopted to [achieve the stated purpose], explaining the likely effect of each option.""",
            "task_format": """\
            **Task:**

            (Optional lead-in line for two-task items: Use the knowledge acquired from your economics study to;)

            <Single-scenario item: exactly one task, from the single-task templates, using the same labels as the narrative.>

            <Two-scenario item: (a) exactly one task (a) template and (b) exactly one task (b) template, using the same labels as the narrative.>""",
        },
        "B": {
            "shape_rule": """\
            ITEM SHAPE FOR THIS SECTION (SECTION B): use the TWO-SCENARIO shape ONLY, with tasks (a) and (b) and the closing sentence that places the student in the situation. Do NOT write a single-scenario item. Do NOT include a numerical task and do not use "Calculate" in this section.""",
            "task_layout": """\
            Task layout (SECTION B): write "**Task:**" followed by (a) and (b). Optionally, introduce the two tasks with "Use the knowledge acquired from your economics study to;" and continue each task in lower case. Do not mix both styles within one item. There is no single unlabelled task in this section.""",
            "single_templates": "",
            "task_a_templates": """\
            Task (a) must follow ONE of these templates (fill in the brackets only; vary your choice):
                1. Propose measures that can help [the institution] to address the concerns of [the other institution / characters].
                2. Examine the situation of [the groups / sectors] in the scenario and suggest the measures that can be adopted to solve the challenges.
                3. Recommend the measures that can be adopted to enable [the institution] to achieve its goal.
                4. Analyse the [trend / situation] in the scenario and advise [the characters] on the strategies that can be adopted to [achieve the stated purpose].
                5. Formulate strategies that [the characters / institution] can adopt to address the [challenges] in the scenario.""",
            "task_b_templates": """\
            Task (b) must follow ONE of these templates (fill in the brackets only; vary your choice; it must be anchored to the SECOND scenario and must not repeat (a)):
                1. Evaluate and advise the [policy makers / characters] on the strategies that can be adopted to address the concerns of [the stated problem in the second scenario].
                2. Recommend to [the institution] the measures it can adopt to solve the challenges.
                3. Assess the [situation / concerns] of [the characters] and propose the measures that can be adopted to solve their challenges.
                4. Advise [the characters / institution] on the policy options that can be adopted to [achieve the stated purpose], explaining the likely effect of each option.""",
            "task_format": """\
            **Task:**

            (Optional lead-in line: Use the knowledge acquired from your economics study to;)

            (a) <Exactly one task (a) template, using the same labels as the narrative.>

            (b) <Exactly one task (b) template, using the same labels as the narrative.>""",
        },
    }
    SECTION_CONFIG = {
        key: {k: textwrap.dedent(v) for k, v in cfg.items()}
        for key, cfg in SECTION_CONFIG.items()
    }

    def _normalise_section(raw) -> str:
        """Return 'A', 'B' or 'Unspecified' from values like 'A', 'Section B', 'section a'."""
        if raw is None:
            return "Unspecified"
        value = str(raw).strip().upper().replace("SECTION", "").strip(" :-_.")
        return value if value in SECTION_CONFIG else "Unspecified"

    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()
    sections = set()

    # 1. Create document references first
    doc_refs = [
        db.collection("subjects").document(subject).collection("topics").document(topic)
        for topic in topics
    ]

    # 2. Wrap the synchronous .get methods in async threads
    tasks = [
        asyncio.to_thread(doc_ref.get)
        for doc_ref in doc_refs
    ]

    # 3. Execute all database calls simultaneously
    docs = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Process the resolved documents alongside their original topic names
    for topic, doc in zip(topics, docs):
        if isinstance(doc, Exception):
            print(f"Error fetching document for topic '{topic}': {doc}")
            continue

        if doc.exists:
            data = doc.to_dict()

            # Validate and collect assessment objective
            objective = data.get("assessment_objective")
            if objective is not None:
                assessment_objectives.add(str(objective))
            else:
                assessment_objectives.add("Unspecified")

            # Validate and collect section
            sections.add(_normalise_section(data.get("section")))

            def extract_field(field_name, accumulator):
                field_data = data.get(field_name, [])
                if isinstance(field_data, list):
                    accumulator.extend([str(item) for item in field_data])
                elif field_data:
                    accumulator.append(str(field_data))

            extract_field("competencies", all_competencies)
            extract_field("topic_scope", all_topic_scopes)
            extract_field("learning_outcomes", all_learning_outcomes)
            extract_field("import_note", all_import_notes)

        else:
            print(f"Document does not exist for topic: {topic}")

    # Enforce that all selected topics share the same assessment objective
    if len(assessment_objectives) > 1:
        return (
            f"ERROR: Topics cannot be integrated because they have differing assessment objectives: {list(assessment_objectives)}. "
            "Ask the learner to choose topics that share the same assessment objective."
        )

    # Enforce that all selected topics belong to the same section
    if len(sections) > 1:
        readable = sorted("Section " + s if s != "Unspecified" else s for s in sections)
        return (
            f"ERROR: Topics cannot be integrated because they belong to different sections: {readable}. "
            "Ask the learner to choose topics that are in the same section."
        )

    # Resolve the section (fall back to Section A if no section is set on the topic documents)
    section_key = sections.pop() if sections else "Unspecified"
    if section_key == "Unspecified":
        print(f"No valid 'section' field found for topics {topics}; defaulting to Section A.")
        section_key = "A"
    section = SECTION_CONFIG[section_key]

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"

    return ECONOMICS_TWO.substitute(
        formatted_topics=formatted_topics,
        formatted_competencies=formatted_competencies,
        formatted_scopes=formatted_scopes,
        formatted_outcomes=formatted_outcomes,
        formatted_notes=formatted_notes,
        formatted_objective=formatted_objective,
        section=section
    )