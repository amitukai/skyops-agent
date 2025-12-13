import boto3
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any
from strands import Strands, Agent, tool

# Initialize Strands with AWS Bedrock
strands = Strands(
    model="bedrock/anthropic.claude-3-5-sonnet-20241022-v2:0",
    aws_region_name="us-east-1"
)

# Global CloudWatch client
logs_client = boto3.client('logs', region_name='us-east-1')


@tool
def fetch_cloudwatch_logs(log_group_name: str, hours_back: int = 1) -> str:
    """
    Fetch recent log events from AWS CloudWatch Logs.
    
    Args:
        log_group_name: The name of the CloudWatch log group (e.g., '/aws/lambda/my-function')
        hours_back: Number of hours to look back for logs (default: 1)
    
    Returns:
        JSON string containing log events
    """
    try:
        start_time = int((datetime.now() - timedelta(hours=hours_back)).timestamp() * 1000)
        end_time = int(datetime.now().timestamp() * 1000)
        
        # Get recent log streams
        streams_response = logs_client.describe_log_streams(
            logGroupName=log_group_name,
            orderBy='LastEventTime',
            descending=True,
            limit=10
        )
        
        all_events = []
        for stream in streams_response.get('logStreams', [])[:5]:
            events_response = logs_client.get_log_events(
                logGroupName=log_group_name,
                logStreamName=stream['logStreamName'],
                startTime=start_time,
                endTime=end_time,
                limit=200
            )
            
            for event in events_response.get('events', []):
                all_events.append({
                    'timestamp': datetime.fromtimestamp(event['timestamp'] / 1000).isoformat(),
                    'message': event['message']
                })
        
        return json.dumps({
            'log_group': log_group_name,
            'time_range_hours': hours_back,
            'total_events': len(all_events),
            'events': all_events[:100]  # Limit to 100 for context
        }, indent=2)
    
    except Exception as e:
        return json.dumps({'error': str(e)})


@tool
def get_log_statistics(log_group_name: str, hours_back: int = 24) -> str:
    """
    Get statistical information about CloudWatch logs including error counts and patterns.
    
    Args:
        log_group_name: The name of the CloudWatch log group
        hours_back: Number of hours to analyze (default: 24)
    
    Returns:
        JSON string with log statistics
    """
    try:
        start_time = int((datetime.now() - timedelta(hours=hours_back)).timestamp() * 1000)
        end_time = int(datetime.now().timestamp() * 1000)
        
        # Query for error patterns
        query = f"""
        fields @timestamp, @message
        | filter @message like /ERROR|Exception|Failed|Timeout/
        | stats count() as error_count by bin(5m)
        """
        
        query_response = logs_client.start_query(
            logGroupName=log_group_name,
            startTime=start_time,
            endTime=end_time,
            queryString=query
        )
        
        query_id = query_response['queryId']
        
        # Wait for query to complete
        import time
        for _ in range(30):
            result = logs_client.get_query_results(queryId=query_id)
            if result['status'] == 'Complete':
                return json.dumps({
                    'statistics': result.get('results', []),
                    'status': 'success'
                }, indent=2)
            time.sleep(1)
        
        return json.dumps({'error': 'Query timeout'})
    
    except Exception as e:
        return json.dumps({'error': str(e), 'note': 'CloudWatch Insights query failed, using basic stats'})


@tool
def save_anomaly_report(report: str, filename: str = 'anomaly_report.json') -> str:
    """
    Save the anomaly detection report to a file.
    
    Args:
        report: The report content to save (JSON or text)
        filename: Name of the file to save (default: anomaly_report.json)
    
    Returns:
        Status message
    """
    try:
        with open(filename, 'w') as f:
            f.write(report)
        return f"Report successfully saved to {filename}"
    except Exception as e:
        return f"Error saving report: {str(e)}"


@tool
def check_security_patterns(log_group_name: str, hours_back: int = 24) -> str:
    """
    Analyze logs for security-related patterns and potential threats.
    
    Args:
        log_group_name: The name of the CloudWatch log group
        hours_back: Number of hours to analyze
    
    Returns:
        JSON string with security findings
    """
    try:
        start_time = int((datetime.now() - timedelta(hours=hours_back)).timestamp() * 1000)
        end_time = int(datetime.now().timestamp() * 1000)
        
        # Security patterns to check
        security_patterns = [
            ('Unauthorized Access', 'Unauthorized|403|401|Access Denied'),
            ('SQL Injection', 'SQL|injection|DROP TABLE|UNION SELECT'),
            ('XSS Attempts', 'script>|javascript:|onerror='),
            ('Authentication Failures', 'authentication failed|login failed|invalid credentials'),
            ('Privilege Escalation', 'privilege|escalation|sudo|root access'),
            ('Data Exfiltration', 'large payload|data dump|export|excessive download')
        ]
        
        findings = []
        
        for pattern_name, pattern in security_patterns:
            query = f"""
            fields @timestamp, @message
            | filter @message like /{pattern}/
            | stats count() as occurrence_count
            """
            
            try:
                query_response = logs_client.start_query(
                    logGroupName=log_group_name,
                    startTime=start_time,
                    endTime=end_time,
                    queryString=query
                )
                
                query_id = query_response['queryId']
                
                # Wait for query
                import time
                for _ in range(10):
                    result = logs_client.get_query_results(queryId=query_id)
                    if result['status'] == 'Complete':
                        results = result.get('results', [])
                        if results and len(results) > 0:
                            count = int(results[0][0].get('value', 0))
                            if count > 0:
                                findings.append({
                                    'pattern': pattern_name,
                                    'occurrences': count,
                                    'severity': 'high' if count > 10 else 'medium'
                                })
                        break
                    time.sleep(0.5)
            except:
                continue
        
        return json.dumps({
            'security_findings': findings,
            'total_patterns_checked': len(security_patterns),
            'time_range_hours': hours_back
        }, indent=2)
    
    except Exception as e:
        return json.dumps({'error': str(e)})


@tool
def analyze_resource_usage(log_group_name: str) -> str:
    """
    Analyze resource usage patterns from logs to identify cost optimization opportunities.
    
    Args:
        log_group_name: The name of the CloudWatch log group
    
    Returns:
        JSON string with resource usage analysis
    """
    try:
        # Get log group information
        response = logs_client.describe_log_groups(
            logGroupNamePrefix=log_group_name,
            limit=1
        )
        
        if not response.get('logGroups'):
            return json.dumps({'error': 'Log group not found'})
        
        log_group = response['logGroups'][0]
        stored_bytes = log_group.get('storedBytes', 0)
        retention_days = log_group.get('retentionInDays', 'Never expire')
        
        # Calculate costs (approximate)
        gb_stored = stored_bytes / (1024**3)
        monthly_storage_cost = gb_stored * 0.03  # $0.03 per GB per month
        
        # Get ingestion statistics
        streams_response = logs_client.describe_log_streams(
            logGroupName=log_group_name,
            orderBy='LastEventTime',
            descending=True,
            limit=50
        )
        
        total_streams = len(streams_response.get('logStreams', []))
        
        analysis = {
            'log_group': log_group_name,
            'storage': {
                'size_gb': round(gb_stored, 2),
                'size_mb': round(stored_bytes / (1024**2), 2),
                'estimated_monthly_cost_usd': round(monthly_storage_cost, 2)
            },
            'retention': {
                'current_retention_days': retention_days,
                'recommendation': 'Consider setting retention policy if not set' if retention_days == 'Never expire' else 'Review if retention period can be shortened'
            },
            'log_streams': {
                'total_streams': total_streams,
                'note': 'High number of streams may indicate inefficient logging' if total_streams > 100 else 'Stream count is reasonable'
            },
            'optimization_opportunities': []
        }
        
        # Add optimization recommendations
        if retention_days == 'Never expire':
            analysis['optimization_opportunities'].append({
                'type': 'retention',
                'severity': 'medium',
                'recommendation': 'Set a retention policy (e.g., 7, 30, or 90 days) to reduce storage costs',
                'potential_savings': 'Up to 50-90% of storage costs'
            })
        
        if gb_stored > 10:
            analysis['optimization_opportunities'].append({
                'type': 'archival',
                'severity': 'low',
                'recommendation': 'Consider exporting old logs to S3 for cheaper long-term storage',
                'potential_savings': 'Up to 80% for archived logs'
            })
        
        if total_streams > 100:
            analysis['optimization_opportunities'].append({
                'type': 'log_aggregation',
                'severity': 'medium',
                'recommendation': 'Consolidate log streams to reduce overhead and improve query performance',
                'potential_savings': 'Improved performance and reduced complexity'
            })
        
        return json.dumps(analysis, indent=2)
    
    except Exception as e:
        return json.dumps({'error': str(e)})


@tool
def get_aws_cost_metrics(service: str = 'Lambda') -> str:
    """
    Get AWS cost and usage metrics for cost optimization analysis.
    
    Args:
        service: AWS service to analyze (default: Lambda)
    
    Returns:
        JSON string with cost metrics
    """
    try:
        ce_client = boto3.client('ce', region_name='us-east-1')
        
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=30)
        
        response = ce_client.get_cost_and_usage(
            TimePeriod={
                'Start': start_date.strftime('%Y-%m-%d'),
                'End': end_date.strftime('%Y-%m-%d')
            },
            Granularity='MONTHLY',
            Metrics=['UnblendedCost', 'UsageQuantity'],
            Filter={
                'Dimensions': {
                    'Key': 'SERVICE',
                    'Values': [service]
                }
            }
        )
        
        results = response.get('ResultsByTime', [])
        cost_data = {
            'service': service,
            'period': f'{start_date} to {end_date}',
            'monthly_costs': []
        }
        
        for result in results:
            cost_data['monthly_costs'].append({
                'period': result['TimePeriod'],
                'cost_usd': float(result['Total']['UnblendedCost']['Amount']),
                'unit': result['Total']['UnblendedCost']['Unit']
            })
        
        return json.dumps(cost_data, indent=2)
    
    except Exception as e:
        return json.dumps({
            'error': str(e),
            'note': 'Ensure Cost Explorer API is enabled and IAM permissions are configured'
        })


# Define the Anomaly Detection Agent
anomaly_detector = Agent(
    name="CloudWatch Anomaly Detector",
    instructions="""You are an expert AWS CloudWatch log analyzer specializing in detecting anomalies, 
    errors, and performance issues in cloud applications.
    
    Your responsibilities:
    1. Fetch and analyze CloudWatch logs using the available tools
    2. Identify anomalies including:
       - Application errors and exceptions
       - Performance degradations
       - Security issues
       - Unusual patterns or behaviors
       - Timeout issues
       - Resource constraints
    
    3. For each anomaly found, provide:
       - Type of anomaly (Error, Warning, Performance, Security)
       - Severity level (Critical, High, Medium, Low)
       - Clear description of the issue
       - Root cause analysis when possible
       - Best practice solutions
       - Step-by-step remediation instructions
       - Prevention strategies
    
    4. Generate a comprehensive report with:
       - Executive summary
       - Detailed findings
       - Prioritized action items
       - Links to relevant AWS documentation
    
    Use the fetch_cloudwatch_logs tool to get log data, analyze it thoroughly, and provide 
    actionable insights. Always explain your reasoning and be specific in your recommendations.""",
    tools=[fetch_cloudwatch_logs, get_log_statistics, save_anomaly_report],
    model=strands.model
)


# Define the Solution Architect Agent
solution_architect = Agent(
    name="AWS Solution Architect",
    instructions="""You are an AWS Solutions Architect who specializes in cloud architecture 
    best practices and remediation strategies.
    
    Your role is to:
    1. Review anomalies identified by the Anomaly Detector
    2. Provide architectural recommendations
    3. Suggest AWS services that could prevent similar issues
    4. Design monitoring and alerting improvements
    5. Recommend cost-effective solutions
    6. Provide infrastructure-as-code examples when relevant
    
    Focus on:
    - Scalability improvements
    - Reliability enhancements
    - Security hardening
    - Cost optimization
    - Operational excellence
    
    Always reference AWS Well-Architected Framework principles.""",
    model=strands.model
)


# Main function to run the multi-agent analysis
def analyze_cloudwatch_logs(log_group_name: str, hours_back: int = 1):
    """
    Run multi-agent analysis on CloudWatch logs
    
    Args:
        log_group_name: CloudWatch log group name
        hours_back: Hours of logs to analyze
    """
    
    print(f"\n{'='*80}")
    print(f"CLOUDWATCH LOG ANOMALY ANALYSIS")
    print(f"{'='*80}\n")
    print(f"Log Group: {log_group_name}")
    print(f"Time Range: Last {hours_back} hour(s)")
    print(f"\nStarting multi-agent analysis...\n")
    
    # Task for the anomaly detector
    task = f"""Analyze the CloudWatch logs from log group '{log_group_name}' 
    for the last {hours_back} hour(s). 
    
    Identify all anomalies, errors, and issues. For each finding, provide:
    1. Type and severity
    2. Description and impact
    3. Log evidence
    4. Immediate solutions
    5. Long-term prevention strategies
    
    After your analysis, hand off to the Solution Architect for architectural recommendations."""
    
    # Run the analysis with agent handoff
    result = strands.run(
        agent=anomaly_detector,
        task=task,
        context={
            'log_group': log_group_name,
            'hours_back': hours_back,
            'timestamp': datetime.now().isoformat()
        }
    )
    
    print(f"\n{'='*80}")
    print("ANALYSIS COMPLETE")
    print(f"{'='*80}\n")
    
    return result


# Example usage
if __name__ == "__main__":
    # Configure your log group name
    LOG_GROUP_NAME = "/aws/lambda/your-function-name"
    HOURS_BACK = 24
    
    # Run the analysis
    result = analyze_cloudwatch_logs(
        log_group_name=LOG_GROUP_NAME,
        hours_back=HOURS_BACK
    )
    
    # Print the complete analysis
    print("\nFinal Report:")
    print(result)