#!/usr/bin/env python3
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Dapr Stateful AI Agents - CDK Application
Customer Support Ticket Analysis System
"""
import os
import aws_cdk as cdk
from stacks.eks_stack import EksStack
from stacks.dynamodb_stack import DynamoDBStack
from stacks.sns_sqs_stack import SnsSqsStack
from stacks.cognito_stack import CognitoStack
from stacks.waf_stack import WafStack
from stacks.apigw_stack import ApiGatewayStack
from stacks.iam_stack import IamStack

app = cdk.App()

env = cdk.Environment(
    account=os.getenv('CDK_DEFAULT_ACCOUNT'),
    region=os.getenv('CDK_DEFAULT_REGION', 'us-east-1')
)

project_name = "dapr-agents"

# 1. EKS Stack (VPC, cluster, IRSA roles)
eks_stack = EksStack(
    app, f"{project_name}-eks",
    env=env, description="EKS cluster for Dapr stateful agents",
)

# 2. DynamoDB Stack
dynamodb_stack = DynamoDBStack(
    app, f"{project_name}-dynamodb",
    env=env, description="DynamoDB tables for agent state",
)

# 3. SNS/SQS Stack (includes KMS key)
sns_sqs_stack = SnsSqsStack(
    app, f"{project_name}-sns-sqs",
    env=env, description="SNS/SQS with KMS encryption for agent events",
)

# 4. Cognito Stack
cognito_stack = CognitoStack(
    app, f"{project_name}-cognito",
    env=env, description="Cognito User Pool for API authentication",
)

# 5. WAF Stack
waf_stack = WafStack(
    app, f"{project_name}-waf",
    env=env, description="WAF WebACL for API protection",
)

# 6. API Gateway Stack (Cognito auth + WAF)
nlb_url = app.node.try_get_context("nlb_url")
apigw_stack = ApiGatewayStack(
    app, f"{project_name}-apigw",
    user_pool=cognito_stack.user_pool,
    user_pool_client_id=cognito_stack.app_client.user_pool_client_id,
    nlb_url=nlb_url,
    env=env, description="API Gateway with Cognito auth",
)
apigw_stack.add_dependency(cognito_stack)

# 7. IAM Stack (policies for agent role)
iam_stack = IamStack(
    app, f"{project_name}-iam",
    agent_role=eks_stack.agent_role,
    dynamodb_table=dynamodb_stack.state_table,
    sns_topic=sns_sqs_stack.topic,
    sqs_queue=sns_sqs_stack.queue,
    encryption_key_arn=sns_sqs_stack.encryption_key.key_arn,
    env=env, description="IAM roles and policies for agent pods",
)
iam_stack.add_dependency(eks_stack)
iam_stack.add_dependency(dynamodb_stack)
iam_stack.add_dependency(sns_sqs_stack)

# Tags
all_stacks = [eks_stack, dynamodb_stack, sns_sqs_stack,
              cognito_stack, waf_stack, apigw_stack, iam_stack]
for stack in all_stacks:
    cdk.Tags.of(stack).add("Project", project_name)
    cdk.Tags.of(stack).add("Environment", "dev")
    cdk.Tags.of(stack).add("ManagedBy", "CDK")

app.synth()
