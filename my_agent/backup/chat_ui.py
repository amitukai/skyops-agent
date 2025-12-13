import streamlit as st

# App title and layout
st.set_page_config(page_title="SkyOps Chat Assistant", layout="centered")
st.title("💬 SkyOps Chat Assistant")

# Sidebar for instructions or settings
with st.sidebar:
    st.header("Settings")
    st.markdown("Enter a prompt below and get a response!")

# Session state to store chat history
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# Simulated response function (replace with actual model/API call)
def get_response(prompt: str) -> str:
    return f"🤖 Echoing your prompt: '{prompt}'"

# Use a form so the input is submitted explicitly (and optionally cleared)
with st.form("chat_form", clear_on_submit=True):
    user_input = st.text_input("You:", placeholder="Ask me anything...", key="input")
    submitted = st.form_submit_button("Send")
    if submitted and user_input:
        # append user message and bot reply to history
        st.session_state.chat_history.append(("You", user_input))
        bot_reply = get_response(user_input)
        st.session_state.chat_history.append(("Bot", bot_reply))

# Display chat history
for sender, message in st.session_state.chat_history:
    if sender == "You":
        st.markdown(f"**🧑 You:** {message}")
    else:
        st.markdown(f"**🤖 Bot:** {message}")