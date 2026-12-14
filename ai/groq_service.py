
import time

from groq import Groq

from config.settings import settings
from utils.logger import get_logger


class GroqService:

    def __init__(self):
        self.logger = get_logger(__name__)

    def generate(self, prompt):

        if not settings.GROQ_API_KEY:
            raise RuntimeError(
                "GROQ_API_KEY is not configured. "
                "Set it in the backend environment."
            )

        client = Groq(api_key=settings.GROQ_API_KEY)

        last_error = None

        for attempt in range(settings.MAX_RETRIES + 1):

            start_time = time.perf_counter()

            try:
                self.logger.info(
                    "Groq request attempt %d",
                    attempt + 1
                )

                response = client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    max_tokens=settings.MAX_TOKENS,
                    temperature=settings.TEMPERATURE,
                )

                answer = response.choices[0].message.content

                if not isinstance(answer, str) or not answer.strip():
                    raise RuntimeError(
                        "Groq returned an empty response."
                    )

                elapsed = time.perf_counter() - start_time

                self.logger.info(
                    "Groq response generated in %.2f seconds",
                    elapsed
                )

                return answer

            except Exception as error:
                last_error = error

                self.logger.exception(
                    "Groq request attempt %d failed",
                    attempt + 1
                )

                if attempt < settings.MAX_RETRIES:
                    time.sleep(settings.RETRY_DELAY)

        raise RuntimeError(
            f"Groq answer generation failed: {last_error}"
        ) from last_error
