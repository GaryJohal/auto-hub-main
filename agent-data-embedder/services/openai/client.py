from openai import OpenAI
from os import getenv
from dotenv import load_dotenv
import json

# Files import
from utils.system_prompt import system_prompt
from utils.openai_response_schema import response_format

load_dotenv()

openaiClient = OpenAI(api_key=getenv("OPENAI_API_KEY"))

async def generateInsight(ticket_data):

    response = openaiClient.responses.create(
        model=getenv("OPENAI_MODEL"),
        input=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": f"""
                    Analyze the following support ticket payload and return structured intelligence strictly following the defined JSON schema.

                    Ticket Data:
                    {json.dumps(ticket_data, indent=2)}
                """
            }
        ],
        text={
            "format": response_format
        }
    )
    result = json.loads(response.output[0].content[0].text)
    return result
