import json
from fastapi import FastAPI, HTTPException, status, Depends, Response, Body, BackgroundTasks, Query, UploadFile, File
from .routes import routes
from .payments.routes import router
from contextlib import asynccontextmanager
from ..agent.services import FirebaseServiceSession
from google.adk.runners import Runner
from ..agent import agent
from google.adk.sessions import Session
from .schemas import UserID, ChatRequest, SessionEvent, AgentResponse
from google.genai import types
from types import SimpleNamespace
from typing import AsyncIterator, Annotated
from google.adk.events import Event
from .security import get_current_user
from fastapi.middleware.cors import CORSMiddleware
from ..agent.services import db
import asyncio
import os
from google import genai
from datetime import datetime, timezone
from google.cloud import firestore
import httpx
from ..agent.highlights import HIGHLIGHTS, markdown_to_docx_bytes
from fastapi.concurrency import run_in_threadpool
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (BatchSpanProcessor)
from opentelemetry.sdk.resources import Resource
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from contextlib import aclosing


APP_NAME = "agents"
FREE_MESSAGE_LIMIT=3
TOPIC_FIELDS = [
    "term",
    "class",
    "learning_outcomes",
    "competence",
    "periods",
    "construct",
    "topic_scope",
    "important_note",
    "assessment_objective",
]
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# item panel variables

GENERATE_ITEM_TOOL = "show_generate_item_tool"
GENERATE_ITEM_FALLBACK_TEXT = "Pick your topics below and I'll generate your items."
GENERATE_ITEM_MARKER = "[[generate_item]]"

# Helper for upload-subject 
def safe_doc_id(value: str) -> str:
    """Firestore document IDs cannot contain '/'."""
    return str(value).strip().replace("/", "_")
"initialising services during app startup"

# Generating session title background task




# Initialize the Gemini client 
# (It will automatically pick up your GEMINI_API_KEY environment variable)
gemini_api_key = os.environ.get("GEMINI_API_KEY")

if gemini_api_key:
    ai_client = genai.Client(api_key=gemini_api_key)
else:
    raise RuntimeError("GEMINI_API_KEY environment variable is not set.")

def friendly_error_message(e:Exception)->str:
    code = getattr(e,"code", None) or getattr(e,"status_code",None)
    text = str(e).upper()

    if isinstance(e,(asyncio.TimeoutError, TimeoutError)) or "TIMEOUT" in text or "DEADLINE" in text:
        return "Somagen took too long to respond. Please try again."
    if code == 429 or "RESOURCE_EXHAUSTED" in text or "QUOTA" in text:
        return "Somagen is very busy right now. Please wait a moment and try again."
    if code in (500,502,503,504) or "UNAVAILABLE" in text or "OVERLOADED" in text:
        return "Somagen is temporarily unavailable. Please try again in a few minutes."
    if "SAFETY" in text or "BLOCKED" in text:
        return "I can't help with that request. Please try rephrasing your question."
    return "Something went wrong while generating a response. Please try again."

async def generate_and_save_title(user_uid: str, session_id: str, first_message: str):
    """
    Asynchronously passes the first AI message of a session to Gemini 2.5 Flash,
    cleans the output string, and updates the Firestore sidebar collection.
    A fallback title is always saved, even if the Gemini call fails.
    """
    generated_title = "New Conversation"

    # Only the Gemini call is guarded, so a failure here can never stop the Firestore write below
    try:
        system_instruction = (
            "You are a backend utility that creates short, scannable titles for chat sessions.\n"
            "Summarize the AI message into a concise 3 to 5 words title.\n"
            "STRICT RULES:\n"
            "- Do NOT use quotation marks or wrap the text in quotes.\n"
            "- Do NOT use markdown bolding, italics, or backticks.\n"
            "- Do NOT include trailing periods or punctuation.\n"
            "- Return ONLY the title raw string. Nothing else.\n"
            "- DO NOT return subject names as titles. Focus on the content of the message.\n"
        )

        prompt = f"AI Message: {first_message[:1500]}"

        def call_gemini():
            return ai_client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.3,
                    max_output_tokens=20
                )
            )

        response = await asyncio.to_thread(call_gemini)

        # Only use the model's text if it actually produced some
        if response and response.text and response.text.strip():
            generated_title = response.text.strip()

    except Exception as e:
        print(f"Title generation failed for {session_id}: {str(e)}")

    try:
        session_meta_ref = db.collection("chat_sessions").document(session_id)

        await asyncio.to_thread(session_meta_ref.set, {
            "session_id": session_id,
            "uid": user_uid,
            "title": generated_title,
            "created_at": datetime.now(timezone.utc)
        })
    except Exception as e:
        print(f"Error saving session title for {session_id}: {str(e)}")

# Application state to hold service contexts
class AppContexts(SimpleNamespace):
    session_service: FirebaseServiceSession = None
    runner: Runner = None


# Initialize application state
app_contexts = AppContexts()

# kep prompts and answers out of spans
os.environ.setdefault("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS",'false')
# create a tracer
tracer = trace.get_tracer('somagen')


@asynccontextmanager
async def lifespan(app: FastAPI):

    # provider factor of tracer
    provider = TracerProvider(resource=Resource({"service.name":"somagen-api"}))
    processor = BatchSpanProcessor(OTLPSpanExporter())
    provider.add_span_processor(processor)

    # set trace provider
    trace.set_tracer_provider(provider)

    
    app_contexts.session_service = FirebaseServiceSession()
    app_contexts.runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=app_contexts.session_service
    )

    print("Agent initialized successfully")
    yield
    print("Application shutting down")
    provider.shutdown()

# Helper function to get application state as a dependency
async def get_app_contexts() -> AppContexts:
    return app_contexts



app = FastAPI(
    title="CBC_TUTOR",
    lifespan=lifespan
)

FastAPIInstrumentor.instrument_app(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router=routes.router)
app.include_router(router=router)

@app.post("/query/",response_model=AgentResponse)
async def query_endpoint(
        chat: ChatRequest,
        user_id: Annotated[UserID,Depends(get_current_user)],
        background_tasks: BackgroundTasks,
        app_context: AppContexts = Depends(get_app_contexts),
) -> AgentResponse:
    # Check for empty user input
    if not chat.message or not chat.message.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message cannot be empty"
        )

    # -----PAYWALL VERIFICATION--------------------------------------------------------
    with tracer.start_as_current_span('paywall_check'):
        user_ref = db.collection("users").document(user_id.uid)
        user_doc = await asyncio.to_thread(user_ref.get)

        user_data = user_doc.to_dict()
        subscription_status = user_data.get("subscription_status","INACTIVE")
        free_messages_used = user_data.get("free_messages_used",0)

        # subscription message quota (separate from free messages counter)
        sub_limit = user_data.get("sub_message_limit")
        sub_used = user_data.get("sub_messages_used",0)

        # check if subscription has expired
        if subscription_status == 'ACTIVE':
            expires_at = user_data.get("paid_until")

            if expires_at:
                now = datetime.now(timezone.utc)
                if now > expires_at:
                    subscription_status = 'INACTIVE'
                    await asyncio.to_thread(user_ref.update, {'subscription_status':'INACTIVE'})

        # check if subscription's message limit has been reached
        if subscription_status == "ACTIVE" and sub_limit is not None and sub_used >= sub_limit:
            await asyncio.to_thread(user_ref.update, {'subscription_status':'INACTIVE'})
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Message limit reached for your plan."
            )
        # Block the request if they are not subscribed and have used their 1 free message
        if subscription_status == "INACTIVE" and free_messages_used >=FREE_MESSAGE_LIMIT:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Payment required"
            )
        # -----------------------------------------------------------------------------------
    with tracer.start_as_current_span('load_session'):
        session = await app_context.session_service.get_session(
            app_name=APP_NAME,
            user_id=user_id.uid,
            session_id=chat.session_id
        )
        if not session:
            session = await app_context.session_service.create_session(
                app_name=APP_NAME,
                user_id=user_id.uid
            )
    # check firestore if we've generated a title for this session yet
    with tracer.start_as_current_span('session_metadata'):
        session_meta_ref = db.collection("chat_sessions").document(session.id)
        session_meta_doc = await asyncio.to_thread(session_meta_ref.get)

    
    is_new_session = not session_meta_doc.exists    # if the document doesn't exist, it's a new session and we need to generate a title
    tool_payload = None   # set when the agent asks the UI to render a tool (Generate Item panel)
    final_response = None
    response_ok = False
    input_tokens = 0
    output_tokens = 0
    total_tokens = 0

    try:
        message_content = types.Content(
            role="user",
            parts=[types.Part(text=chat.message)]
        )
        # Process the message with the agent
        #Type annotation: runner.run_async returns an AsyncIterator[Event]
        async with aclosing(
            app_context.runner.run_async(
                            user_id=user_id.uid,
                            session_id=session.id,
                            new_message=message_content
                        )
        ) as event_iterator:
            async for event in event_iterator:

                # Capture token data
                usage = event.usage_metadata
                if usage:
                    input_tokens += usage.prompt_token_count or 0
                    output_tokens += (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
                    total_tokens += usage.total_token_count or 0

                # allow generating another quesstion
                for fr in event.get_function_responses():
                    if fr.name == GENERATE_ITEM_TOOL:
                        tool_payload = fr.response

                # extract response from the event
                if event.is_final_response():
                    if event.content and event.content.parts:
                        text_parts = [p.text for p in event.content.parts if p.text]
                        if text_parts:
                            final_response = " ".join(text_parts)
                            response_ok = True   # a real AI answer was produced
                    
    except Exception as e:
        print(f'{str(e)}')
        if not response_ok:
            final_response = friendly_error_message(e=e)

    if not final_response:
        final_response = (
            GENERATE_ITEM_FALLBACK_TEXT if tool_payload else "I couldn't generate a response this time. Please try rephrasing your question."
            
        )
    if tool_payload:
        response_ok = True

    # Make sure the marker is present when the tool was called
    if tool_payload and response_ok and GENERATE_ITEM_MARKER not in final_response:
        final_response = f'{final_response}\n\n {GENERATE_ITEM_MARKER}'
    # ----- INCREMENT USAGE ----------------------------------------------------------------------
    # Only count if a valid response was generated. Free and subscription messages
    # are tracked in separate counters.
    if response_ok and not tool_payload:
        if subscription_status == 'INACTIVE':
            await asyncio.to_thread(user_ref.update,{
                "free_messages_used": firestore.Increment(1)  #free_messages_used + 1
            })
        elif subscription_status == "ACTIVE":
            updates = {"sub_messages_used":firestore.Increment(1)}
            # that was their last message: set INACTIVE now
            if sub_limit is not None and sub_used + 1 >=sub_limit:
                updates["subscription_status"] = 'INACTIVE'
            await asyncio.to_thread(user_ref.update, updates)
    # --------------------------------------------------------------------------------------------
    # ------TRIGGER BACKGROUND TASK TO GENERATE SESSION TITLE------------------------------------------
    if is_new_session and response_ok and not tool_payload:
        background_tasks.add_task(
            generate_and_save_title,
            user_uid=user_id.uid,
            session_id=session.id,
            first_message=final_response
        )
    # --------------------------------------------------------------------------------------------------
    span = trace.get_current_span()
    span.set_attribute('response.ok',response_ok)
    span.set_attribute('session.id',session.id)
    span.set_attribute('session.is_new',is_new_session)
    span.set_attribute('user.id',user_id.uid)
    span.set_attribute('tokens.input',input_tokens)
    span.set_attribute('tokens.output',output_tokens)
    span.set_attribute('tokens.total',total_tokens)


    return AgentResponse(answer=final_response,session_id=session.id)


@app.get("/session/{session_id}", response_model=list[SessionEvent]
        )
async def get_session_data(
        uid: Annotated[UserID,Depends(get_current_user)],
        session_id: str,
        app_context: AppContexts = Depends(get_app_contexts)
) -> list[SessionEvent]:
    try:
        doc = await app_context.session_service.get_session(
            app_name=APP_NAME,
            user_id=uid.uid,
            session_id=session_id
        )
        result = [SessionEvent(role=e.author, content_text=e.content.parts[0].text) for e in doc.events if e.content and e.content.parts and e.content.parts[0].text]
        return result
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))



@app.delete("/delete_session/{session_id}")
async def drop_session(
        session_id: str,
        uid: Annotated[UserID, Depends(get_current_user)],
        app_context: AppContexts = Depends(get_app_contexts)
) -> None:
    try:
        # 1. Purge from Google ADK (removes actual message history and agent memory)
        await app_context.session_service.delete_session(
            user_id=uid.uid, 
            app_name=APP_NAME, 
            session_id=session_id
        )


        session_meta_ref = db.collection("chat_sessions").document(session_id)

        # Verify the document exists and belongs to the requesting user before deleting
        meta_doc = await asyncio.to_thread(session_meta_ref.get)
        if meta_doc.exists:
            if meta_doc.to_dict().get("uid") == uid.uid:
                await asyncio.to_thread(session_meta_ref.delete)
            else:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN, 
                    detail="Not authorized to delete this session"
                )

    except HTTPException:
        # Re-raise HTTPExceptions so they don't get swallowed by the generic Exception block
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=str(e)
        )

@app.post("/create_session", response_model=Session)
async def create_session(user_id: Annotated[UserID, Depends(get_current_user)], app_context: AppContexts = Depends(get_app_contexts)) -> Session:
    
    try:
        session = await app_context.session_service.create_session(
            app_name=APP_NAME,
            user_id=user_id.uid,
        )
        return session
    except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
                detail=str(e)
            )
    
@app.get("/highlight-styles")
async def highlight_styles():
    """Single source of truth for colors. The frontend fetches this once."""
    return {
        code: {"label": label, "fill": f"#{fill}", "color": f"#{color}"}
        for code, (label, fill, color) in HIGHLIGHTS.items()
    }


# Assuming you are using an APIRouter or app instance
@app.post("/generate-docx")
async def generate_docx(
    markdown_text: str = Body(..., media_type="text/plain"),
    doc_type: str = Query("default", description="Used to determine the document name"),
):
    docx_bytes = await run_in_threadpool(markdown_to_docx_bytes, markdown_text)

    filenames = {
        "receipt": "receipt.docx",
        "assessment": "Assessment.docx",
    }
    filename = filenames.get(doc_type, "somagen_response.docx")

    return Response(
        content=docx_bytes,
        media_type=DOCX_MIME,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )



@app.post("/upload-subject")
async def upload_subject(file: UploadFile = File(...)):
    try:
        data = json.loads(await file.read())
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid JSON: {e}")

    subject_name = data.get("subject_name")
    level = data.get("level")
    topics = data.get("topics")

    if not subject_name or not level or not isinstance(topics, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="JSON must contain 'subject_name', 'level' and a 'topics' list.",
        )

    # subjects/{subject_name}
    subject_ref = db.collection("subjects").document(safe_doc_id(subject_name))
    await asyncio.to_thread(subject_ref.set, {"name": subject_name, "level": level})

    # subjects/{subject_name}/topics/{topic_name}
    topics_ref = subject_ref.collection("topics")
    batch = db.batch()
    pending = 0
    total = 0

    for item in topics:
        for topic_name, fields in item.items():
            doc = {field: fields.get(field) for field in TOPIC_FIELDS}
            batch.set(topics_ref.document(safe_doc_id(topic_name)), doc)
            pending += 1
            total += 1

            if pending == 450:  # Firestore batch limit is 500
                await asyncio.to_thread(batch.commit)
                batch = db.batch()
                pending = 0

    if pending:
        await asyncio.to_thread(batch.commit)

    return {
        "message": "Upload successful",
        "subject": subject_name,
        "level": level,
        "topics_uploaded": total,
    }

@app.post("/generate-pdf")
async def generate_pdf(markdown_text: str = Body(..., media_type="text/plain")):
    # 1. Markdown -> DOCX (highlights applied automatically when present)
    docx_bytes = await run_in_threadpool(markdown_to_docx_bytes, markdown_text)

    # 2. DOCX -> PDF with iLoveAPI (auth, start, upload, process, download)
    public_key = os.environ.get("ILOVEAPI_PUBLIC_KEY")
    if not public_key:
        print("ILOVEAPI_PUBLIC_KEY is not set")
        raise HTTPException(status_code=500, detail="PDF service not configured")

    async with httpx.AsyncClient(timeout=90) as client:
        auth = await client.post(
            "https://api.ilovepdf.com/v1/auth",
            json={"public_key": public_key},
        )
        if auth.status_code != 200:
            print("iLoveAPI auth error:", auth.status_code, auth.text[:300])
            raise HTTPException(status_code=502, detail="PDF service failed")
        client.headers["Authorization"] = f"Bearer {auth.json()['token']}"

        start = await client.get("https://api.ilovepdf.com/v1/start/officepdf")
        if start.status_code != 200:
            print("iLoveAPI start error:", start.status_code, start.text[:300])
            raise HTTPException(status_code=502, detail="PDF service failed")
        server = start.json()["server"]
        task = start.json()["task"]

        upload = await client.post(
            f"https://{server}/v1/upload",
            data={"task": task},
            files={"file": ("response.docx", docx_bytes)},
        )
        if upload.status_code != 200:
            print("iLoveAPI upload error:", upload.status_code, upload.text[:300])
            raise HTTPException(status_code=502, detail="PDF service failed")
        server_filename = upload.json()["server_filename"]

        process = await client.post(
            f"https://{server}/v1/process",
            json={
                "task": task,
                "tool": "officepdf",
                "files": [{"server_filename": server_filename, "filename": "response.docx"}],
            },
        )
        if process.status_code != 200:
            print("iLoveAPI process error:", process.status_code, process.text[:300])
            raise HTTPException(status_code=502, detail="PDF service failed")

        download = await client.get(f"https://{server}/v1/download/{task}")
        if download.status_code != 200:
            print("iLoveAPI download error:", download.status_code, download.text[:300])
            raise HTTPException(status_code=502, detail="PDF service failed")

    return Response(
        content=download.content,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=somagen_response.pdf"},
    )