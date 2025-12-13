"""
GCP Agent for SkyOps - Manages Google Cloud Platform resources using Strands Agent Framework
Similar to skyops_agent.py but interacts with GCP services instead of AWS

Features:
  - Manage Compute Engine instances (VMs)
  - Cloud Storage buckets and objects
  - Cloud SQL databases
  - App Engine applications
  - Cloud Functions
  - Monitor resources and projects
  - Auto-answer interactive prompts with "y"
"""

from strands import Agent, tool
import json
import os
import sys
import io
import builtins
import importlib
import contextlib
import subprocess

# Ensure GCP project ID and region are set
os.environ.setdefault("GCP_PROJECT_ID", os.getenv("GCP_PROJECT_ID", ""))
os.environ.setdefault("GCP_REGION", "us-central1")
os.environ.setdefault("GCP_ZONE", "us-central1-a")

# Import Google Cloud SDK modules
try:
    from google.cloud import compute_v1
    from google.cloud import storage
    from google.cloud import sql_v1
    from google.cloud import appengine_admin_v1
    from google.cloud import functions_v1
    from google.auth import default
except ImportError:
    raise ImportError(
        "Google Cloud SDK not installed. Run: .venv\\Scripts\\pip install google-cloud-compute "
        "google-cloud-storage google-cloud-sql google-cloud-appengine-admin google-cloud-functions"
    )


# ============================================================================
# GLOBAL HELPERS
# ============================================================================

def _get_gcp_clients():
    """Initialize GCP SDK clients with credentials."""
    project_id = os.getenv("GCP_PROJECT_ID")
    if not project_id:
        raise ValueError("GCP_PROJECT_ID environment variable not set")
    
    credentials, _ = default()
    return {
        "project_id": project_id,
        "credentials": credentials,
        "compute": compute_v1.InstancesClient(),
        "storage": storage.Client(),
        "sql": sql_v1.SqlInstancesServiceClient(),
        "appengine": appengine_admin_v1.AppEngineServiceClient(),
        "functions": functions_v1.CloudFunctionsServiceClient(),
    }


# ============================================================================
# COMPUTE ENGINE / VM TOOLS
# ============================================================================

@tool
def list_vms(zone: str = None, project_id: str = None) -> str:
    """
    List all Compute Engine VM instances in a zone.
    Returns VM names, IDs, statuses, and details.
    """
    z = zone or os.getenv("GCP_ZONE", "us-central1-a")
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    
    if not proj:
        return "Project ID not specified and GCP_PROJECT_ID not set"
    
    try:
        clients = _get_gcp_clients()
        request = compute_v1.ListInstancesRequest(
            project=proj,
            zone=z,
        )
        instances = clients["compute"].list(request=request)
        
        result_lines = [f"Compute Engine Instances in zone '{z}':"]
        for vm in instances:
            result_lines.append(f"  - Name: {vm.name}")
            result_lines.append(f"    ID: {vm.id}")
            result_lines.append(f"    Status: {vm.status}")
            result_lines.append(f"    Machine Type: {vm.machine_type.split('/')[-1] if vm.machine_type else 'N/A'}")
            result_lines.append(f"    Internal IP: {vm.network_interfaces[0].network_ip if vm.network_interfaces else 'N/A'}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No instances found"
    except Exception as e:
        return f"Error listing VMs: {e}"


@tool
def create_vm(instance_name: str, zone: str = None, machine_type: str = "n1-standard-1",
              image_family: str = "debian-11", project_id: str = None) -> str:
    """
    Create a Compute Engine VM instance.
    
    Args:
      instance_name: Name of the VM instance
      zone: GCP zone (default: GCP_ZONE env var)
      machine_type: Machine type (n1-standard-1, e2-medium, n2-highmem-2, etc.)
      image_family: Image family (debian-11, ubuntu-2004, windows-server-2019, etc.)
      project_id: GCP project ID
    
    Returns: VM creation status and details
    """
    z = zone or os.getenv("GCP_ZONE", "us-central1-a")
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        
        # Build the VM configuration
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
        
        # Create the instance
        operation = clients["compute"].insert(
            project=proj,
            zone=z,
            instance_resource=instance,
        )
        
        # Wait for operation to complete
        operation.result(timeout=300)
        
        return f"VM '{instance_name}' created successfully in zone '{z}'"
    except Exception as e:
        return f"Error creating VM: {e}"


@tool
def delete_vm(instance_name: str, zone: str = None, project_id: str = None) -> str:
    """
    Delete a Compute Engine VM instance.
    WARNING: This operation is destructive.
    """
    z = zone or os.getenv("GCP_ZONE", "us-central1-a")
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        operation = clients["compute"].delete(
            project=proj,
            zone=z,
            resource=instance_name,
        )
        operation.result(timeout=300)
        return f"VM '{instance_name}' deleted successfully"
    except Exception as e:
        return f"Error deleting VM: {e}"


@tool
def get_vm_status(instance_name: str, zone: str = None, project_id: str = None) -> str:
    """
    Get the current status of a Compute Engine VM instance.
    """
    z = zone or os.getenv("GCP_ZONE", "us-central1-a")
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        request = compute_v1.GetInstanceRequest(
            project=proj,
            zone=z,
            resource=instance_name,
        )
        instance = clients["compute"].get(request=request)
        
        result_lines = [
            f"VM: {instance.name}",
            f"Status: {instance.status}",
            f"Machine Type: {instance.machine_type.split('/')[-1] if instance.machine_type else 'N/A'}",
            f"Zone: {instance.zone.split('/')[-1] if instance.zone else 'N/A'}",
        ]
        
        if instance.network_interfaces:
            result_lines.append(f"Internal IP: {instance.network_interfaces[0].network_ip}")
            if instance.network_interfaces[0].access_configs:
                result_lines.append(f"External IP: {instance.network_interfaces[0].access_configs[0].nat_ip}")
        
        return "\n".join(result_lines)
    except Exception as e:
        return f"Error getting VM status: {e}"


# ============================================================================
# CLOUD STORAGE TOOLS
# ============================================================================

@tool
def list_buckets(project_id: str = None) -> str:
    """
    List all Cloud Storage buckets in a project.
    """
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        buckets = clients["storage"].list_buckets(project=proj)
        
        result_lines = [f"Cloud Storage Buckets in project '{proj}':"]
        for bucket in buckets:
            result_lines.append(f"  - Name: {bucket.name}")
            result_lines.append(f"    Location: {bucket.location}")
            result_lines.append(f"    Storage Class: {bucket.storage_class}")
            result_lines.append(f"    Created: {bucket.time_created}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No buckets found"
    except Exception as e:
        return f"Error listing buckets: {e}"


@tool
def create_bucket(bucket_name: str, location: str = "US", 
                  storage_class: str = "STANDARD", project_id: str = None) -> str:
    """
    Create a Cloud Storage bucket.
    
    Args:
      bucket_name: Name of the bucket (must be globally unique, lowercase)
      location: Location (US, EU, ASIA, us-central1, europe-west1, etc.)
      storage_class: Storage class (STANDARD, NEARLINE, COLDLINE, ARCHIVE)
      project_id: GCP project ID
    
    Returns: Creation status
    """
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        bucket = storage.Bucket(
            client=clients["storage"],
            name=bucket_name,
            location=location,
            storage_class=storage_class,
        )
        bucket.create(project=proj)
        return f"Bucket '{bucket_name}' created successfully in location '{location}'"
    except Exception as e:
        return f"Error creating bucket: {e}"


@tool
def delete_bucket(bucket_name: str, project_id: str = None) -> str:
    """
    Delete a Cloud Storage bucket (must be empty).
    """
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        bucket = clients["storage"].bucket(bucket_name)
        bucket.delete()
        return f"Bucket '{bucket_name}' deleted successfully"
    except Exception as e:
        return f"Error deleting bucket: {e}"


@tool
def list_objects(bucket_name: str, prefix: str = "", project_id: str = None) -> str:
    """
    List objects in a Cloud Storage bucket.
    
    Args:
      bucket_name: Name of the bucket
      prefix: Optional prefix filter (e.g., 'folder/')
      project_id: GCP project ID
    
    Returns: List of objects with details
    """
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        bucket = clients["storage"].bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix, max_results=100))
        
        result_lines = [f"Objects in bucket '{bucket_name}' (prefix: '{prefix}'):"]
        for blob in blobs:
            result_lines.append(f"  - Name: {blob.name}")
            result_lines.append(f"    Size: {blob.size} bytes")
            result_lines.append(f"    Updated: {blob.updated}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No objects found"
    except Exception as e:
        return f"Error listing objects: {e}"


# ============================================================================
# CLOUD SQL TOOLS
# ============================================================================

@tool
def list_sql_instances(project_id: str = None) -> str:
    """
    List all Cloud SQL instances in a project.
    """
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        request = sql_v1.SqlInstancesListRequest(project=proj)
        result = clients["sql"].list(request=request)
        
        result_lines = [f"Cloud SQL Instances in project '{proj}':"]
        for instance in result.items:
            result_lines.append(f"  - Name: {instance.name}")
            result_lines.append(f"    Database Version: {instance.database_version}")
            result_lines.append(f"    State: {instance.state}")
            result_lines.append(f"    Region: {instance.region}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No instances found"
    except Exception as e:
        return f"Error listing SQL instances: {e}"


@tool
def create_sql_instance(instance_id: str, database_version: str = "MYSQL_8_0",
                        tier: str = "db-f1-micro", region: str = None, 
                        project_id: str = None) -> str:
    """
    Create a Cloud SQL instance.
    
    Args:
      instance_id: Instance ID (must be unique in project)
      database_version: MySQL/PostgreSQL version (MYSQL_8_0, MYSQL_5_7, POSTGRES_13, etc.)
      tier: Machine type (db-f1-micro, db-g1-small, db-n1-standard-1, etc.)
      region: Region (us-central1, us-west1, europe-west1, etc.)
      project_id: GCP project ID
    
    Returns: Creation status
    """
    reg = region or os.getenv("GCP_REGION", "us-central1")
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        
        instance = sql_v1.DatabaseInstance(
            name=instance_id,
            database_version=database_version,
            region=reg,
            settings=sql_v1.Settings(
                tier=tier,
                backup_configuration=sql_v1.BackupConfiguration(enabled=True),
            ),
        )
        
        request = sql_v1.SqlInstancesInsertRequest(
            project=proj,
            body=instance,
        )
        operation = clients["sql"].insert(request=request)
        
        return f"Cloud SQL instance '{instance_id}' creation initiated in region '{reg}'"
    except Exception as e:
        return f"Error creating SQL instance: {e}"


# ============================================================================
# APP ENGINE TOOLS
# ============================================================================

@tool
def describe_app(project_id: str = None) -> str:
    """
    Describe the App Engine application for a project.
    """
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        request = appengine_admin_v1.GetApplicationRequest(name=f"apps/{proj}")
        app = clients["appengine"].get_application(request=request)
        
        result_lines = [
            f"App Engine Application: {app.id}",
            f"Location ID: {app.location_id}",
            f"Authentication: {app.auth_domain}",
            f"Default Hostname: {app.default_hostname}",
        ]
        
        return "\n".join(result_lines)
    except Exception as e:
        return f"Error describing app: {e}"


@tool
def list_services(project_id: str = None) -> str:
    """
    List all App Engine services.
    """
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        request = appengine_admin_v1.ListServicesRequest(parent=f"apps/{proj}")
        services = clients["appengine"].list_services(request=request)
        
        result_lines = [f"App Engine Services in project '{proj}':"]
        for svc in services.services:
            result_lines.append(f"  - ID: {svc.id}")
            result_lines.append(f"    Split Traffic: {svc.split_traffic}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No services found"
    except Exception as e:
        return f"Error listing services: {e}"


# ============================================================================
# CLOUD FUNCTIONS TOOLS
# ============================================================================

@tool
def list_functions(region: str = None, project_id: str = None) -> str:
    """
    List Cloud Functions in a region.
    """
    reg = region or os.getenv("GCP_REGION", "us-central1")
    proj = project_id or os.getenv("GCP_PROJECT_ID")
    
    if not proj:
        return "Project ID not specified"
    
    try:
        clients = _get_gcp_clients()
        request = functions_v1.ListFunctionsRequest(
            parent=f"projects/{proj}/locations/{reg}"
        )
        functions = clients["functions"].list_functions(request=request)
        
        result_lines = [f"Cloud Functions in {reg}:"]
        for func in functions.functions:
            result_lines.append(f"  - Name: {func.name}")
            result_lines.append(f"    Runtime: {func.runtime}")
            result_lines.append(f"    Status: {func.status}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No functions found"
    except Exception as e:
        return f"Error listing functions: {e}"


# ============================================================================
# TEXT EXTRACTION & AUTO-YES HANDLING
# ============================================================================

def _extract_text(result):
    """Extract human-readable text from nested agent response structures."""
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
    """Patch common interactive prompts to auto-answer 'y'."""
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
    
    # questionary.confirm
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
    
    # subprocess.run
    try:
        origs["subprocess.run"] = subprocess.run
        
        def _run_wrapper(*p_args, **p_kwargs):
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
        # restore all originals
        for k, v in origs.items():
            try:
                mod_name, attr = k.split(".", 1)
            except ValueError:
                continue
            try:
                mod = importlib.import_module(mod_name)
                setattr(mod, attr, v)
            except Exception:
                if k == "builtins.input":
                    builtins.input = v
                elif k == "sys.stdin":
                    sys.stdin = v


# ============================================================================
# AGENT SETUP
# ============================================================================

# Create the GCP Agent with tools
agent = Agent(
    tools=[
        # Compute Engine tools
        list_vms,
        create_vm,
        delete_vm,
        get_vm_status,
        # Cloud Storage tools
        list_buckets,
        create_bucket,
        delete_bucket,
        list_objects,
        # Cloud SQL tools
        list_sql_instances,
        create_sql_instance,
        # App Engine tools
        describe_app,
        list_services,
        # Cloud Functions tools
        list_functions,
    ]
)


def run_agent(message: str) -> str:
    """
    Execute the GCP agent with `message` and return a human-readable string.
    Auto-answers interactive prompts with "y" during execution.
    """
    try:
        agent_obj = globals().get("agent")
        if agent_obj is None:
            return "Agent is not initialized in gcp_agent.py"
        
        with _auto_yes_context():
            result = agent_obj(message) if callable(agent_obj) else agent_obj
        
        return _extract_text(result)
    except Exception as e:
        return f"Agent runtime error: {e}"


# ============================================================================
# DEMO / MAIN
# ============================================================================

if __name__ == "__main__":
    # Example usage
    message = """
    I have several GCP management requests:
    
    1. List all Compute Engine instances in my project.
    2. List all Cloud Storage buckets.
    3. Describe my App Engine application.
    4. List Cloud Functions in the us-central1 region.
    5. List all Cloud SQL instances.
    
    Please help me manage these GCP resources.
    """
    print(run_agent(message))
