
import asyncio
import os

from dotenv import load_dotenv

from autogen_agentchat.agents import AssistantAgent, UserProxyAgent
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_agentchat.conditions import TextMentionTermination
from autogen_agentchat.base import TaskResult

from autogen_ext.models.openai import OpenAIChatCompletionClient

# Load environment variables
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env file")

# Initialize Gemini model through its OpenAI-compatible API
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


async def my_agents(job_position="AI Engineer"):

    # Interviewer Agent
    interviewer = AssistantAgent(
        name="Interviewer",
        model_client=model_client,

        description=f"An AI agent that conducts interviews for a {job_position} position.",

        system_message=f"""
        You are a professional interviewer for a {job_position} position.

        Your responsibilities:
        1. Ask one clear question at a time.
        2. Wait for the candidate to respond.
        3. Ask questions based on the candidate's previous answers
           and your expertise in the field.
        4. Ignore the career coach's feedback during the interview.
        5. Ask exactly 3 questions in total, covering:
           - Technical skills and experience
           - Problem-solving abilities
           - Cultural fit

        Keep every question under 50 words.

        After asking all 3 questions, end the interview by
        saying TERMINATE.
        """
    )

    # Candidate Agent
    candidate = UserProxyAgent(
        name="Candidate",
        description=f"An agent that collects responses from a candidate applying for {job_position}.",
        input_func=input
    )

    # Evaluator Agent
    evaluation = AssistantAgent(
        name="Evaluator",
        model_client=model_client,

        description=f"An AI agent that evaluates candidate responses for a {job_position} position.",

        system_message=f"""
        You are a professional career coach specializing in
        preparing candidates for {job_position} interviews.

        Your responsibilities:
        1. Analyze the candidate's responses.
        2. Provide constructive feedback.
        3. Suggest improvements in their answers.
        4. After the interview, summarize overall performance.
        5. Provide actionable recommendations.

        Keep your feedback under 100 words.
        """
    )

    # Termination condition
    terminate_condition = TextMentionTermination(
        text="TERMINATE"
    )

    # Multi-agent team
    team = RoundRobinGroupChat(
        participants=[
            interviewer,
            candidate,
            evaluation
        ],
        termination_condition=terminate_condition,
        max_turns=20
    )

    return team


async def run_interview(team):

    async for message in team.run_stream(
        task="Start the interview with the first question."
    ):

        if isinstance(message, TaskResult):
            message = f"Interview completed: {message.stop_reason}"
            yield message

        else:
            message = f"{message.source}: {message.content}"
            yield message


async def main():

    job_position = "AI Engineer"

    team = await my_agents(job_position)

    try:
        async for message in run_interview(team):
            print("-" * 70)
            print(message)

    finally:
        await model_client.close()


if __name__ == "__main__":
    asyncio.run(main())
