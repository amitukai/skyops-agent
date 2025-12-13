from strands import Agent, tool
from strands_tools import use_aws

agent = Agent(tools=[use_aws])

# Ask the agent a question that uses the available tools
message = """
I have few requests:
Ensure the answers for AWS should be fetched from us-east-1 region and in tabular format wherever applicable.
1. Now delete both the Load Balancers with names 'skyops-test-alb' and 'skyops-test-clb'.
2. List all the Load Balancers in the 'us-east-1' region.
"""
agent(message)