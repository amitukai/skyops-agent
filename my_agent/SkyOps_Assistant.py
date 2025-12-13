import os
import importlib.util
import streamlit as st

# App title and layout
st.set_page_config(page_title="SkyOps Smart Assistant", layout="centered")
st.title("💬 SkyOps Smart Assistant")

# Sidebar for instructions or settings
with st.sidebar:
    st.markdown("Enter a prompt below and get a response!")

# Session state to store chat history
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

def load_run_agent():
    """
    Dynamically load agent.py from the same directory and return its run_agent callable.
    This avoids import-time side-effects and works even if the module isn't a package.
    """
    agent_path = os.path.join(os.path.dirname(__file__), "skyops_agent.py")
    if not os.path.exists(agent_path):
        return None
    spec = importlib.util.spec_from_file_location("my_agent.skyops_agent", agent_path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as e:
        # return a small function that reports the error
        def _err(_msg: str) -> str:
            return f"Failed to load agent.py: {e}"
        return _err
    return getattr(module, "run_agent", None)

# Use a form so the input is submitted explicitly (and optionally cleared)
with st.form("chat_form", clear_on_submit=True):
    #user_input = st.text_input("You:", placeholder="I can assist you with any tasks for your AWS Resource Management...", key="input")
    user_input = st.text_area(
       "Welcome to SkyOps - CloudOps Smart Assistance",
        value="",
        placeholder="I can assist you with any tasks for your AWS Resource Management...",
        height=160,
        key="input",
    )
    submitted = st.form_submit_button("Send")
    if submitted and user_input:
        st.session_state.chat_history.append(("Prompt", user_input))

        run_agent = load_run_agent()
        if run_agent is None:
                bot_reply = "Could not find run_agent in skyops_agent.py. Ensure skyops_agent.py defines run_agent(message: str) -> str"
        else:
                with st.spinner("Running agent..."):
                    try:
                        bot_reply = run_agent(user_input)
                    except Exception as e:
                        bot_reply = f"Agent execution error: {e}"

            # Normalize non-string replies (make JSON / dicts / objects readable)
        if not isinstance(bot_reply, str):
                try:
                    import json
                    bot_reply = json.dumps(bot_reply, default=lambda o: getattr(o, "__dict__", str(o)), indent=2)
                except Exception:
                    bot_reply = str(bot_reply)

        st.session_state.chat_history.append(("Bot", bot_reply))

# Display chat history
for sender, message in reversed(st.session_state.chat_history):
    if sender == "Prompt":
        st.markdown(f"**🧑 Prompt:** {message}")
        st.markdown("-----------------------------------------------------------------")
    else:
        st.markdown(f"**🤖 Bot:** {message}")