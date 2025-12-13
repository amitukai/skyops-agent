from strands import Agent, tool
from python_terraform import Terraform
from strands_tools import use_aws
import os

# Step 1: Parse & Understand Terraform Script
@tool
def validate_terraform_script(script_path: str) -> str:
    if not os.path.exists(script_path):
        return "Terraform script not found."
    return f"Terraform script {script_path} is ready for execution."

# Step 2: Run terraform init
@tool
def terraform_init(script_path: str) -> str:
    tf = Terraform(working_dir=script_path)
    return str(tf.init()[1])

# Step 3: Run terraform plan
@tool
def terraform_plan(script_path: str) -> str:
    tf = Terraform(working_dir=script_path)
    return str(tf.plan()[1])

# Step 4: Decision-making logic (mocked for now)
@tool
def should_apply_plan(plan_output: str) -> str:
    if "No changes" in plan_output:
        return "No need to apply. Infrastructure is up-to-date."
    return "Changes detected. Proceeding with apply."

# Step 5: Apply Terraform
@tool
def terraform_apply(script_path: str) -> str:
    tf = Terraform(working_dir=script_path)
    return str(tf.apply(skip_plan=True)[1])

# Step 6: Monitor & Report
@tool
def monitor_deployment(script_path: str) -> str:
    return f"Deployment monitoring initiated for {script_path}. Check logs for updates."

@tool
def terraform_destroy(script_path: str, target: str = None, auto_approve: bool = True) -> str:
    """
    Destroy resources defined in the Terraform workspace.
    If `target` is provided (e.g. 'aws_s3_bucket.my_bucket') only that resource is destroyed.
    Set auto_approve=True to pass -auto-approve and avoid interactive prompt.
    Note: the resource must have force_destroy = true in the HCL for provider-managed force deletion (e.g., non-empty S3 buckets).
    """
    if not os.path.exists(script_path):
        return "Terraform working dir not found."

    tf = Terraform(working_dir=script_path)
    # preview destroy plan first
    try:
        if target:
            plan_rc, plan_out, plan_err = tf.plan(destroy=True, target=[target])
        else:
            plan_rc, plan_out, plan_err = tf.plan(destroy=True)
    except Exception as e:
        return f"Failed to run terraform plan (destroy preview): {e}"

    # return plan if no changes / errors
    if plan_rc != 0:
        return f"Destroy plan returned rc={plan_rc}.\nstdout:\n{plan_out}\nstderr:\n{plan_err}"

    # run destroy
    kwargs = {}
    if auto_approve:
        kwargs["auto_approve"] = True
    if target:
        kwargs["target"] = [target]

    try:
        rc, out, err = tf.destroy(**kwargs)
    except Exception as e:
        return f"Terraform destroy failed: {e}"

    if rc != 0:
        return f"Destroy finished with rc={rc}.\nstdout:\n{out}\nstderr:\n{err}"
    return f"Destroy successful.\nstdout:\n{out}"

@tool
def terraform_preview_destroy(script_path: str, target: str = None) -> str:
    """
    Return the terraform plan for a destroy (does not execute).
    Use this to confirm what will be removed.
    """
    if not os.path.exists(script_path):
        return "Terraform working dir not found."

    tf = Terraform(working_dir=script_path)
    try:
        if target:
            rc, out, err = tf.plan(destroy=True, target=[target])
        else:
            rc, out, err = tf.plan(destroy=True)
    except Exception as e:
        return f"Failed to run terraform plan (destroy preview): {e}"

    return f"rc={rc}\nstdout:\n{out}\nstderr:\n{err}"

# 🧠 Create the AI Agent
infra_agent = Agent(
    system_prompt="""
    You are an intelligent infrastructure automation agent.
    Your job is to validate, plan, destroy and apply Terraform scripts intelligently.
    If force_destroy flag is enabled on resources, you can destroy them even if they have dependent resources or non-empty states.
    Please generate the output of Terraform commands and decide the next steps based on the results.
    Use tools to decide whether to proceed and monitor the deployment.
    """,
    tools=[
        use_aws,
        validate_terraform_script,
        terraform_init,
        terraform_plan,
        terraform_destroy,
        terraform_preview_destroy,
        should_apply_plan,
        terraform_apply, 
        monitor_deployment
    ]
)

# 🧪 Run the agent
response = infra_agent("Execute Terraform script at C:\\Users\\amimonda\\SkyOps\\01-learning\\my_agent\\agents\\infra")
print(response)