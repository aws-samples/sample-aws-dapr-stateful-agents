# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
IAM Stack - Policies for agent service account role
"""
from aws_cdk import (
    Stack,
    aws_iam as iam,
    aws_dynamodb as dynamodb,
    aws_sns as sns,
    aws_sqs as sqs,
    CfnOutput,
)
from constructs import Construct


class IamStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        agent_role: iam.IRole,
        dynamodb_table: dynamodb.Table,
        sns_topic: sns.Topic,
        sqs_queue: sqs.Queue,
        encryption_key_arn: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # NOTE: For production, add IAM condition keys (aws:RequestedRegion, aws:PrincipalTag)
        # to further restrict permissions. This sample uses simplified policies for clarity.

        # DynamoDB
        dynamodb_table.grant_read_write_data(agent_role)

        # SNS
        sns_topic.grant_publish(agent_role)
        
        # SNS - Additional permissions for Dapr pub/sub (topic creation and management)
        # Dapr creates topics dynamically for pub/sub (e.g., resolution-ready, classification-ready)
        agent_role.add_to_principal_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=[
                "sns:CreateTopic",
                "sns:GetTopicAttributes",
                "sns:SetTopicAttributes",
                "sns:Subscribe",
                "sns:Unsubscribe",
                "sns:ListSubscriptionsByTopic",
                "sns:TagResource",
                "sns:Publish",
            ],
            resources=[
                f"arn:aws:sns:{self.region}:{self.account}:dapr-agents-*",
                f"arn:aws:sns:{self.region}:{self.account}:resolution-ready",
                f"arn:aws:sns:{self.region}:{self.account}:classification-ready",
                f"arn:aws:sns:{self.region}:{self.account}:sentiment-ready",
                f"arn:aws:sns:{self.region}:{self.account}:ticket-submitted",
            ],
        ))

        # SQS
        sqs_queue.grant_send_messages(agent_role)
        sqs_queue.grant_consume_messages(agent_role)
        
        # SQS - Additional permissions for Dapr pub/sub (queue creation and management)
        # Dapr creates SQS queues named after app-id (e.g., coordinator-agent, classification-agent)
        agent_role.add_to_principal_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=[
                "sqs:CreateQueue",
                "sqs:GetQueueAttributes",
                "sqs:SetQueueAttributes",
                "sqs:GetQueueUrl",
                "sqs:TagQueue",
                "sqs:ReceiveMessage",
                "sqs:DeleteMessage",
            ],
            resources=[
                f"arn:aws:sqs:{self.region}:{self.account}:dapr-agents-*",
                f"arn:aws:sqs:{self.region}:{self.account}:*-agent*",
                f"arn:aws:sqs:{self.region}:{self.account}:*-ready*",
                f"arn:aws:sqs:{self.region}:{self.account}:*-submitted*",
            ],
        ))

        # Bedrock
        agent_role.add_to_principal_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=[
                f"arn:aws:bedrock:{self.region}::foundation-model/anthropic.claude-3-haiku-20240307-v1:0",
                f"arn:aws:bedrock:{self.region}::foundation-model/anthropic.claude-3-5-sonnet-20241022-v2:0",
            ],
        ))

        # CloudWatch Logs
        agent_role.add_to_principal_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
            resources=[f"arn:aws:logs:{self.region}:{self.account}:log-group:/aws/eks/DaprAgentsCluster/*"],
        ))

        # KMS
        agent_role.add_to_principal_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey"],
            resources=[encryption_key_arn],
        ))

        CfnOutput(self, "AgentRoleArn", value=agent_role.role_arn,
                  description="IAM role ARN for agent service account",
                  export_name="AgentServiceAccountRoleArn")
