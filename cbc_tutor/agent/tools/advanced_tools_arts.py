from ..services.session import db
import asyncio
from ..prompts import load_prompt

# load item prompts
ISLAM_2 = load_prompt('islam_2')
ISLAM_1 = load_prompt('islam_1')
ADVANCED_HIST_1 = load_prompt('advanced_history_1')
ADVANCED_HIST_2 = load_prompt('advanced_history_2')
ENTREPRENEURSHIP_1 = load_prompt('entrepreneurship_1')

async def instructions_for_question_generation_for_islam_2(topics: list[str], subject: str = "islam_2") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()
    constructs = set()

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
                assessment_objectives.add(str(objective).strip())
            else:
                assessment_objectives.add("Unspecified")

            # Validate and collect construct (string field)
            construct = data.get("construct")
            if construct is not None and str(construct).strip():
                constructs.add(str(construct).strip())
            else:
                constructs.add("Unspecified")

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

    # Enforce that all selected topics share the same assessment objective AND the same construct
    integration_errors = []
    if len(assessment_objectives) > 1:
        integration_errors.append(
            f"differing assessment objectives: {sorted(assessment_objectives)}"
        )
    if len(constructs) > 1:
        integration_errors.append(
            f"differing constructs: {sorted(constructs)}"
        )

    if integration_errors:
        return (
            "ERROR: Topics cannot be integrated because they have "
            + " and ".join(integration_errors)
            + ". Ask the learner to choose topics that share the same assessment objective "
            "and fall in the same construct."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"
    formatted_construct = constructs.pop() if constructs else "None specified"

    return ISLAM_2.substitute(
        formatted_notes=formatted_notes,
        formatted_topics=formatted_topics,
        formatted_competencies=formatted_competencies,
        formatted_outcomes=formatted_outcomes,
        formatted_objective=formatted_objective,
        formatted_construct= formatted_construct,
        formatted_scopes=formatted_scopes
    )

async def instructions_for_question_generation_for_islam_1(topics: list[str], subject: str = "islam_1") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()
    constructs = set()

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
                assessment_objectives.add(str(objective).strip())
            else:
                assessment_objectives.add("Unspecified")

            # Validate and collect construct (string field)
            construct = data.get("construct")
            if construct is not None and str(construct).strip():
                constructs.add(str(construct).strip())
            else:
                constructs.add("Unspecified")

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

    # Enforce that all selected topics share the same assessment objective AND the same construct
    integration_errors = []
    if len(assessment_objectives) > 1:
        integration_errors.append(
            f"differing assessment objectives: {sorted(assessment_objectives)}"
        )
    if len(constructs) > 1:
        integration_errors.append(
            f"differing constructs: {sorted(constructs)}"
        )

    if integration_errors:
        return (
            "ERROR: Topics cannot be integrated because they have "
            + " and ".join(integration_errors)
            + ". Ask the learner to choose topics that share the same assessment objective "
            "and fall in the same construct."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"
    formatted_construct = constructs.pop() if constructs else "None specified"

    return ISLAM_1.substitute(
            formatted_notes=formatted_notes,
            formatted_topics=formatted_topics,
            formatted_competencies=formatted_competencies,
            formatted_outcomes=formatted_outcomes,
            formatted_objective=formatted_objective,
            formatted_construct= formatted_construct,
            formatted_scopes=formatted_scopes
        )

async def instructions_for_question_generation_for_advanced_history_p1(topics: list[str], subject: str = "advanced_history_p1") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()
    constructs = set()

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
                assessment_objectives.add(str(objective).strip())
            else:
                assessment_objectives.add("Unspecified")

            # Validate and collect construct (string field)
            construct = data.get("construct")
            if construct is not None and str(construct).strip():
                constructs.add(str(construct).strip())
            else:
                constructs.add("Unspecified")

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

    # Enforce that all selected topics share the same assessment objective AND the same construct
    integration_errors = []
    if len(assessment_objectives) > 1:
        integration_errors.append(
            f"differing assessment objectives: {sorted(assessment_objectives)}"
        )
    if len(constructs) > 1:
        integration_errors.append(
            f"differing constructs: {sorted(constructs)}"
        )

    if integration_errors:
        return (
            "ERROR: Topics cannot be integrated because they have "
            + " and ".join(integration_errors)
            + ". Ask the learner to choose topics that share the same assessment objective "
            "and fall in the same construct."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"
    formatted_construct = constructs.pop() if constructs else "None specified"

    return ADVANCED_HIST_1.substitute(
                formatted_notes=formatted_notes,
                formatted_topics=formatted_topics,
                formatted_competencies=formatted_competencies,
                formatted_outcomes=formatted_outcomes,
                formatted_objective=formatted_objective,
                formatted_construct= formatted_construct,
                formatted_scopes=formatted_scopes
            )


async def instructions_for_question_generation_for_advanced_history_p2(topics: list[str], subject: str = "advanced_history_p2") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()
    constructs = set()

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
                assessment_objectives.add(str(objective).strip())
            else:
                assessment_objectives.add("Unspecified")

            # Validate and collect construct (string field)
            construct = data.get("construct")
            if construct is not None and str(construct).strip():
                constructs.add(str(construct).strip())
            else:
                constructs.add("Unspecified")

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

    # Enforce that all selected topics share the same assessment objective AND the same construct
    integration_errors = []
    if len(assessment_objectives) > 1:
        integration_errors.append(
            f"differing assessment objectives: {sorted(assessment_objectives)}"
        )
    if len(constructs) > 1:
        integration_errors.append(
            f"differing constructs: {sorted(constructs)}"
        )

    if integration_errors:
        return (
            "ERROR: Topics cannot be integrated because they have "
            + " and ".join(integration_errors)
            + ". Ask the learner to choose topics that share the same assessment objective "
            "and fall in the same construct."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"
    formatted_construct = constructs.pop() if constructs else "None specified"

    return ADVANCED_HIST_1.substitute(
                    formatted_notes=formatted_notes,
                    formatted_topics=formatted_topics,
                    formatted_competencies=formatted_competencies,
                    formatted_outcomes=formatted_outcomes,
                    formatted_objective=formatted_objective,
                    formatted_construct= formatted_construct,
                    formatted_scopes=formatted_scopes
    )


async def instructions_for_question_generation_for_entrepreneurship_p1(topics: list[str], subject: str = "entrepreneurship_1") -> str:
    all_competencies = []
    all_topic_scopes = []
    all_learning_outcomes = []
    all_import_notes = []
    assessment_objectives = set()
    constructs = set()

    # 1. Create document references first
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

            # Validate and collect assessment objective
            objective = data.get("assessment_objective")
            if objective is not None and str(objective).strip():
                assessment_objectives.add(str(objective).strip())
            else:
                assessment_objectives.add("Unspecified")

            # Validate and collect construct (string field)
            construct = data.get("construct")
            if construct is not None and str(construct).strip():
                constructs.add(str(construct).strip())
            else:
                constructs.add("Unspecified")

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

    # Enforce that all selected topics share the same assessment objective AND the same construct
    integration_errors = []
    if len(assessment_objectives) > 1:
        integration_errors.append(
            f"differing assessment objectives: {sorted(assessment_objectives)}"
        )
    if len(constructs) > 1:
        integration_errors.append(f"differing constructs: {sorted(constructs)}")

    if integration_errors:
        return (
            "ERROR: Topics cannot be integrated because they have "
            + " and ".join(integration_errors)
            + ". Ask the learner to choose topics that share the same assessment objective "
            "and fall in the same construct."
        )

    # Join accumulated lists for injection into the prompt
    formatted_topics = ", ".join(topics)
    formatted_competencies = ", ".join(all_competencies) if all_competencies else "None specified"
    formatted_scopes = ", ".join(all_topic_scopes) if all_topic_scopes else "None specified"
    formatted_outcomes = ", ".join(all_learning_outcomes) if all_learning_outcomes else "None specified"
    formatted_notes = ", ".join(all_import_notes) if all_import_notes else "None specified"
    formatted_objective = assessment_objectives.pop() if assessment_objectives else "None specified"
    formatted_construct = constructs.pop() if constructs else "None specified"

    # Decide whether the curriculum data calls for a computational task (b),
    # e.g. costing an imported asset with import taxes (as in Section B of the UNEB paper).
    computation_keywords = (
        "comput", "calculat", "cost", "tax", "duty", "vat", "cif", "exchange rate",
        "import", "pricing", "profit", "budget", "break-even", "break even",
        "depreciation", "interest", "loan repayment", "numerical",
    )
    combined_text = " ".join(
        [formatted_objective, formatted_construct, formatted_scopes, formatted_outcomes,
         formatted_competencies, formatted_notes]
    ).lower()
    is_computational = any(keyword in combined_text for keyword in computation_keywords)

    if is_computational:
        numeric_block = """
    ==================================================
    NUMERICAL DATA AND CALCULATION RULES (THIS ITEM IS COMPUTATIONAL)
    ==================================================
    The curriculum data above involves costing, taxation or other numerical work, so this item has a computational task (b), as in Section B of the UNEB paper.
    * Give ALL the data the student needs inside the scenario, in a short paragraph or a short list of the form used in the samples (for example, "Value Added Tax (VAT) 18%"). Never leave a needed figure out, and never include a figure that no calculation uses.
    * State clearly the currency, the exchange rate (as a whole number, for example $1 = UGX 3,650), the point of delivery, and whether the quoted amount is the CIF value (cost, insurance and freight) or the purchase price to which insurance and freight must still be added. State the base on which every rate is calculated (for example, "All these taxes are calculated on CIF").
    * Use realistic, clean figures that give manageable arithmetic (round purchase prices, whole-number exchange rates, standard rates such as VAT 18%, import duty at the rate fitting the item category, withholding tax 6%, infrastructure levy 1.5%, import declaration fee 1%). Use only taxes and charges that exist in the topic scope. Do not invent a tax.
    * Before writing the output, silently work out the full solution (CIF in foreign currency, CIF in UGX, each tax in UGX, total cost). Confirm that it is unambiguous, that every rate applies to a stated base, and that only ONE correct answer follows from the data. Do NOT show the solution.
    * Task (b) must be a computation task (see the task templates). Task (a) must remain a non-numerical, judgement-based task that is built from the business situation described in the scenario. The two tasks must test different things.
    * The scenario must still contain the business situation for task (a): who the person or group is, what the business does, what risk, decision or opportunity they face, and what they want to achieve.
    * The scenario ends with one plain sentence stating the difficulty the person or group has with the calculation (for example, "The directors are experiencing difficulty in calculating the cost of the computer set.").
    """
        task_b_rule = (
            "Task (b) must follow computation template 7 (fill in the brackets only). "
            "Task (a) must follow exactly ONE of templates 1 to 6."
        )
    else:
        numeric_block = """
    ==================================================
    NUMERICAL DATA RULES (THIS ITEM IS NOT COMPUTATIONAL)
    ==================================================
    The curriculum data above does not call for a calculation. Do NOT include import taxes, exchange rates, tables or any calculation task. A figure may appear only where it is a realistic, simple fact that gives context (for example, the number of group members or the number of days worked per week) and every figure in the item must be consistent and needed by a task.
    """
        task_b_rule = (
            "Task (b) must follow exactly ONE of templates 8 to 12 or one of templates 1 to 6 that is NOT used for task (a). "
            "Do NOT use computation template 7."
        )

    return ENTREPRENEURSHIP_1.substitute(
                    formatted_notes=formatted_notes,
                    formatted_topics=formatted_topics,
                    formatted_competencies=formatted_competencies,
                    formatted_outcomes=formatted_outcomes,
                    formatted_objective=formatted_objective,
                    formatted_construct= formatted_construct,
                    formatted_scopes=formatted_scopes,
                    numeric_block=numeric_block,
                    task_b_rule=task_b_rule
                )
   

