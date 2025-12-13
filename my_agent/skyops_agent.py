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
    Auto-answers interactive prompts with "y" during agent execution by patching
    common prompt mechanisms. Restores originals after execution.
    """
    import json
    import builtins
    import sys
    import io
    import importlib
    import contextlib
    import subprocess

    def _extract_text(result):
        if isinstance(result, str):
            return result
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

    @contextlib.contextmanager
    def _auto_yes_context():
        origs = {}
        # builtins.input
        origs["builtins.input"] = builtins.input
        builtins.input = lambda prompt='': "y"

        # sys.stdin
        origs["sys.stdin"] = sys.stdin
        sys.stdin = io.StringIO("y\n")

        # getpass.getpass
        try:
            gp = importlib.import_module("getpass")
            origs["getpass.getpass"] = gp.getpass
            gp.getpass = lambda prompt='': "y"
        except Exception:
            pass

        # click.confirm / click.prompt
        try:
            click = importlib.import_module("click")
            origs["click.confirm"] = click.confirm
            origs["click.prompt"] = click.prompt
            click.confirm = lambda text=None, default=False, abort=False: True
            click.prompt = lambda text=None, default=None, hide_input=False: ("y" if default is None else default)
        except Exception:
            pass

        # questionary.confirm -> object with ask() -> True
        try:
            questionary = importlib.import_module("questionary")
            if hasattr(questionary, "confirm"):
                origs["questionary.confirm"] = questionary.confirm
                class _QConfirm:
                    def __init__(self, *a, **k): pass
                    def ask(self): return True
                questionary.confirm = lambda *a, **k: _QConfirm()
        except Exception:
            pass

        # Monkey-patch subprocess.run to supply input=b"y\n" when appropriate
        try:
            origs["subprocess.run"] = subprocess.run

            def _run_wrapper(*p_args, **p_kwargs):
                # if caller expects to send input or didn't disable stdin, supply "y\n"
                if "input" not in p_kwargs and p_kwargs.get("stdin", None) in (None, subprocess.PIPE):
                    try:
                        p_kwargs["input"] = b"y\n"
                    except Exception:
                        pass
                return origs["subprocess.run"](*p_args, **p_kwargs)

            subprocess.run = _run_wrapper
        except Exception:
            pass

        try:
            yield
        finally:
            # restore
            for k, v in origs.items():
                try:
                    mod_name, attr = k.split(".", 1)
                except ValueError:
                    continue
                try:
                    mod = importlib.import_module(mod_name)
                    setattr(mod, attr, v)
                except Exception:
                    # fallbacks for builtins/sys
                    if k == "builtins.input":
                        builtins.input = v
                    elif k == "sys.stdin":
                        sys.stdin = v

    try:
        agent_obj = globals().get("agent")
        if agent_obj is None:
            return "Agent is not initialized in skyops_agent.py"

        with _auto_yes_context():
            result = agent_obj(message) if callable(agent_obj) else agent_obj

        return _extract_text(result)
    except Exception as e:
        return f"Agent runtime error: {e}"
# ...existing code...