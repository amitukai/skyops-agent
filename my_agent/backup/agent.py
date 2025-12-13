from strands import Agent, tool
from strands_tools import calculator, current_time, rss, use_aws
import python_weather

# Define a custom tool as a Python function using the @tool decorator
@tool
def letter_counter(word: str, letter: str) -> int:
    """
    Count occurrences of a specific letter in a word.

    Args:
        word (str): The input word to search in
        letter (str): The specific letter to count

    Returns:
        int: The number of occurrences of the letter in the word
    """
    if not isinstance(word, str) or not isinstance(letter, str):
        return 0

    if len(letter) != 1:
        raise ValueError("The 'letter' parameter must be a single character")

    return word.lower().count(letter.lower())

# import feedparser as a standalone library (optional)
try:
    import feedparser
except ImportError:
    feedparser = None

# --- Added: a tool that accepts an RSS URL and returns top N headlines ---
DEFAULT_FEED_URL = "https://indianexpress.com/feed"  # replace with your preferred Canadian tech RSS URL

@tool
def fetch_rss(feed_url: str = DEFAULT_FEED_URL, top: int = 2) -> str:
    """
    Fetch top `top` entries from the RSS feed at feed_url.
    Returns a formatted string with titles, published date and links.
    """
    if feedparser is None:
        return "feedparser is not installed in the virtualenv. Run: .venv\\Scripts\\pip install feedparser"

    parsed = feedparser.parse(feed_url)
    entries = parsed.get("entries", [])[:max(0, int(top))]
    if not entries:
        return f"No entries found for feed: {feed_url}"

    out_lines = []
    for e in entries:
        title = e.get("title", "No title").strip()
        link = e.get("link", "").strip()
        published = e.get("published", e.get("updated", "")).strip()
        if published:
            out_lines.append(f"{title} ({published})\n{link}")
        else:
            out_lines.append(f"{title}\n{link}")

    return "\n\n".join(out_lines)

# --- Added: wrapper tool around python-weather (do NOT pass module into Agent) ---
try:
    import asyncio
    from python_weather import Client, METRIC  # python-weather provides Client, METRIC/IMPERIAL
except Exception:
    Client = None
    METRIC = None
    asyncio = None

@tool
def weather(location: str = "Hamilton, Ontario") -> str:
    """
    Return a short current-weather summary for `location`.
    Uses python-weather if installed: .venv\\Scripts\\pip install python-weather
    """
    if Client is None or asyncio is None:
        return "python-weather not installed. Run: .venv\\Scripts\\pip install python-weather"

    async def _get(loc: str):
        client = Client(format=METRIC)
        try:
            w = await client.get(loc)   # returns a weather object
        finally:
            await client.close()
        return w

    try:
        w = asyncio.run(_get(location))
    except Exception as e:
        return f"Weather lookup failed: {e}"

    cur = getattr(w, "current", None)
    if not cur:
        return f"No current weather for: {location}"

    temp = getattr(cur, "temperature", "N/A")
    desc = getattr(cur, "sky_text", getattr(cur, "status", "")).strip()
    feels_like = getattr(cur, "feels_like", None)
    humidity = getattr(cur, "humidity", None)

    parts = [f"Weather for {location}:", f"- {desc}" if desc else "" , f"- Temperature: {temp} °C"]
    if feels_like is not None:
        parts.append(f"- Feels like: {feels_like} °C")
    if humidity is not None:
        parts.append(f"- Humidity: {humidity}%")

    return "\n".join([p for p in parts if p])
# --- end added tool ---

# Create an agent with tools from the community-driven strands-tools package
# as well as our custom letter_counter tool
agent = Agent(tools=[calculator, current_time, letter_counter, fetch_rss, rss, weather, use_aws])

# Ask the agent a question that uses the available tools
message = """
I have 4 requests:
Ensure the answers for AWS should be fetched from us-east-1 region and in tabular format wherever applicable.
1. What is the time right now in EST?
2. Can you find out top 2 news headlines about technology from a Indian RSS feed?
3. How many EC2 instances & how many S3 buckets do I have in my AWS account?
4. List down all EC2 instance IDs  of running status with their CPU Utilization that I have in my AWS account. If needed, please access the information from CloudWatch.
5. List down all VPC IDs with their CIDR blocks that I have in my AWS account.
"""
agent(message)
#5. Restart any EC2 instances with type t2.micro in us-east-1 region and list down their instance IDs.