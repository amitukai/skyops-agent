"""
GCP LangChain Agent - Universal GCP Operations Handler
Leverages LangChain + LangGraph for managing Google Cloud Platform resources

This agent provides a single interface to manage:
  - Compute Engine VMs
  - Cloud Storage buckets and objects
  - Cloud SQL databases
  - Cloud Functions
  - BigQuery datasets and tables
  - Cloud Run services
  - And more via natural language prompts

Installation:
  pip install langchain langchain-google-vertexai langchain-google-community langgraph python-dotenv
"""

import os
import json
from typing import Any, Optional
from dotenv import load_dotenv

# LangChain imports
from langchain import tool
from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import Tool
from langchain_core.messages import HumanMessage, AIMessage

# Google Cloud imports
from google.cloud import compute_v1, storage, sql_v1, bigquery
from google.auth import default

# Load environment variables
load_dotenv()

# Ensure GCP project ID is set
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "")
GCP_REGION = os.getenv("GCP_REGION", "us-central1")
GCP_ZONE = os.getenv("GCP_ZONE", "us-central1-a")

if not GCP_PROJECT_ID:
    raise ValueError(
        "GCP_PROJECT_ID environment variable not set. "
        "Set it via: export GCP_PROJECT_ID='your-project-id'"
    )


# ============================================================================
# GCP CLIENTS INITIALIZATION
# ============================================================================

def _get_gcp_clients():
    """Initialize and return GCP SDK clients."""
    credentials, _ = default()
    return {
        "compute": compute_v1.InstancesClient(),
        "storage": storage.Client(project=GCP_PROJECT_ID),
        "sql": sql_v1.SqlInstancesServiceClient(),
        "bigquery": bigquery.Client(project=GCP_PROJECT_ID),
    }


# ============================================================================
# COMPUTE ENGINE TOOLS
# ============================================================================

@tool
def list_compute_instances(zone: str = None) -> str:
    """
    List all Compute Engine VM instances in a zone.
    
    Args:
        zone: GCP zone (default: us-central1-a). Examples: us-central1-a, europe-west1-b
    
    Returns:
        Formatted list of VM instances with details
    """
    z = zone or GCP_ZONE
    try:
        clients = _get_gcp_clients()
        request = compute_v1.ListInstancesRequest(project=GCP_PROJECT_ID, zone=z)
        instances = clients["compute"].list(request=request)
        
        result_lines = [f"✓ Compute Engine Instances in zone '{z}':"]
        for vm in instances:
            status_emoji = "🟢" if vm.status == "RUNNING" else "🔴"
            result_lines.append(f"  {status_emoji} {vm.name}")
            result_lines.append(f"     Status: {vm.status}, Type: {vm.machine_type.split('/')[-1]}")
            if vm.network_interfaces:
                result_lines.append(f"     Internal IP: {vm.network_interfaces[0].network_ip}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No instances found."
    except Exception as e:
        return f"❌ Error listing VMs: {str(e)}"


@tool
def create_compute_instance(
    instance_name: str,
    machine_type: str = "n1-standard-1",
    zone: str = None,
    image_family: str = "debian-11"
) -> str:
    """
    Create a new Compute Engine VM instance.
    
    Args:
        instance_name: Name of the VM (lowercase, must start with letter)
        machine_type: Machine type (n1-standard-1, e2-medium, n2-highmem-2, etc.)
        zone: GCP zone (default: us-central1-a)
        image_family: Image family (debian-11, ubuntu-2004, windows-server-2019, etc.)
    
    Returns:
        Creation status and instance details
    """
    z = zone or GCP_ZONE
    try:
        clients = _get_gcp_clients()
        image_url = f"projects/debian-cloud/global/images/family/{image_family}"
        
        instance = compute_v1.Instance(
            name=instance_name,
            machine_type=f"zones/{z}/machineTypes/{machine_type}",
            boot_disk=compute_v1.AttachedDisk(
                auto_delete=True,
                boot=True,
                initialize_params=compute_v1.AttachedDiskInitializeParams(
                    source_image=image_url,
                    disk_size_gb=10,
                ),
            ),
            network_interfaces=[
                compute_v1.NetworkInterface(
                    network="global/networks/default",
                    access_configs=[compute_v1.AccessConfig()],
                )
            ],
        )
        
        operation = clients["compute"].insert(
            project=GCP_PROJECT_ID,
            zone=z,
            instance_resource=instance,
        )
        operation.result(timeout=300)
        
        return f"✓ VM '{instance_name}' created successfully in zone {z}"
    except Exception as e:
        return f"❌ Error creating VM: {str(e)}"


@tool
def delete_compute_instance(instance_name: str, zone: str = None) -> str:
    """
    Delete a Compute Engine VM instance.
    WARNING: This operation is destructive and cannot be undone.
    
    Args:
        instance_name: Name of the VM to delete
        zone: GCP zone (default: us-central1-a)
    
    Returns:
        Deletion status
    """
    z = zone or GCP_ZONE
    try:
        clients = _get_gcp_clients()
        operation = clients["compute"].delete(
            project=GCP_PROJECT_ID,
            zone=z,
            resource=instance_name,
        )
        operation.result(timeout=300)
        return f"✓ VM '{instance_name}' deleted successfully"
    except Exception as e:
        return f"❌ Error deleting VM: {str(e)}"


# ============================================================================
# CLOUD STORAGE TOOLS
# ============================================================================

@tool
def list_storage_buckets() -> str:
    """
    List all Cloud Storage buckets in the project.
    
    Returns:
        Formatted list of buckets with details
    """
    try:
        clients = _get_gcp_clients()
        buckets = clients["storage"].list_buckets(project=GCP_PROJECT_ID)
        
        result_lines = ["✓ Cloud Storage Buckets:"]
        for bucket in buckets:
            result_lines.append(f"  📦 {bucket.name}")
            result_lines.append(f"     Location: {bucket.location}, Class: {bucket.storage_class}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No buckets found."
    except Exception as e:
        return f"❌ Error listing buckets: {str(e)}"


@tool
def create_storage_bucket(
    bucket_name: str,
    location: str = "US",
    storage_class: str = "STANDARD"
) -> str:
    """
    Create a new Cloud Storage bucket.
    
    Args:
        bucket_name: Bucket name (must be globally unique, lowercase, no underscores)
        location: Location (US, EU, ASIA, us-central1, europe-west1, etc.)
        storage_class: STANDARD, NEARLINE, COLDLINE, or ARCHIVE
    
    Returns:
        Creation status
    """
    try:
        clients = _get_gcp_clients()
        bucket = storage.Bucket(
            client=clients["storage"],
            name=bucket_name,
            location=location,
            storage_class=storage_class,
        )
        bucket.create(project=GCP_PROJECT_ID)
        return f"✓ Bucket '{bucket_name}' created in {location}"
    except Exception as e:
        return f"❌ Error creating bucket: {str(e)}"


@tool
def list_bucket_objects(bucket_name: str, prefix: str = "") -> str:
    """
    List objects in a Cloud Storage bucket.
    
    Args:
        bucket_name: Name of the bucket
        prefix: Optional folder prefix (e.g., 'data/uploads/')
    
    Returns:
        List of objects with sizes and dates
    """
    try:
        clients = _get_gcp_clients()
        bucket = clients["storage"].bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix, max_results=50))
        
        result_lines = [f"✓ Objects in bucket '{bucket_name}'{' (prefix: ' + prefix + ')' if prefix else ''}:"]
        for blob in blobs:
            size_mb = blob.size / (1024 * 1024) if blob.size else 0
            result_lines.append(f"  📄 {blob.name} ({size_mb:.2f} MB)")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No objects found."
    except Exception as e:
        return f"❌ Error listing objects: {str(e)}"


@tool
def delete_storage_bucket(bucket_name: str) -> str:
    """
    Delete a Cloud Storage bucket (must be empty).
    
    Args:
        bucket_name: Name of the bucket to delete
    
    Returns:
        Deletion status
    """
    try:
        clients = _get_gcp_clients()
        bucket = clients["storage"].bucket(bucket_name)
        bucket.delete()
        return f"✓ Bucket '{bucket_name}' deleted successfully"
    except Exception as e:
        return f"❌ Error deleting bucket: {str(e)}"


# ============================================================================
# CLOUD SQL TOOLS
# ============================================================================

@tool
def list_sql_instances() -> str:
    """
    List all Cloud SQL instances in the project.
    
    Returns:
        List of SQL instances with configurations
    """
    try:
        clients = _get_gcp_clients()
        request = sql_v1.SqlInstancesListRequest(project=GCP_PROJECT_ID)
        result = clients["sql"].list(request=request)
        
        result_lines = ["✓ Cloud SQL Instances:"]
        for instance in result.items:
            status_emoji = "🟢" if instance.state == "RUNNABLE" else "⚪"
            result_lines.append(f"  {status_emoji} {instance.name}")
            result_lines.append(f"     Version: {instance.database_version}, Region: {instance.region}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No instances found."
    except Exception as e:
        return f"❌ Error listing SQL instances: {str(e)}"


# ============================================================================
# BIGQUERY TOOLS
# ============================================================================

@tool
def list_bigquery_datasets() -> str:
    """
    List all BigQuery datasets in the project.
    
    Returns:
        List of datasets with details
    """
    try:
        clients = _get_gcp_clients()
        datasets = list(clients["bigquery"].list_datasets())
        
        result_lines = ["✓ BigQuery Datasets:"]
        for dataset in datasets:
            result_lines.append(f"  📊 {dataset.dataset_id}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No datasets found."
    except Exception as e:
        return f"❌ Error listing datasets: {str(e)}"


@tool
def create_bigquery_dataset(dataset_id: str, location: str = "US") -> str:
    """
    Create a new BigQuery dataset.
    
    Args:
        dataset_id: Dataset ID (lowercase, alphanumeric and underscores only)
        location: Location (US, EU, asia-northeast1, etc.)
    
    Returns:
        Creation status
    """
    try:
        clients = _get_gcp_clients()
        from google.cloud.bigquery import DatasetReference, DatasetListItem
        
        dataset_ref = f"{GCP_PROJECT_ID}.{dataset_id}"
        dataset = bigquery.Dataset(dataset_ref)
        dataset.location = location
        
        dataset = clients["bigquery"].create_dataset(dataset, exists_ok=False, timeout=30)
        return f"✓ Dataset '{dataset_id}' created in {location}"
    except Exception as e:
        return f"❌ Error creating dataset: {str(e)}"


# ============================================================================
# UNIVERSAL GCP OPERATIONS TOOL
# ============================================================================

@tool
def gcp_universal_operation(
    service: str,
    operation: str,
    params: dict = None
) -> str:
    """
    Universal GCP operation executor - handles any GCP service operation.
    
    Args:
        service: GCP service (compute, storage, sql, bigquery, run, functions, etc.)
        operation: Operation name (list, create, delete, update, describe, etc.)
        params: Operation-specific parameters as dictionary
    
    Returns:
        Operation result or error message
    
    Examples:
        - gcp_universal_operation("compute", "list_instances", {"zone": "us-central1-a"})
        - gcp_universal_operation("storage", "list_buckets", {})
        - gcp_universal_operation("bigquery", "list_datasets", {})
    """
    params = params or {}
    
    try:
        operation_lower = operation.lower()
        
        if service.lower() == "compute":
            if operation_lower == "list_instances":
                return list_compute_instances.invoke(params)
            elif operation_lower == "create_instance":
                return create_compute_instance.invoke(params)
            elif operation_lower == "delete_instance":
                return delete_compute_instance.invoke(params)
        
        elif service.lower() == "storage":
            if operation_lower == "list_buckets":
                return list_storage_buckets.invoke({})
            elif operation_lower == "create_bucket":
                return create_storage_bucket.invoke(params)
            elif operation_lower == "list_objects":
                return list_bucket_objects.invoke(params)
            elif operation_lower == "delete_bucket":
                return delete_storage_bucket.invoke(params)
        
        elif service.lower() == "sql":
            if operation_lower == "list_instances":
                return list_sql_instances.invoke({})
        
        elif service.lower() == "bigquery":
            if operation_lower == "list_datasets":
                return list_bigquery_datasets.invoke({})
            elif operation_lower == "create_dataset":
                return create_bigquery_dataset.invoke(params)
        
        return f"⚠️ Unknown operation: {service}.{operation}"
    
    except Exception as e:
        return f"❌ Error executing operation: {str(e)}"


# ============================================================================
# LANGCHAIN AGENT SETUP
# ============================================================================

def create_gcp_agent():
    """
    Create and return the LangChain GCP agent.
    Uses OpenAI's GPT model with tool calling capabilities.
    """
    
    # Define all available tools
    tools = [
        list_compute_instances,
        create_compute_instance,
        delete_compute_instance,
        list_storage_buckets,
        create_storage_bucket,
        list_bucket_objects,
        delete_storage_bucket,
        list_sql_instances,
        list_bigquery_datasets,
        create_bigquery_dataset,
        gcp_universal_operation,
    ]
    
    # Initialize LLM (using OpenAI, can switch to other providers)
    llm = ChatOpenAI(
        model="gpt-4",
        temperature=0,
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # Create system prompt
    system_prompt = f"""
You are an expert Google Cloud Platform (GCP) operations assistant.
Your role is to help users manage their GCP resources efficiently.

Current GCP Project: {GCP_PROJECT_ID}
Default Region: {GCP_REGION}
Default Zone: {GCP_ZONE}

When users request GCP operations:
1. Understand their intent (list, create, delete, update resources)
2. Call the appropriate tools with necessary parameters
3. Provide clear, actionable responses
4. Warn users about destructive operations (delete, etc.)
5. Suggest best practices for GCP resource management

Available services:
- Compute Engine: VMs, instances, disks
- Cloud Storage: Buckets, objects, data management
- Cloud SQL: Managed databases
- BigQuery: Data warehousing and analytics
- Cloud Functions: Serverless compute
- Cloud Run: Containerized applications

Always be helpful and provide context for your responses.
"""
    
    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    
    # Create agent
    agent = create_tool_calling_agent(llm, tools, prompt)
    
    # Create agent executor
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
        handle_parsing_errors=True,
        max_iterations=10,
    )
    
    return agent_executor


def run_agent(user_input: str, chat_history: list = None) -> str:
    """
    Execute the GCP agent with a user prompt.
    
    Args:
        user_input: User's natural language request
        chat_history: Optional conversation history for context
    
    Returns:
        Agent's response as string
    """
    chat_history = chat_history or []
    agent = create_gcp_agent()
    
    try:
        response = agent.invoke({
            "input": user_input,
            "chat_history": chat_history,
        })
        return response.get("output", "No response generated")
    except Exception as e:
        return f"❌ Agent error: {str(e)}"


# ============================================================================
# DEMO / MAIN
# ============================================================================

if __name__ == "__main__":
    print("=" * 80)
    print("🚀 GCP LangChain Agent - Universal Operations Handler")
    print("=" * 80)
    print(f"Project: {GCP_PROJECT_ID}")
    print(f"Region: {GCP_REGION}")
    print(f"Zone: {GCP_ZONE}")
    print("=" * 80)
    
    # Example prompts
    example_prompts = [
        "List all my Compute Engine instances in us-central1-a",
        "Show me all Cloud Storage buckets and what's in them",
        "List my BigQuery datasets",
        "Create a new storage bucket called 'my-data-bucket' in the US",
    ]
    
    print("\n📋 Example Operations:")
    for i, prompt in enumerate(example_prompts, 1):
        print(f"  {i}. {prompt}")
    
    print("\n" + "=" * 80)
    print("Running sample GCP operations...")
    print("=" * 80 + "\n")
    
    # Run first example
    test_prompt = "List all my Compute Engine instances"
    print(f"💬 User: {test_prompt}")
    print("-" * 80)
    result = run_agent(test_prompt)
    print(f"🤖 Agent: {result}")
    print("=" * 80)
