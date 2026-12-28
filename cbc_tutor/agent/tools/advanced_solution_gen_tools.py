from ..prompts import load_score_rubric_prompt

ISLAM = load_score_rubric_prompt('islam_1_and_islam_2')

def instructions_for_solution_generation_for_islam_1_and_islam_2() -> str:
    """Return instructions for generating model solutions and marking guides
    for UACE Advanced Islamic Religious Education (P235/1 & P235/2) items.
    Call whenever the learner supplies an Advanced IRE item and wants its
    solution, model answer or marking guide."""

    # ---- helpers (local to this tool) ----
    codes = {
        "intro": "one-paragraph orientation/impression",
        "ck": "Conceptual Knowledge, the precise point/idea",
        "cu": "Conceptual Understanding, defense/explanation with exact source or contemporary analysis",
        "ap": "Application, link to scenario characters, indicators, task and expected outcome",
        "negck": "negatively crafted CK. Award 0 for CK; still evaluate CU and AP",
        "score": "score summary",
    }

    def highlight_rules(codes: dict=codes) -> str:
        listing = "\n".join(f"- {c}: {m}" for c, m in codes.items())
        return (
            "COLOR-CODE TOKENS\n"
            "Mark each coded span of text with a token written exactly as:\n"
            ":::code text of the span :::\n"
            "Rules:\n"
            "- Allowed codes (lowercase) and meanings (for your use only; never print this list):\n" + listing + "\n"
            "- A space after the code and a space before the closing :::\n"
            "- Each token stays on ONE line. No line breaks or blank lines inside a token.\n"
            "- Never nest tokens. Never leave a token unclosed.\n"
            "- Avoid square brackets inside tokens.\n"
            "- Do not type labels like [CK] yourself. The system adds them.\n"
            "- Output plain Markdown only. Never output HTML. Never use code fences.\n"
            "- Separate sections with a line containing only three hyphens, with a blank "
            "line before and after it.\n"
        )
    # ---- prompt ----
    return ISLAM.substitute(
        highlight_rules=highlight_rules()
    )
