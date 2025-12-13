"""
Azure Agent for SkyOps - Manages Microsoft Azure resources using Strands Agent Framework
Similar to skyops_agent.py but interacts with Azure services instead of AWS

Features:
  - List/Create/Delete Azure VMs
  - Manage Azure Storage Accounts & Blobs
  - Deploy App Services
  - Manage Azure SQL Databases
  - Monitor resource groups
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

# Ensure Azure default region/resource group is set
os.environ.setdefault("AZURE_SUBSCRIPTION_ID", os.getenv("AZURE_SUBSCRIPTION_ID", ""))
os.environ.setdefault("AZURE_RESOURCE_GROUP", "skyops-rg")
os.environ.setdefault("AZURE_REGION", "eastus")

# Import Azure SDK modules
try:
    from azure.identity import DefaultAzureCredential
    from azure.mgmt.compute import ComputeManagementClient
    from azure.mgmt.storage import StorageManagementClient
    from azure.mgmt.resource import ResourceManagementClient
    from azure.mgmt.web import WebSiteManagementClient
    from azure.mgmt.sql import SqlManagementClient
    from azure.storage.blob import BlobServiceClient
except ImportError:
    raise ImportError(
        "Azure SDK not installed. Run: .venv\\Scripts\\pip install azure-identity "
        "azure-mgmt-compute azure-mgmt-storage azure-mgmt-resource azure-mgmt-web "
        "azure-mgmt-sql azure-storage-blob"
    )


# ============================================================================
# GLOBAL HELPERS
# ============================================================================

def _get_azure_clients():
    """Initialize Azure SDK clients with credentials."""
    credential = DefaultAzureCredential()
    subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID")
    if not subscription_id:
        raise ValueError("AZURE_SUBSCRIPTION_ID environment variable not set")
    return {
        "credential": credential,
        "subscription_id": subscription_id,
        "compute": ComputeManagementClient(credential, subscription_id),
        "storage": StorageManagementClient(credential, subscription_id),
        "resource": ResourceManagementClient(credential, subscription_id),
        "web": WebSiteManagementClient(credential, subscription_id),
        "sql": SqlManagementClient(credential, subscription_id),
    }


# ============================================================================
# COMPUTE / VM TOOLS
# ============================================================================

@tool
def list_vms(resource_group: str = None) -> str:
    """
    List all Azure Virtual Machines in a resource group.
    Returns VM names, IDs, states, and details.
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    if not rg:
        return "Resource group not specified and AZURE_RESOURCE_GROUP not set"
    
    try:
        clients = _get_azure_clients()
        vms = clients["compute"].virtual_machines.list(rg)
        
        result_lines = [f"Virtual Machines in resource group '{rg}':"]
        for vm in vms:
            result_lines.append(f"  - Name: {vm.name}")
            result_lines.append(f"    ID: {vm.id}")
            result_lines.append(f"    Location: {vm.location}")
            result_lines.append(f"    Type: {vm.vm_size if hasattr(vm, 'vm_size') else 'N/A'}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No VMs found"
    except Exception as e:
        return f"Error listing VMs: {e}"


@tool
def create_vm(vm_name: str, resource_group: str = None, image: str = "UbuntuLTS", 
              vm_size: str = "Standard_B1s") -> str:
    """
    Create an Azure Virtual Machine.
    
    Args:
      vm_name: Name of the VM
      resource_group: Target resource group (default: AZURE_RESOURCE_GROUP env var)
      image: Image name (UbuntuLTS, WindowsServer2022, etc.)
      vm_size: VM size (Standard_B1s, Standard_D2s_v3, etc.)
    
    Returns: VM creation status and details
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    region = os.getenv("AZURE_REGION", "eastus")
    
    if not rg:
        return "Resource group not specified"
    
    try:
        clients = _get_azure_clients()
        
        # Define VM configuration
        vm_config = {
            "location": region,
            "os_profile": {
                "computer_name": vm_name,
                "admin_username": "azureuser",
                "admin_password": "P@ssw0rd1234!",  # WARNING: Use strong password; store in KeyVault
            },
            "hardware_profile": {"vm_size": vm_size},
            "storage_profile": {
                "image_reference": {
                    "publisher": "Canonical" if "Ubuntu" in image else "MicrosoftWindowsServer",
                    "offer": "UbuntuServer" if "Ubuntu" in image else "WindowsServer",
                    "sku": "18.04-LTS" if "Ubuntu" in image else "2022-Datacenter",
                    "version": "latest",
                }
            },
        }
        
        # Create the VM (async operation)
        async_vm = clients["compute"].virtual_machines.begin_create_or_update(
            rg, vm_name, vm_config
        )
        vm = async_vm.result()
        
        return f"VM '{vm_name}' created successfully.\nID: {vm.id}\nLocation: {vm.location}"
    except Exception as e:
        return f"Error creating VM: {e}"


@tool
def delete_vm(vm_name: str, resource_group: str = None, force: bool = False) -> str:
    """
    Delete an Azure Virtual Machine.
    
    Args:
      vm_name: Name of the VM to delete
      resource_group: Target resource group
      force: If True, delete without waiting for confirmation
    
    Returns: Deletion status
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    if not rg:
        return "Resource group not specified"
    
    try:
        clients = _get_azure_clients()
        async_op = clients["compute"].virtual_machines.begin_delete(rg, vm_name)
        async_op.wait()
        return f"VM '{vm_name}' deleted successfully"
    except Exception as e:
        return f"Error deleting VM: {e}"


@tool
def get_vm_status(vm_name: str, resource_group: str = None) -> str:
    """
    Get the current status of an Azure VM (running, deallocated, etc.).
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    if not rg:
        return "Resource group not specified"
    
    try:
        clients = _get_azure_clients()
        vm = clients["compute"].virtual_machines.get(rg, vm_name)
        # To get runtime status, use instance_view
        instance_view = clients["compute"].virtual_machines.instance_view(rg, vm_name)
        statuses = instance_view.statuses if hasattr(instance_view, 'statuses') else []
        
        result_lines = [
            f"VM: {vm.name}",
            f"Location: {vm.location}",
            f"Size: {vm.vm_size}",
            "Statuses:",
        ]
        for status in statuses:
            result_lines.append(f"  - {status.code}: {status.display_status}")
        
        return "\n".join(result_lines)
    except Exception as e:
        return f"Error getting VM status: {e}"


# ============================================================================
# STORAGE TOOLS
# ============================================================================

@tool
def list_storage_accounts(resource_group: str = None) -> str:
    """
    List all Azure Storage Accounts in a resource group.
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    if not rg:
        return "Resource group not specified"
    
    try:
        clients = _get_azure_clients()
        accounts = clients["storage"].storage_accounts.list_by_resource_group(rg)
        
        result_lines = [f"Storage Accounts in resource group '{rg}':"]
        for acc in accounts:
            result_lines.append(f"  - Name: {acc.name}")
            result_lines.append(f"    ID: {acc.id}")
            result_lines.append(f"    Location: {acc.location}")
            result_lines.append(f"    Kind: {acc.kind}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No storage accounts found"
    except Exception as e:
        return f"Error listing storage accounts: {e}"


@tool
def create_storage_account(account_name: str, resource_group: str = None, 
                           account_type: str = "Standard_LRS") -> str:
    """
    Create an Azure Storage Account.
    
    Args:
      account_name: Name of the storage account (must be globally unique, lowercase)
      resource_group: Target resource group
      account_type: SKU (Standard_LRS, Standard_GRS, Premium_LRS, etc.)
    
    Returns: Creation status
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    region = os.getenv("AZURE_REGION", "eastus")
    
    if not rg:
        return "Resource group not specified"
    
    try:
        clients = _get_azure_clients()
        
        storage_config = {
            "location": region,
            "sku": {"name": account_type},
            "kind": "StorageV2",
        }
        
        async_op = clients["storage"].storage_accounts.begin_create(rg, account_name, storage_config)
        account = async_op.result()
        
        return f"Storage Account '{account_name}' created successfully.\nID: {account.id}"
    except Exception as e:
        return f"Error creating storage account: {e}"


@tool
def delete_storage_account(account_name: str, resource_group: str = None) -> str:
    """
    Delete an Azure Storage Account.
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    if not rg:
        return "Resource group not specified"
    
    try:
        clients = _get_azure_clients()
        clients["storage"].storage_accounts.delete(rg, account_name)
        return f"Storage Account '{account_name}' deleted successfully"
    except Exception as e:
        return f"Error deleting storage account: {e}"


@tool
def list_blobs(account_name: str, container_name: str, resource_group: str = None) -> str:
    """
    List blobs in an Azure Storage Container.
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    if not rg or not account_name or not container_name:
        return "Resource group, account name, or container name not specified"
    
    try:
        clients = _get_azure_clients()
        # Get storage account keys
        keys = clients["storage"].storage_accounts.list_keys(rg, account_name)
        connection_string = f"DefaultEndpointsProtocol=https;AccountName={account_name};AccountKey={keys.keys[0].value};EndpointSuffix=core.windows.net"
        
        blob_client = BlobServiceClient.from_connection_string(connection_string)
        container_client = blob_client.get_container_client(container_name)
        
        blobs = container_client.list_blobs()
        result_lines = [f"Blobs in container '{container_name}':"]
        for blob in blobs:
            result_lines.append(f"  - {blob.name} (Size: {blob.size} bytes)")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No blobs found"
    except Exception as e:
        return f"Error listing blobs: {e}"


# ============================================================================
# RESOURCE GROUP TOOLS
# ============================================================================

@tool
def list_resource_groups() -> str:
    """
    List all resource groups in the subscription.
    """
    try:
        clients = _get_azure_clients()
        rgs = clients["resource"].resource_groups.list()
        
        result_lines = ["Resource Groups:"]
        for rg in rgs:
            result_lines.append(f"  - Name: {rg.name}")
            result_lines.append(f"    Location: {rg.location}")
            result_lines.append(f"    ID: {rg.id}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No resource groups found"
    except Exception as e:
        return f"Error listing resource groups: {e}"


@tool
def create_resource_group(rg_name: str, location: str = None) -> str:
    """
    Create an Azure Resource Group.
    """
    loc = location or os.getenv("AZURE_REGION", "eastus")
    
    try:
        clients = _get_azure_clients()
        rg_config = {"location": loc}
        rg = clients["resource"].resource_groups.create_or_update(rg_name, rg_config)
        return f"Resource Group '{rg_name}' created in {rg.location}"
    except Exception as e:
        return f"Error creating resource group: {e}"


@tool
def delete_resource_group(rg_name: str) -> str:
    """
    Delete an Azure Resource Group and all its resources.
    WARNING: This is destructive and cannot be undone.
    """
    try:
        clients = _get_azure_clients()
        async_op = clients["resource"].resource_groups.begin_delete(rg_name)
        async_op.wait()
        return f"Resource Group '{rg_name}' deleted successfully"
    except Exception as e:
        return f"Error deleting resource group: {e}"


# ============================================================================
# APP SERVICE TOOLS
# ============================================================================

@tool
def list_app_services(resource_group: str = None) -> str:
    """
    List all Azure App Services in a resource group.
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    if not rg:
        return "Resource group not specified"
    
    try:
        clients = _get_azure_clients()
        apps = clients["web"].web_apps.list_by_resource_group(rg)
        
        result_lines = [f"App Services in resource group '{rg}':"]
        for app in apps:
            result_lines.append(f"  - Name: {app.name}")
            result_lines.append(f"    URL: https://{app.default_host_name}")
            result_lines.append(f"    ID: {app.id}")
        
        return "\n".join(result_lines) if len(result_lines) > 1 else "No app services found"
    except Exception as e:
        return f"Error listing app services: {e}"


@tool
def create_app_service(app_name: str, resource_group: str = None, 
                       runtime: str = "PYTHON|3.9") -> str:
    """
    Create an Azure App Service (web app).
    
    Args:
      app_name: Name of the app service
      resource_group: Target resource group
      runtime: Runtime stack (PYTHON|3.9, NODE|18, DOTNET|6.0, etc.)
    
    Returns: Creation status
    """
    rg = resource_group or os.getenv("AZURE_RESOURCE_GROUP")
    region = os.getenv("AZURE_REGION", "eastus")
    
    if not rg:
        return "Resource group not specified"
    
    try:
        clients = _get_azure_clients()
        
        # First create an App Service Plan
        plan_name = f"{app_name}-plan"
        plan_config = {
            "location": region,
            "sku": {
                "name": "B1",  # Basic tier
                "tier": "Basic",
            },
            "reserved": True if "PYTHON" in runtime or "NODE" in runtime else False,
        }
        
        plan_async = clients["web"].app_service_plans.begin_create_or_update(rg, plan_name, plan_config)
        plan = plan_async.result()
        
        # Now create the app service
        app_config = {
            "location": region,
            "server_farm_id": plan.id,
            "site_config": {
                "linux_fx_version": runtime if "PYTHON" in runtime or "NODE" in runtime else None,
            },
        }
        
        app_async = clients["web"].web_apps.begin_create_or_update(rg, app_name, app_config)
        app = app_async.result()
        
        return f"App Service '{app_name}' created successfully.\nURL: https://{app.default_host_name}"
    except Exception as e:
        return f"Error creating app service: {e}"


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

# Create the Azure Agent with tools
agent = Agent(
    tools=[
        # Compute/VM tools
        list_vms,
        create_vm,
        delete_vm,
        get_vm_status,
        # Storage tools
        list_storage_accounts,
        create_storage_account,
        delete_storage_account,
        list_blobs,
        # Resource Group tools
        list_resource_groups,
        create_resource_group,
        delete_resource_group,
        # App Service tools
        list_app_services,
        create_app_service,
    ]
)


def run_agent(message: str) -> str:
    """
    Execute the Azure agent with `message` and return a human-readable string.
    Auto-answers interactive prompts with "y" during execution.
    """
    try:
        agent_obj = globals().get("agent")
        if agent_obj is None:
            return "Agent is not initialized in azure_agent.py"
        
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
    I have several Azure management requests:
    
    1. List all resource groups in my subscription.
    2. List all Virtual Machines in the 'skyops-rg' resource group.
    3. Get the status of any running VMs.
    4. List storage accounts in the resource group.
    
    Please help me manage these Azure resources.
    """
    print(run_agent(message))
