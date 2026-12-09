
from autogen_agentchat.agents import AssistantAgent, UserProxyAgent
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_agentchat.conditions import TextMentionTermination
from autogen_agentchat.base import TaskResult

from dotenv import load_dotenv
from typing import Optional
import os

from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect,
    Request,
    Query
)
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates


# --------------------------------------------------
# 1. Load Environment Variables
# --------------------------------------------------

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env file")


# --------------------------------------------------
# 2. Initialize FastAPI
# --------------------------------------------------

app = FastAPI(
    title="ARIES",
    description="Automated Candidate Interview & Evaluation System",
    version="1.0.0"
)

app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)

templates = Jinja2Templates(directory="templates")


# --------------------------------------------------
# 3. Initialize Gemini Model
# --------------------------------------------------

model_client = OpenAIChatCompletionClient(
    model="gemini-3.5-flash-lite",
    api_key=GEMINI_API_KEY,
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    model_info={
        "vision": False,
        "function_calling": True,
        "json_output": True,
        "family": "unknown",
        "structured_output": True
    }
)


# --------------------------------------------------
# 4. WebSocket Input Handler
# --------------------------------------------------

class WebSocketInputHandler:

    def __init__(self, websocket: WebSocket):
        self.websocket = websocket

    async def get_input(
        self,
        prompt: str,
        cancellation_token: Optional[object] = None
    ) -> str:

        try:
            # Notify frontend that candidate input is required
            await self.websocket.send_text("SYSTEM_TURN:USER")

            # Receive candidate response
            data = await self.websocket.receive_text()

            return data

        except WebSocketDisconnect:
            print("Client disconnected during input wait.")
            return "TERMINATE"


# --------------------------------------------------
# 5. Create Multi-Agent Interview Team
# --------------------------------------------------

async def create_interview_team(
    websocket: WebSocket,
    job_position: str
):

    handler = WebSocketInputHandler(websocket)

    # Interviewer Agent
    interviewer = AssistantAgent(
        name="Interviewer",
        model_client=model_client,

        description=f"Interviewer for {job_position}",

        system_message=f"""
You are a professional interviewer for a {job_position} position.

Your responsibilities:

1. Ask one clear question at a time.
2. Wait for the candidate's response.
3. Ask exactly 3 questions in total.
4. Cover the following areas:
   - Technical skills and experience
   - Problem-solving abilities
   - Cultural fit

Keep each question under 50 words.

After receiving the candidate's third answer,
do not ask another question.

After the third answer, finish the interview by
including the exact word TERMINATE in your response.
"""
    )

    # Candidate Agent
    candidate = UserProxyAgent(
        name="Candidate",

        description=f"Candidate applying for {job_position}",

        input_func=handler.get_input
    )

    # Evaluator Agent
    evaluator = AssistantAgent(
        name="Evaluator",
        model_client=model_client,

        description="Career Coach",

        system_message=f"""
You are a professional career coach evaluating a candidate
applying for the {job_position} position.

Analyze the candidate's answers.

Provide:

1. Strengths
2. Weaknesses
3. Suggestions for improvement

Keep your feedback under 40 words.
"""
    )

    # Termination Condition
    terminate_condition = TextMentionTermination(
        text="TERMINATE"
    )

    # Multi-Agent Team
    team = RoundRobinGroupChat(
        participants=[
            interviewer,
            candidate,
            evaluator
        ],

        termination_condition=terminate_condition,

        max_turns=15
    )

    return team


# --------------------------------------------------
# 6. Homepage Route
# --------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            "title": "ARIES"
        }
    )


# --------------------------------------------------
# 7. WebSocket Interview Route
# --------------------------------------------------

@app.websocket("/ws/interview")
async def websocket_endpoint(
    websocket: WebSocket,
    pos: str = Query("AI Engineer")
):

    await websocket.accept()

    try:

        team = await create_interview_team(
            websocket,
            pos
        )

        await websocket.send_text(
            f"SYSTEM_INFO:Starting interview for {pos}..."
        )

        async for message in team.run_stream(
            task="Start the interview."
        ):

            if isinstance(message, TaskResult):

                await websocket.send_text(
                    f"SYSTEM_END:{message.stop_reason}"
                )

            else:

                await websocket.send_text(
                    f"{message.source}:{message.content}"
                )

    except WebSocketDisconnect:

        print("WebSocket disconnected.")

    except Exception as e:

        print(f"Interview error: {e}")

        try:
            await websocket.send_text(
                f"SYSTEM_ERROR:{str(e)}"
            )
        except Exception:
            pass


# --------------------------------------------------
# 8. Close Gemini Client on Shutdown
# --------------------------------------------------

@app.on_event("shutdown")
async def shutdown_event():

    await model_client.close()

    print("Gemini model client closed.")
