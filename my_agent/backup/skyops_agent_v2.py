# ...existing code...
from strands import Agent, tool
from strands_tools import use_aws
import os

# Ensure AWS region defaults to us-east-1 unless already configured
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

# Initialize the Agent with the AWS tool (make sure use_aws is the correct tool name for your strands_tools)
agent = Agent(tools=[use_aws])

# ...existing code...
def run_agent(message: str) -> str:
    """
    Execute the agent with `message` and return a human-readable string.
    Prefer the assistant 'text' field if present in nested response structures.
    """
    import json

    def _extract_text(result):
        # plain string
        if isinstance(result, str):
            return result

        # dict-style results
        if isinstance(result, dict):
            # common shape: {"message": {"role": "...", "content": [{"text": "..."}, ...]}}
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
            # alternative: choices -> [ { "message": {...} } ]
            choices = result.get("choices")
            if isinstance(choices, list) and choices:
                ch = choices[0]
                if isinstance(ch, dict):
                    # try text directly
                    if "text" in ch:
                        return ch["text"]
                    # nested message -> content
                    m = ch.get("message", {})
                    content = m.get("content") if isinstance(m, dict) else None
                    if isinstance(content, list) and content:
                        first = content[0]
                        if isinstance(first, dict) and "text" in first:
                            return first["text"]
                        if isinstance(first, str):
                            return first
            # fallback: try common keys
            for key in ("text", "response", "answer"):
                if key in result and isinstance(result[key], str):
                    return result[key]

        # objects with attributes
        if hasattr(result, "message"):
            m = getattr(result, "message")
            if isinstance(m, dict):
                content = m.get("content")
                if isinstance(content, list) and content and isinstance(content[0], dict) and "text" in content[0]:
                    return content[0]["text"]
            if isinstance(m, str):
                return m

        # last resort: pretty JSON
        try:
            return json.dumps(result, default=lambda o: getattr(o, "__dict__", str(o)), indent=2)
        except Exception:
            return str(result)

    try:
        agent_obj = globals().get("agent")
        if agent_obj is None:
            return "Agent is not initialized in skyops_agent.py"

        # call agent if callable
        result = agent_obj(message) if callable(agent_obj) else agent_obj

        # extract assistant text when present
        return _extract_text(result)
    except Exception as e:
        return f"Agent runtime error: {e}"
# ...existing code...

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
# ...existing code...