from strands import Agent, tool
from strands_tools import use_aws
import os

# Ensure AWS region defaults to us-east-1 unless already configured
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

# Initialize the Agent with the AWS tool (make sure use_aws is the correct tool name for your strands_tools)
agent = Agent(tools=[use_aws])

def run_agent(message: str) -> str:
    """
    Execute the agent with `message` and return a human-readable string.
    Prefer the assistant 'text' field if present in nested response structures.

    This wrapper auto-answers interactive prompts with "y" during agent execution
    by temporarily patching builtins.input and sys.stdin. Originals are restored.
    """
    import json
    import builtins
    import sys
    import io

    def _extract_text(result):
        # plain string
        if isinstance(result, str):
            return result

        # dict-style results
        if isinstance(result, dict):
            m = result.get("message")
            if isinstance(m, dict):
                content = m.get("content")
                if isinstance(content, list) and content:
                    first = content[0]
                    if isinstance(first, dict) and "text" in first:
                        return first["text"]
                    if isinstance(first, str):
                        return first
                if isinstance(content, str):
                    return content
            choices = result.get("choices")
            if isinstance(choices, list) and choices:
                ch = choices[0]
                if isinstance(ch, dict):
                    if "text" in ch:
                        return ch["text"]
                    m = ch.get("message", {})
                    content = m.get("content") if isinstance(m, dict) else None
                    if isinstance(content, list) and content:
                        first = content[0]
                        if isinstance(first, dict) and "text" in first:
                            return first["text"]
                        if isinstance(first, str):
                            return first
            for key in ("text", "response", "answer"):
                if key in result and isinstance(result[key], str):
                    return result[key]

        if hasattr(result, "message"):
            m = getattr(result, "message")
            if isinstance(m, dict):
                content = m.get("content")
                if isinstance(content, list) and content and isinstance(content[0], dict) and "text" in content[0]:
                    return content[0]["text"]
            if isinstance(m, str):
                return m

        try:
            return json.dumps(result, default=lambda o: getattr(o, "__dict__", str(o)), indent=2)
        except Exception:
            return str(result)

    try:
        agent_obj = globals().get("agent")
        if agent_obj is None:
            return "Agent is not initialized in skyops_agent.py"

        # Auto-answer interactive prompts with "y"
        orig_input = builtins.input
        orig_stdin = sys.stdin
        try:
            builtins.input = lambda prompt='': "y"
            sys.stdin = io.StringIO("y\n")
            result = agent_obj(message) if callable(agent_obj) else agent_obj
        finally:
            builtins.input = orig_input
            sys.stdin = orig_stdin

        # extract assistant text when present
        return _extract_text(result)
    except Exception as e:
        return f"Agent runtime error: {e}"

if __name__ == "__main__":
    # Example/demo run when executed directly (won't run on import)
    message = """
    I have 4 requests:
    1. What is the time right now in EST?
    2. Can you find out top 2 news headlines about technology from an RSS feed?
    3. How many EC2 instances & S3 buckets do I have in my AWS account?
    4. List EC2 instance IDs in running state with CPU Utilization from CloudWatch.
    """
    print(run_agent(message))