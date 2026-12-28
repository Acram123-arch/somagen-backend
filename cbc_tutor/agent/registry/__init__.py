from ..tools.advanced_tools_arts import *
from ..tools.advanced_tools_sciences import *
from ..tools.ordinary_tools_sciences import *
import inspect

_PREFIX = 'instructions_for_question_generation_for_'

QUESTION_REGISTRY = {
    name.removeprefix(_PREFIX): func for name,func in list(globals().items()) if name.startswith(_PREFIX) and callable(func)
}

async def get_question_instructions(subject:str, topics:list[str])->dict:
    """Get the instructions for generating questions for a subject
    Args:
        subject: A subject key, e.g. 'physics' or 'olevel_physics'
    """
    func = QUESTION_REGISTRY.get(subject)
    if func is None:
        return {"error":"Unknown subject"}
    kwargs = {}
    if "topics" in inspect.signature(func).parameters:
        kwargs["topics"] = topics
    result = func(**kwargs)
    if inspect.isawaitable(result):
        result = await result
    
    return {"instructions":result}